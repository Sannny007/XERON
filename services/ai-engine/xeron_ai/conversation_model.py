
"""XERON autoregressive conversation model.

A small decoder-only Transformer initialized from random weights.
This model generates text one token at a time. It does not load
pretrained weights.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import torch
from torch import nn

from .tokenizer import BOS, EOS, PAD, UNK, normalize


@dataclass(frozen=True)
class ConversationConfig:
    vocab_size: int
    max_len: int = 512
    d_model: int = 128
    n_heads: int = 4
    n_layers: int = 4
    d_ff: int = 512
    dropout: float = 0.1

    def __post_init__(self) -> None:
        if self.vocab_size < 5:
            raise ValueError("vocab_size must include special tokens and characters.")
        if self.max_len < 2:
            raise ValueError("max_len must be at least 2.")
        if self.d_model <= 0 or self.n_heads <= 0:
            raise ValueError("Model dimensions must be positive.")
        if self.d_model % self.n_heads != 0:
            raise ValueError("d_model must be divisible by n_heads.")
        if self.n_layers < 1 or self.d_ff < 1:
            raise ValueError("n_layers and d_ff must be positive.")


class CausalSelfAttention(nn.Module):
    def __init__(self, cfg: ConversationConfig) -> None:
        super().__init__()

        self.n_heads = cfg.n_heads
        self.d_head = cfg.d_model // cfg.n_heads

        self.qkv = nn.Linear(cfg.d_model, cfg.d_model * 3)
        self.output = nn.Linear(cfg.d_model, cfg.d_model)
        self.dropout = nn.Dropout(cfg.dropout)

    def forward(
        self,
        x: torch.Tensor,
        padding_mask: torch.Tensor,
    ) -> torch.Tensor:
        batch, steps, channels = x.shape

        q, k, v = self.qkv(x).chunk(3, dim=-1)

        def split_heads(value: torch.Tensor) -> torch.Tensor:
            return value.view(
                batch, steps, self.n_heads, self.d_head
            ).transpose(1, 2)

        q = split_heads(q)
        k = split_heads(k)
        v = split_heads(v)

        scores = (q @ k.transpose(-2, -1)) / math.sqrt(self.d_head)

        causal_mask = torch.triu(
            torch.ones(
                steps,
                steps,
                dtype=torch.bool,
                device=x.device,
            ),
            diagonal=1,
        )

        scores = scores.masked_fill(
            causal_mask[None, None, :, :],
            torch.finfo(scores.dtype).min,
        )

        scores = scores.masked_fill(
            padding_mask[:, None, None, :],
            torch.finfo(scores.dtype).min,
        )

        weights = torch.softmax(scores, dim=-1)
        weights = self.dropout(weights)

        result = weights @ v
        result = result.transpose(1, 2).contiguous()
        result = result.view(batch, steps, channels)

        return self.output(result)


class ConversationBlock(nn.Module):
    def __init__(self, cfg: ConversationConfig) -> None:
        super().__init__()

        self.norm1 = nn.LayerNorm(cfg.d_model)
        self.attention = CausalSelfAttention(cfg)

        self.norm2 = nn.LayerNorm(cfg.d_model)
        self.feed_forward = nn.Sequential(
            nn.Linear(cfg.d_model, cfg.d_ff),
            nn.GELU(),
            nn.Linear(cfg.d_ff, cfg.d_model),
            nn.Dropout(cfg.dropout),
        )

    def forward(
        self,
        x: torch.Tensor,
        padding_mask: torch.Tensor,
    ) -> torch.Tensor:
        x = x + self.attention(self.norm1(x), padding_mask)
        x = x + self.feed_forward(self.norm2(x))
        return x


class XeronConversationModel(nn.Module):
    def __init__(self, cfg: ConversationConfig) -> None:
        super().__init__()

        self.cfg = cfg

        self.token_embedding = nn.Embedding(
            cfg.vocab_size,
            cfg.d_model,
            padding_idx=0,
        )

        self.position_embedding = nn.Embedding(
            cfg.max_len,
            cfg.d_model,
        )

        self.embedding_dropout = nn.Dropout(cfg.dropout)

        self.blocks = nn.ModuleList(
            ConversationBlock(cfg) for _ in range(cfg.n_layers)
        )

        self.final_norm = nn.LayerNorm(cfg.d_model)
        self.language_head = nn.Linear(cfg.d_model, cfg.vocab_size)

        self.apply(self._initialize_weights)

        with torch.no_grad():
            self.token_embedding.weight[0].zero_()

    @staticmethod
    def _initialize_weights(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)

        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
        if input_ids.ndim != 2:
            raise ValueError("input_ids must have shape (batch, sequence).")

        batch, steps = input_ids.shape

        if steps > self.cfg.max_len:
            raise ValueError("Input exceeds the model's maximum sequence length.")

        padding_mask = input_ids.eq(0)

        positions = torch.arange(
            steps,
            device=input_ids.device,
        )

        x = self.token_embedding(input_ids)
        x = x + self.position_embedding(positions)
        x = self.embedding_dropout(x)

        for block in self.blocks:
            x = block(x, padding_mask)

        x = self.final_norm(x)

        return self.language_head(x)

    @torch.inference_mode()
    def generate(
        self,
        prompt: str,
        tokenizer: Any,
        *,
        max_new_tokens: int = 240,
        temperature: float = 0.8,
        top_k: int = 20,
    ) -> str:
        if max_new_tokens < 1:
            raise ValueError("max_new_tokens must be positive.")

        if temperature < 0:
            raise ValueError("temperature cannot be negative.")

        if top_k < 1:
            raise ValueError("top_k must be positive.")

        device = next(self.parameters()).device

        normalized_prompt = normalize(prompt)

        bos_id = tokenizer.index[BOS]
        eos_id = tokenizer.index[EOS]
        pad_id = tokenizer.index[PAD]
        unk_id = tokenizer.index[UNK]

        prompt_ids = [
            tokenizer.index.get(char, unk_id)
            for char in normalized_prompt
        ]

        input_ids = [bos_id, *prompt_ids]

        input_ids = input_ids[-self.cfg.max_len:]

        generated_ids: list[int] = []

        was_training = self.training
        self.eval()

        try:
            for _ in range(max_new_tokens):
                context = input_ids[-self.cfg.max_len:]

                tensor = torch.tensor(
                    [context],
                    dtype=torch.long,
                    device=device,
                )

                logits = self(tensor)[0, -1].float()

                logits[pad_id] = float("-inf")
                logits[bos_id] = float("-inf")
                logits[unk_id] = float("-inf")

                if temperature == 0:
                    next_id = int(torch.argmax(logits).item())
                else:
                    logits = logits / temperature

                    if top_k < logits.numel():
                        values, _ = torch.topk(logits, top_k)
                        threshold = values[-1]
                        logits[logits < threshold] = float("-inf")

                    probabilities = torch.softmax(logits, dim=-1)

                    next_id = int(
                        torch.multinomial(probabilities, num_samples=1).item()
                    )

                if next_id == eos_id:
                    break

                input_ids.append(next_id)
                generated_ids.append(next_id)

            return tokenizer.decode(generated_ids).strip()

        finally:
            self.train(was_training)


def count_parameters(model: nn.Module) -> int:
    return sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )
