
from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Iterable


class STTTokenizer:
    """
    Character tokenizer for CTC-based speech recognition.

    Token IDs:
      0: CTC blank
      1: unknown character
      2+: transcript characters

    Unlike the existing intent tokenizer, this tokenizer does not add
    BOS/EOS tokens and does not pad individual transcripts.
    """

    BLANK_TOKEN = "<blank>"
    UNK_TOKEN = "<unk>"
    FORMAT_VERSION = 1

    def __init__(self, vocabulary: list[str]) -> None:
        if len(vocabulary) < 2:
            raise ValueError("Vocabulary must contain blank and unknown tokens.")

        if vocabulary[0] != self.BLANK_TOKEN:
            raise ValueError("The first vocabulary token must be <blank>.")

        if vocabulary[1] != self.UNK_TOKEN:
            raise ValueError("The second vocabulary token must be <unk>.")

        if len(set(vocabulary)) != len(vocabulary):
            raise ValueError("Vocabulary contains duplicate tokens.")

        self.vocabulary = vocabulary
        self.token_to_id = {
            token: index for index, token in enumerate(vocabulary)
        }

        self.blank_id = self.token_to_id[self.BLANK_TOKEN]
        self.unk_id = self.token_to_id[self.UNK_TOKEN]

    @staticmethod
    def normalize(text: str) -> str:
        """Normalize Unicode and whitespace without changing Hindi script."""
        if not isinstance(text, str):
            raise TypeError("Text must be a string.")

        text = unicodedata.normalize("NFKC", text)
        text = text.lower()
        return " ".join(text.split())

    @classmethod
    def from_texts(cls, texts: Iterable[str]) -> STTTokenizer:
        characters: set[str] = set()
        found_text = False

        for text in texts:
            normalized = cls.normalize(text)
            if normalized:
                found_text = True
                characters.update(normalized)

        if not found_text:
            raise ValueError("At least one non-empty transcript is required.")

        vocabulary = [
            cls.BLANK_TOKEN,
            cls.UNK_TOKEN,
            *sorted(characters),
        ]
        return cls(vocabulary)

    @property
    def vocab_size(self) -> int:
        return len(self.vocabulary)

    def encode(self, text: str) -> list[int]:
        """
        Convert transcript characters to IDs.

        Repeated characters are preserved. CTC handles repetition during
        decoding, not while preparing training targets.
        """
        normalized = self.normalize(text)
        return [
            self.token_to_id.get(character, self.unk_id)
            for character in normalized
        ]

    def decode(
        self,
        token_ids: Iterable[int],
        *,
        collapse_repeats: bool = True,
    ) -> str:
        """Decode token IDs, optionally applying greedy CTC collapse."""
        output: list[str] = []
        previous_id: int | None = None

        for raw_id in token_ids:
            token_id = int(raw_id)

            if token_id < 0 or token_id >= self.vocab_size:
                raise ValueError(f"Token ID out of range: {token_id}")

            if token_id == self.blank_id:
                previous_id = token_id
                continue

            if collapse_repeats and token_id == previous_id:
                continue

            output.append(self.vocabulary[token_id])
            previous_id = token_id

        return "".join(output)

    def save(self, path: str | Path) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "format_version": self.FORMAT_VERSION,
            "vocabulary": self.vocabulary,
        }

        destination.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: str | Path) -> STTTokenizer:
        source = Path(path)
        payload = json.loads(source.read_text(encoding="utf-8"))

        if payload.get("format_version") != cls.FORMAT_VERSION:
            raise ValueError("Unsupported tokenizer format version.")

        vocabulary = payload.get("vocabulary")
        if not isinstance(vocabulary, list) or not all(
            isinstance(token, str) for token in vocabulary
        ):
            raise ValueError("Invalid tokenizer vocabulary.")

        return cls(vocabulary)
