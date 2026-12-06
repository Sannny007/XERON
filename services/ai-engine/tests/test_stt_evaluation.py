
import unittest

from xeron_ai.evaluate_stt import (
    calculate_error_rates,
    decode_prediction,
    edit_distance,
)
from xeron_ai.stt_tokenizer import STTTokenizer


class TestSTTEvaluation(unittest.TestCase):
    def test_edit_distance_for_identical_sequences(self):
        self.assertEqual(edit_distance("नमस्ते", "नमस्ते"), 0)

    def test_edit_distance_counts_insertions_deletions_and_substitutions(self):
        self.assertEqual(edit_distance("किताब", "किताबें"), 2)
        self.assertEqual(edit_distance("cat", "cut"), 1)

    def test_error_rates_for_identical_text(self):
        result = calculate_error_rates(
            "नमस्ते दुनिया",
            "नमस्ते दुनिया",
        )
        self.assertEqual(result["cer"], 0.0)
        self.assertEqual(result["wer"], 0.0)

    def test_error_rates_for_empty_reference(self):
        result = calculate_error_rates("", "hello")
        self.assertEqual(result["cer"], 0.0)
        self.assertEqual(result["wer"], 0.0)

    def test_ctc_prediction_decoding(self):
        tokenizer = STTTokenizer.from_texts(["हेलो"])
        ids = tokenizer.encode("हेलो")
        decoded = decode_prediction(ids, tokenizer)
        self.assertEqual(decoded, "हेलो")

    def test_unknown_prediction_uses_single_replacement_character(self):
        tokenizer = STTTokenizer.from_texts(["हेलो"])
        decoded = decode_prediction([tokenizer.unk_id], tokenizer)
        self.assertEqual(decoded, "\uFFFD")


if __name__ == "__main__":
    unittest.main()
