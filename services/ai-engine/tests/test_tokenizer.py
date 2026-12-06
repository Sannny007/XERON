import tempfile
import unittest
from pathlib import Path

from xeron_ai.tokenizer import CharTokenizer, normalize


class TokenizerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tok = CharTokenizer.train(["time kya hai", "add task dudh lana"], max_len=16)

    def test_normalize(self) -> None:
        self.assertEqual(normalize("  HeLLo   XERON "), "hello xeron")

    def test_encode_has_fixed_length_and_markers(self) -> None:
        ids = self.tok.encode("time")
        self.assertEqual(len(ids), 16)
        self.assertEqual(ids[0], self.tok.index["<bos>"])
        self.assertEqual(ids[5], self.tok.index["<eos>"])
        self.assertEqual(ids[-1], self.tok.pad_id)

    def test_roundtrip(self) -> None:
        self.assertEqual(self.tok.decode(self.tok.encode("time kya hai")), "time kya hai")

    def test_unknown_character(self) -> None:
        ids = self.tok.encode("§")
        self.assertIn(self.tok.index["<unk>"], ids)
        self.assertEqual(self.tok.decode(ids), "?")

    def test_long_text_is_truncated_but_keeps_end_marker(self) -> None:
        ids = self.tok.encode("a" * 100)
        self.assertEqual(len(ids), 16)
        self.assertEqual(ids[-1], self.tok.index["<eos>"])

    def test_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tokenizer.json"
            self.tok.save(path)
            loaded = CharTokenizer.load(path)
        self.assertEqual(loaded.vocab, self.tok.vocab)
        self.assertEqual(loaded.encode("time"), self.tok.encode("time"))


if __name__ == "__main__":
    unittest.main()