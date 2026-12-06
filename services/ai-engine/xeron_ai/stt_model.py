
from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import nn
from torch.nn.utils.rnn import (
    pack_padded_sequence,
    pad_packed_sequence,
)


@dataclass(frozen=True)
class STTConfig:
    vocab_size: int
    input_features: int = 40
    conv_channels: int = 64
    rnn_hidden_size: int = 96
    rnn_layers: int = 1
    dropout: float = 0.1

    def __post_init__(self) -> None:
        if self.vocab_size < 2:
            raise ValueError("vocab_size must be at least 2.")

        if self.input_features < 1:
            raise ValueError("input_features must be positive.")

        if self.conv_channels < 1 or self.rnn_hidden_size < 1:
            raise ValueError("Model dimensions must be positive.")

        if self.rnn_layers < 1:
            raise ValueError("rnn_layers must be at least 1.")

        if not 0.0 <= self.dropout < 1.0:
            raise ValueError("dropout must be in the range [0, 1).")


class STTModel(nn.Module):
    """
    Compact CNN + BiGRU acoustic model for CTC speech recognition.

    Input:
        features: [batch, time, feature_count]
        lengths:  [batch], valid input-frame counts

    Output:
        log_probs:    [time, batch, vocabulary]
        output_lengths: [batch]

    All model weights are initialized locally by PyTorch.
    No pretrained weights are loaded.
    """

    def __init__(self, config: STTConfig) -> None:
        super().__init__()

        self.config = config

        self.feature_extractor = nn.Sequential(
            nn.Conv1d(
                in_channels=config.input_features,
                out_channels=config.conv_channels,
                kernel_size=5,
                stride=2,
                padding=2,
            ),
            nn.GELU(),
            nn.Conv1d(
                in_channels=config.conv_channels,
                out_channels=config.conv_channels,
                kernel_size=3,
                stride=2,
                padding=1,
            ),
            nn.GELU(),
        )

        self.input_dropout = nn.Dropout(config.dropout)

        self.sequence_model = nn.GRU(
            input_size=config.conv_channels,
            hidden_size=config.rnn_hidden_size,
            num_layers=config.rnn_layers,
            batch_first=True,
            bidirectional=True,
            dropout=config.dropout if config.rnn_layers > 1 else 0.0,
        )

        self.output_dropout = nn.Dropout(config.dropout)

        self.classifier = nn.Linear(
            config.rnn_hidden_size * 2,
            config.vocab_size,
        )

        self._initialize_weights()

    def _initialize_weights(self) -> None:
        for module in self.modules():
            if isinstance(module, nn.Conv1d):
                nn.init.kaiming_normal_(
                    module.weight,
                    nonlinearity="relu",
                )
                if module.bias is not None:
                    nn.init.zeros_(module.bias)

            elif isinstance(module, nn.Linear):
                nn.init.xavier_uniform_(module.weight)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)

    @staticmethod
    def get_output_lengths(input_lengths: torch.Tensor) -> torch.Tensor:
        """
        Two stride-2 convolution layers reduce the time dimension by ~4.

        The formula accounts for the convolution padding and kernel sizes.
        """
        if input_lengths.ndim != 1:
            raise ValueError("input_lengths must be a 1D tensor.")

        return (input_lengths + 3) // 4

    def forward(
        self,
        features: torch.Tensor,
        lengths: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        if features.ndim != 3:
            raise ValueError(
                "features must have shape [batch, time, features]."
            )

        batch_size, time_steps, feature_count = features.shape

        if batch_size < 1 or time_steps < 1:
            raise ValueError("Feature batch and time dimensions must be non-empty.")

        if feature_count != self.config.input_features:
            raise ValueError(
                f"Expected {self.config.input_features} features, "
                f"received {feature_count}."
            )

        if lengths.ndim != 1 or lengths.numel() != batch_size:
            raise ValueError("lengths must contain one value per batch item.")

        if lengths.dtype not in (
            torch.int8,
            torch.int16,
            torch.int32,
            torch.int64,
            torch.uint8,
        ):
            raise TypeError("lengths must use an integer tensor dtype.")

        if torch.any(lengths <= 0).item():
            raise ValueError("Every input length must be positive.")

        if torch.any(lengths > time_steps).item():
            raise ValueError("An input length exceeds the feature time dimension.")

        # Conv1d expects [batch, features, time].
        encoded = features.transpose(1, 2)
        encoded = self.feature_extractor(encoded)

        # GRU expects [batch, time, channels].
        encoded = encoded.transpose(1, 2)
        encoded = self.input_dropout(encoded)

        output_lengths = self.get_output_lengths(lengths)
        output_lengths_cpu = output_lengths.detach().to("cpu")

        packed = pack_padded_sequence(
            encoded,
            output_lengths_cpu,
            batch_first=True,
            enforce_sorted=False,
        )

        packed_output, _ = self.sequence_model(packed)

        encoded, _ = pad_packed_sequence(
            packed_output,
            batch_first=True,
            total_length=encoded.shape[1],
        )

        encoded = self.output_dropout(encoded)
        logits = self.classifier(encoded)

        # CTC expects [time, batch, classes] log probabilities.
        log_probs = logits.log_softmax(dim=-1).transpose(0, 1)

        return log_probs, output_lengths

    def count_parameters(self) -> int:
        return sum(
            parameter.numel()
            for parameter in self.parameters()
            if parameter.requires_grad
        )


def create_ctc_loss(blank_id: int = 0) -> nn.CTCLoss:
    """Create the CTC loss used during acoustic-model training."""
    if blank_id < 0:
        raise ValueError("blank_id cannot be negative.")

    return nn.CTCLoss(
        blank=blank_id,
        zero_infinity=True,
    )
