"""XERON character tokenizer, written from scratch (no pretrained vocabulary)."""

from __future__ import annotations

import json
import unicodedata
from collections import Counter
from pathlib import Path

PAD, UNK, BOS, EOS = "<pad>", "<unk>", "<bos>", "<eos>"
SPECIALS = [PAD, UNK, BOS, EOS]

def normalize(text: str) -> str:
  """Unify unicode forms, lowercase and collapse whitespace."""
  return " ".join(unicodedata.normalize("NFKC", text).lower().split())


class CharTokenizer:
  def __init__(self, vocab: list[str], max_len: int = 64) -> None:
    if vocab[: len(SPECIALS)] != SPECIALS:
      raise ValueError("vocab must start with the special tokens")
    self.vocab = vocab
    self.max_len = max_len
    self.index = {token: i for i, token in enumerate(vocab)}

  @classmethod
  def train(cls, texts: list[str], max_len: int = 64, min_count: int = 1) -> "CharTokenizer":
    counts: Counter[str] = Counter()
    for text in texts:
      counts.update(normalize(text))
    chars = [c for c, n in sorted(counts.items(), key=lambda item: (-item[1], item[0])) if n >= min_count]
    return cls(SPECIALS + chars, max_len)


  @property
  def size(self) -> int:
    return len(self.vocab)

  @property
  def pad_id(self) -> int:
    return self.index[PAD]


  def encode(self, text: str) -> list[int]:
    unk = self.index[UNK]
    body = [self.index.get(c, unk) for c in normalize(text)][: self.max_len - 2]
    ids = [self.index[BOS], *body, self.index[EOS]]
    return ids + [self.pad_id] * (self.max_len - len(ids))


  def decode(self, ids: list[int]) -> str:
    chars = []
    for i in ids:
      token = self.vocab[i]
      if token in (PAD, BOS, EOS):
        continue
      chars.append("?" if token == UNK else token)
    return "".join(chars)


  def save(self, path: Path) -> None:
    data = {"vocab": self.vocab, "max_len": self.max_len}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")



  @classmethod
  def load(cls, path: Path) -> "CharTokenizer":
    data = json.loads(path.read_text(encoding="utf-8"))
    return cls(data["vocab"], data["max_len"])

    