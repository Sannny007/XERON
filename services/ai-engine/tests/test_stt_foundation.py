
import tempfile
import unittest
from pathlib import Path

import torch

from xeron_ai.stt_model import STTConfig, STTModel, create_ctc_loss
from xeron_ai.stt_tokenizer import STTTokenizer


class TestSTTTokenizer(unittest.TestCase):
    def setUp(self) -> None:
        self.tokenizer = STTTokenizer.from_texts(
            [
                "मुझे पानी चाहिए",
                "hello xeron",
                "Mujhe paani chahiye",
            ]
        )

    def test_supports_devanagari_and_english(self) -> None:
        hindi = "मुझे पानी चाहिए"
        english = "hello xeron"

        self.assertEqual(
            self.tokenizer.decode(self.tokenizer.encode(hindi), collapse_repeats=False),
            hindi,
        )
        self.assertEqual(
            self.tokenizer.decode(self.tokenizer.encode(english), collapse_repeats=False),
            english,
        )

    def test_normalizes_whitespace_and_english_case(self) -> None:
        encoded = self.tokenizer.encode("  HELLO   XERON  ")
        decoded = self.tokenizer.decode(encoded, collapse_repeats=False)

        self.assertEqual(decoded, "hello xeron")

    def test_unknown_character_uses_unknown_id(self) -> None:
        tokenizer = STTTokenizer.from_texts(["hello"])
        encoded = tokenizer.encode("hello🙂")

        self.assertEqual(encoded[-1], tokenizer.unk_id)

    def test_ctc_decoder_collapses_repeats_and_blanks(self) -> None:
        tokenizer = STTTokenizer.from_texts(["a"])

        a_id = tokenizer.token_to_id["a"]
        decoded = tokenizer.decode(
            [a_id, a_id, tokenizer.blank_id, a_id]
        )

        self.assertEqual(decoded, "aa")

    def test_encode_preserves_repeated_characters(self) -> None:
        tokenizer = STTTokenizer.from_texts(["hello"])
        encoded = tokenizer.encode("ll")

        self.assertEqual(len(encoded), 2)
        self.assertEqual(encoded[0], encoded[1])

    def test_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stt-tokenizer.json"

            self.tokenizer.save(path)
            loaded = STTTokenizer.load(path)

            self.assertEqual(loaded.vocabulary, self.tokenizer.vocabulary)
            self.assertEqual(
                loaded.encode("मुझे पानी चाहिए"),
                self.tokenizer.encode("मुझे पानी चाहिए"),
            )

    def test_rejects_invalid_vocabulary(self) -> None:
        with self.assertRaises(ValueError):
            STTTokenizer(["<unk>", "<blank>"])

    def test_rejects_empty_training_texts(self) -> None:
        with self.assertRaises(ValueError):
            STTTokenizer.from_texts(["", "   "])


class TestSTTModel(unittest.TestCase):
    def setUp(self) -> None:
        torch.manual_seed(1337)
        self.config = STTConfig(vocab_size=32)
        self.model = STTModel(self.config)

    def test_forward_output_shapes(self) -> None:
        features = torch.randn(2, 80, 40)
        lengths = torch.tensor([80, 65], dtype=torch.long)

        log_probs, output_lengths = self.model(features, lengths)

        self.assertEqual(tuple(log_probs.shape), (20, 2, 32))
        self.assertEqual(output_lengths.tolist(), [20, 17])

    def test_output_probabilities_are_finite(self) -> None:
        features = torch.randn(2, 80, 40)
        lengths = torch.tensor([80, 65], dtype=torch.long)

        log_probs, _ = self.model(features, lengths)

        self.assertTrue(torch.isfinite(log_probs).all().item())

    def test_model_supports_gradient_backpropagation(self) -> None:
        features = torch.randn(2, 80, 40)
        lengths = torch.tensor([80, 72], dtype=torch.long)

        log_probs, _ = self.model(features, lengths)
        loss = -log_probs.mean()
        loss.backward()

        self.assertIsNotNone(self.model.classifier.weight.grad)
        self.assertTrue(
            torch.isfinite(self.model.classifier.weight.grad).all().item()
        )

    def test_rejects_wrong_feature_count(self) -> None:
        features = torch.randn(2, 80, 39)
        lengths = torch.tensor([80, 80])

        with self.assertRaises(ValueError):
            self.model(features, lengths)

    def test_rejects_invalid_lengths(self) -> None:
        features = torch.randn(2, 80, 40)

        with self.assertRaises(ValueError):
            self.model(features, torch.tensor([80, 0]))

        with self.assertRaises(ValueError):
            self.model(features, torch.tensor([80, 81]))

    def test_parameter_count_is_positive(self) -> None:
        self.assertGreater(self.model.count_parameters(), 0)

    def test_ctc_loss_uses_blank_zero(self) -> None:
        loss_function = create_ctc_loss(blank_id=0)

        log_probs = torch.randn(12, 2, 32).log_softmax(dim=-1)
        targets = torch.tensor([3, 4, 5, 6], dtype=torch.long)
        input_lengths = torch.tensor([12, 10], dtype=torch.long)
        target_lengths = torch.tensor([2, 2], dtype=torch.long)

        loss = loss_function(
            log_probs,
            targets,
            input_lengths,
            target_lengths,
        )

        self.assertTrue(torch.isfinite(loss).item())


if __name__ == "__main__":
    unittest.main()
