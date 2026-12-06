"""XERON's experimental from-scratch conversational language model.

Run from services/ai-engine:
    python -m xeron_ai.conversation --download
    python -m xeron_ai.conversation --train
    python -m xeron_ai.conversation --chat

This is a small CPU-friendly educational GPT-style model, not a pretrained model.
It generates text autoregressively. It does not execute tools or computer actions.
"""

from __future__ import annotations

import io

import argparse
import json
import math
import random
import re
import time
import urllib.request
import zipfile
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

AI_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = Path(r"D:\XERON-DATA")
CONVERSATION_ROOT = DATA_ROOT / "conversation-v0"
ARCHIVE_PATH = CONVERSATION_ROOT / "daily_dialog.zip"
CHECKPOINT_PATH = CONVERSATION_ROOT / "model.pt"
METADATA_PATH = CONVERSATION_ROOT / "metadata.json"

DATASET_URL = (
    "https://raw.githubusercontent.com/diixo/daily-dialogs-dataset/"
    "main/ijcnlp_dailydialog.zip"
)
DATASET_LICENSE = "CC BY-NC-SA 4.0"
EOS = 256
VOCAB_SIZE = 257
DEFAULT_BLOCK_SIZE = 128
ROLE_USER = "User: "
ROLE_XERON = "XERON: "


def encode(text: str) -> list[int]:
    """UTF-8 byte tokenizer. All Unicode text is representable."""
    return list(text.encode("utf-8"))


def decode(tokens: list[int]) -> str:
    raw = bytes(token for token in tokens if 0 <= token <= 255)
    return raw.decode("utf-8", errors="ignore")




class CausalSelfAttention(nn.Module):
    def __init__(self, width: int, heads: int, block_size: int, dropout: float) -> None:
        super().__init__()
        if width % heads:
            raise ValueError("width must be divisible by heads")
        self.heads = heads
        self.head_width = width // heads
        self.qkv = nn.Linear(width, width * 3)
        self.proj = nn.Linear(width, width)
        self.attn_drop = nn.Dropout(dropout)
        self.resid_drop = nn.Dropout(dropout)
        mask = torch.tril(torch.ones(block_size, block_size, dtype=torch.bool))
        self.register_buffer("causal_mask", mask, persistent=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, steps, width = x.shape
        q, k, v = self.qkv(x).chunk(3, dim=-1)

        def split(value: torch.Tensor) -> torch.Tensor:
            return value.view(batch, steps, self.heads, self.head_width).transpose(1, 2)

        q, k, v = split(q), split(k), split(v)
        scores = (q @ k.transpose(-2, -1)) / math.sqrt(self.head_width)
        scores = scores.masked_fill(
            ~self.causal_mask[:steps, :steps][None, None, :, :],
            torch.finfo(scores.dtype).min,
        )
        weights = self.attn_drop(torch.softmax(scores, dim=-1))
        output = (weights @ v).transpose(1, 2).contiguous().view(batch, steps, width)
        return self.resid_drop(self.proj(output))


class TransformerBlock(nn.Module):
    def __init__(self, width: int, heads: int, block_size: int, dropout: float) -> None:
        super().__init__()
        self.norm1 = nn.LayerNorm(width)
        self.attention = CausalSelfAttention(width, heads, block_size, dropout)
        self.norm2 = nn.LayerNorm(width)
        self.mlp = nn.Sequential(
            nn.Linear(width, width * 4),
            nn.GELU(),
            nn.Linear(width * 4, width),
            nn.Dropout(dropout),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attention(self.norm1(x))
        return x + self.mlp(self.norm2(x))


class ConversationModel(nn.Module):
    def __init__(
        self,
        block_size: int = DEFAULT_BLOCK_SIZE,
        width: int = 96,
        heads: int = 4,
        layers: int = 2,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.block_size = block_size
        self.token_embedding = nn.Embedding(VOCAB_SIZE, width)
        self.position_embedding = nn.Embedding(block_size, width)
        self.blocks = nn.ModuleList(
            TransformerBlock(width, heads, block_size, dropout) for _ in range(layers)
        )
        self.final_norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, VOCAB_SIZE, bias=False)
        self.output.weight = self.token_embedding.weight
        self.apply(self._initialize)

    @staticmethod
    def _initialize(module: nn.Module) -> None:
        if isinstance(module, nn.Linear):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.Embedding):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(
        self, tokens: torch.Tensor, targets: torch.Tensor | None = None
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        _, steps = tokens.shape
        if steps > self.block_size:
            raise ValueError("Input exceeds model context length.")
        positions = torch.arange(steps, device=tokens.device)
        x = self.token_embedding(tokens) + self.position_embedding(positions)[None, :, :]
        for block in self.blocks:
            x = block(x)
        logits = self.output(self.final_norm(x))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, VOCAB_SIZE), targets.reshape(-1))
        return logits, loss

    @torch.no_grad()
    def generate(
        self,
        prompt: list[int],
        max_new_tokens: int = 160,
        temperature: float = 0.85,
        top_k: int = 32,
    ) -> list[int]:
        self.eval()
        output = list(prompt)
        for _ in range(max_new_tokens):
            context = output[-self.block_size :]
            x = torch.tensor([context], dtype=torch.long)
            logits, _ = self(x)
            next_logits = logits[0, -1] / max(temperature, 0.05)
            if top_k > 0:
                k = min(top_k, next_logits.numel())
                values, _ = torch.topk(next_logits, k)
                next_logits[next_logits < values[-1]] = float("-inf")
            probabilities = torch.softmax(next_logits, dim=-1)
            next_token = int(torch.multinomial(probabilities, 1).item())
            if next_token == EOS:
                break
            output.append(next_token)
            # DailyDialog training lines end each turn with a newline.
            if next_token == 10 and len(output) > len(prompt):
                break
        return output[len(prompt) :]


def find_dialogue_file(archive: Path, member_name: str) -> list[str]:
    normalized_target = member_name.replace("\\", "/").lower()

    with zipfile.ZipFile(archive) as bundle:
        # First check files directly inside the main archive.
        candidates = [
            name for name in bundle.namelist()
            if name.replace("\\", "/").lower().endswith(normalized_target)
        ]

        if candidates:
            content = bundle.read(candidates[0])
            return [
                line.strip()
                for line in content.decode("utf-8", errors="replace").splitlines()
                if line.strip()
            ]

        # DailyDialog stores train, validation and test data
        # in separate ZIP files inside the main ZIP.
        nested_archives = [
            name for name in bundle.namelist()
            if name.lower().endswith(".zip")
        ]

        for nested_name in nested_archives:
            nested_bytes = bundle.read(nested_name)

            with zipfile.ZipFile(io.BytesIO(nested_bytes)) as nested:
                nested_candidates = [
                    name for name in nested.namelist()
                    if name.replace("\\", "/").lower().endswith(normalized_target)
                ]

                if nested_candidates:
                    content = nested.read(nested_candidates[0])
                    return [
                        line.strip()
                        for line in content.decode(
                            "utf-8", errors="replace"
                        ).splitlines()
                        if line.strip()
                    ]

    raise FileNotFoundError(
        f"{member_name} not found inside {archive.name}, "
        "including nested ZIP archives."
    )


def download_dataset() -> None:
    CONVERSATION_ROOT.mkdir(parents=True, exist_ok=True)
    if ARCHIVE_PATH.exists() and zipfile.is_zipfile(ARCHIVE_PATH):
        print(f"Dataset archive already exists: {ARCHIVE_PATH}")
        return
    print("Downloading DailyDialog (English multi-turn dialogue corpus)...")
    request = urllib.request.Request(
        DATASET_URL, headers={"User-Agent": "XERON-personal-research/1.0"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        total = int(response.headers.get("Content-Length", "0"))
        downloaded = 0
        with ARCHIVE_PATH.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                downloaded += len(chunk)
                if total:
                    print(f"\rDownloaded {downloaded / total:.0%}", end="", flush=True)
    print(f"\nSaved dataset: {ARCHIVE_PATH}")
    if not zipfile.is_zipfile(ARCHIVE_PATH):
        ARCHIVE_PATH.unlink(missing_ok=True)
        raise RuntimeError("Downloaded file is not a valid ZIP archive.")
    print(f"Dataset license: {DATASET_LICENSE}. Attribution is required.")


def format_dialogue(raw_line: str) -> str:
    turns = [part.strip() for part in raw_line.split("__eou__") if part.strip()]
    if not turns:
        return ""
    formatted = []
    for index, turn in enumerate(turns):
        role = ROLE_USER if index % 2 == 0 else ROLE_XERON
        # Keep source lines bounded and avoid control characters.
        turn = re.sub(r"\s+", " ", turn).strip()
        if turn:
            formatted.append(role + turn + "\n")
    return "".join(formatted)


def load_stream(member_name: str) -> torch.Tensor:
    lines = find_dialogue_file(ARCHIVE_PATH, member_name)
    ids: list[int] = []
    kept = 0
    for line in lines:
        formatted = format_dialogue(line)
        if not formatted:
            continue
        ids.extend(encode(formatted))
        ids.append(EOS)
        kept += 1
    if len(ids) < DEFAULT_BLOCK_SIZE + 2:
        raise RuntimeError(f"Not enough dialogue text in {member_name}.")
    print(f"{member_name}: {kept:,} dialogues, {len(ids):,} UTF-8 tokens")
    return torch.tensor(ids, dtype=torch.long)


def get_batch(
    stream: torch.Tensor, batch_size: int, block_size: int
) -> tuple[torch.Tensor, torch.Tensor]:
    max_start = stream.numel() - block_size - 1
    starts = torch.randint(0, max_start, (batch_size,))
    x = torch.stack([stream[i : i + block_size] for i in starts.tolist()])
    y = torch.stack([stream[i + 1 : i + block_size + 1] for i in starts.tolist()])
    return x, y


@torch.no_grad()
def estimate_loss(
    model: ConversationModel,
    train_stream: torch.Tensor,
    validation_stream: torch.Tensor,
    block_size: int,
    batch_size: int,
    batches: int = 12,
) -> tuple[float, float]:
    model.eval()
    results = []
    for stream in (train_stream, validation_stream):
        losses = []
        for _ in range(batches):
            x, y = get_batch(stream, batch_size, block_size)
            _, loss = model(x, y)
            assert loss is not None
            losses.append(float(loss.item()))
        results.append(sum(losses) / len(losses))
    model.train()
    return results[0], results[1]


def train(args: argparse.Namespace) -> None:
    if not ARCHIVE_PATH.is_file():
        raise FileNotFoundError(
            f"Dataset missing: {ARCHIVE_PATH}. Run --download first."
        )
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)
    CONVERSATION_ROOT.mkdir(parents=True, exist_ok=True)

    train_stream = load_stream("dialogues_train.txt")
    validation_stream = load_stream("dialogues_validation.txt")
    block_size = args.context
    model = ConversationModel(
        block_size=block_size,
        width=args.width,
        heads=args.heads,
        layers=args.layers,
        dropout=args.dropout,
    )
    parameter_count = sum(p.numel() for p in model.parameters())
    print(f"Model parameters: {parameter_count:,}")
    print("Initialization: random. Pretrained weights: none.")
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=args.learning_rate, weight_decay=0.1
    )
    best_validation = float("inf")
    started = time.time()

    for step in range(1, args.steps + 1):
        model.train()
        x, y = get_batch(train_stream, args.batch_size, block_size)
        optimizer.zero_grad(set_to_none=True)
        _, loss = model(x, y)
        assert loss is not None
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step == 1 or step % args.eval_every == 0 or step == args.steps:
            train_loss, validation_loss = estimate_loss(
                model, train_stream, validation_stream,
                block_size, args.batch_size,
            )
            elapsed = time.time() - started
            print(
                f"Step {step:5d}/{args.steps} | "
                f"train {train_loss:.3f} | validation {validation_loss:.3f} | "
                f"{elapsed / 60:.1f} min"
            )
            if validation_loss < best_validation:
                best_validation = validation_loss
                torch.save(
                    {
                        "state_dict": model.state_dict(),
                        "config": {
                            "block_size": block_size,
                            "width": args.width,
                            "heads": args.heads,
                            "layers": args.layers,
                            "dropout": args.dropout,
                        },
                        "vocab_size": VOCAB_SIZE,
                        "dataset": "DailyDialog",
                        "dataset_license": DATASET_LICENSE,
                        "steps": step,
                        "validation_loss": validation_loss,
                        "parameters": parameter_count,
                    },
                    CHECKPOINT_PATH,
                )
                METADATA_PATH.write_text(
                    json.dumps(
                        {
                            "dataset": "DailyDialog",
                            "dataset_license": DATASET_LICENSE,
                            "attribution": (
                                "Li et al. (2017), DailyDialog: A Manually "
                                "Labelled Multi-turn Dialogue Dataset, IJCNLP 2017."
                            ),
                            "training_steps": step,
                            "validation_loss": validation_loss,
                            "parameters": parameter_count,
                            "pretrained_weights": False,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                print(f"  Saved best checkpoint: {CHECKPOINT_PATH}")

    print("\nTraining run finished.")
    print(f"Best validation loss: {best_validation:.3f}")
    print(f"Checkpoint: {CHECKPOINT_PATH}")
    print("This is an experimental small model; inspect generated conversations.")


def load_model() -> ConversationModel:
    if not CHECKPOINT_PATH.is_file():
        raise FileNotFoundError(
            f"Trained checkpoint not found: {CHECKPOINT_PATH}. "
            "Run --download and --train first."
        )
    checkpoint = torch.load(
        CHECKPOINT_PATH, map_location="cpu", weights_only=True
    )
    model = ConversationModel(**checkpoint["config"])
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    print(
        f"Loaded from-scratch XERON model: "
        f"{checkpoint['parameters']:,} parameters, "
        f"step {checkpoint['steps']}, "
        f"validation loss {checkpoint['validation_loss']:.3f}"
    )
    return model


def make_prompt(history: list[tuple[str, str]], user_message: str) -> str:
    lines = []
    for role, message in history[-4:]:
        prefix = ROLE_USER if role == "user" else ROLE_XERON
        lines.append(prefix + message.strip() + "\n")
    lines.append(ROLE_USER + user_message.strip() + "\n" + ROLE_XERON)
    return "".join(lines)


def chat() -> None:
    model = load_model()
    history: list[tuple[str, str]] = []
    print("\nXERON conversation mode")
    print("Type /exit to stop, /clear to clear this session.")
    print("Note: this model is experimental and may produce incorrect or incoherent text.\n")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nXERON: Conversation ended.")
            break
        if not message:
            continue
        if message.lower() in {"/exit", "exit", "quit"}:
            print("XERON: Phir baat karenge.")
            break
        if message.lower() == "/clear":
            history.clear()
            print("XERON: Theek hai, nayi conversation shuru karte hain.")
            continue

        prompt = make_prompt(history, message)
        prompt_ids = encode(prompt)[-model.block_size :]
        generated = model.generate(
            prompt_ids,
            max_new_tokens=160,
            temperature=0.85,
            top_k=32,
        )
        reply = decode(generated).strip()
        # Keep the first generated turn only and remove accidental role prefixes.
        reply = reply.split("\n", 1)[0].strip()
        reply = re.sub(r"^(User|XERON)\s*:\s*", "", reply, flags=re.IGNORECASE)
        if not reply:
            reply = "Main abhi sahi jawab generate nahi kar paaya. Ek baar phir kahiye."
        print(f"XERON: {reply}\n")
        history.append(("user", message))
        history.append(("assistant", reply))
        history = history[-8:]


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and chat with XERON's own small language model.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--download", action="store_true", help="Download the DailyDialog training corpus.")
    mode.add_argument("--train", action="store_true", help="Train a new model from random initialization.")
    mode.add_argument("--chat", action="store_true", help="Start a local text conversation.")
    parser.add_argument("--steps", type=int, default=2500)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--context", type=int, default=128)
    parser.add_argument("--width", type=int, default=96)
    parser.add_argument("--heads", type=int, default=4)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--eval-every", type=int, default=250)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261204)
    args = parser.parse_args()

    if args.steps < 1 or args.batch_size < 1 or args.context < 16:
        parser.error("steps/batch-size must be positive and context must be >= 16")
    if args.width < 16 or args.heads < 1 or args.width % args.heads:
        parser.error("width must be >= 16 and divisible by heads")
    if args.layers < 1 or args.threads < 1 or args.eval_every < 1:
        parser.error("layers, threads and eval-every must be positive")

    if args.download:
        download_dataset()
    elif args.train:
        train(args)
    else:
        chat()


if __name__ == "__main__":
    main()
