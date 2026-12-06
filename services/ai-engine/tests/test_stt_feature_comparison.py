import unittest

import torch

from xeron_ai.compare_stt_features import normalize_features, score_predictions


class TestSTTFeatureComparison(unittest.TestCase):
    def test_cmvn_normalizes_each_feature_and_handles_constant_bands(self):
        features = torch.tensor(
            [
                [1.0, 4.0, 7.0],
                [2.0, 4.0, 9.0],
                [3.0, 4.0, 11.0],
            ]
        )

        normalized = normalize_features(features)

        self.assertTrue(torch.isfinite(normalized).all())
        self.assertTrue(
            torch.allclose(
                normalized.mean(dim=0),
                torch.tensor([0.0, 0.0, 0.0]),
                atol=1e-6,
            )
        )
        self.assertTrue(
            torch.allclose(
                normalized.std(dim=0, unbiased=False),
                torch.tensor([1.0, 0.0, 1.0]),
                atol=1e-5,
            )
        )

    def test_cmvn_rejects_invalid_feature_shapes(self):
        with self.assertRaises(ValueError):
            normalize_features(torch.empty(0, 40))

        with self.assertRaises(ValueError):
            normalize_features(torch.zeros(40))

    def test_scores_predictions_across_all_samples(self):
        scores = score_predictions(
            ["नमस्ते दुनिया", "कैसे हो"],
            ["नमस्ते दुनिया", "कैसे"],
        )

        self.assertEqual(scores["cer"], 0.15)
        self.assertEqual(scores["wer"], 0.25)


if __name__ == "__main__":
    unittest.main()
