
"""Ask the trained intent model what a message means.

Run from services/ai-engine:
    python -m xeron_ai.predict "time kya hai"
    python -m xeron_ai.predict
"""

from __future__ import annotations

import sys
from pathlib import Path

import torch

from .model import IntentModel, ModelConfig
from .tokenizer import CharTokenizer
from .train import CHECKPOINT_DIR


class IntentPredictor:
    def __init__(self, directory: Path = CHECKPOINT_DIR) -> None:
        checkpoint_path = directory / "model.pt"

        if not checkpoint_path.is_file():
            raise FileNotFoundError(
                f"Trained model not found: {checkpoint_path}. "
                "Run python -m xeron_ai.train first."
            )

        checkpoint = torch.load(
            checkpoint_path,
            map_location="cpu",
            weights_only=True,
        )

        self.labels: list[str] = checkpoint["labels"]
        config = ModelConfig(**checkpoint["config"])

        if config.num_labels != len(self.labels):
            raise ValueError("Model label count does not match checkpoint labels.")

        self.tokenizer = CharTokenizer.load(directory / "tokenizer.json")
        self.model = IntentModel(config)
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.eval()

    @torch.no_grad()
    def top(self, text: str, k: int = 3) -> list[tuple[str, float]]:
        if not text.strip():
            return []

        if k < 1:
            raise ValueError("k must be at least 1")

        ids = torch.tensor(
            [self.tokenizer.encode(text)],
            dtype=torch.long,
        )

        probabilities = torch.softmax(self.model(ids), dim=1)[0]
        count = min(k, len(self.labels))
        values, indices = probabilities.topk(count)

        return [
            (self.labels[index], round(value, 3))
            for value, index in zip(values.tolist(), indices.tolist())
        ]


def main() -> None:
    predictor = IntentPredictor()

    def show(text: str) -> None:
        guesses = ", ".join(
            f"{label} {probability:.2f}"
            for label, probability in predictor.top(text)
        )
        print(f"{text!r} -> {guesses}")

    if len(sys.argv) > 1:
        for text in sys.argv[1:]:
            show(text)
        return

    while True:
        try:
            text = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nXERON prediction session ended.")
            break

        if not text:
            break

        show(text)


if __name__ == "__main__":
    main()
