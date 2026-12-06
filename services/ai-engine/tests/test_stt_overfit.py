import tempfile
import unittest
from pathlib import Path

import torch

from xeron_ai.overfit_stt import (
    create_fresh_output_directory,
    feature_statistics,
    run_experiment,
    select_indices,
    train_step,
)
from xeron_ai.stt_model import STTConfig, STTModel, create_ctc_loss


class TestSTTOverfitHelpers(unittest.TestCase):
    def test_fixed_seed_selects_same_indices(self):
        first = select_indices(100, 8, 1337)
        second = select_indices(100, 8, 1337)

        self.assertEqual(first, second)
        self.assertEqual(len(set(first)), 8)

    def test_selection_rejects_out_of_range_count(self):
        with self.assertRaises(ValueError):
            select_indices(4, 8, 1337)

    def test_output_directory_must_be_new(self):
        with tempfile.TemporaryDirectory() as temporary:
            existing = Path(temporary) / "existing"
            existing.mkdir()
            sentinel = existing / "keep.txt"
            sentinel.write_text("keep", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                create_fresh_output_directory(existing)

            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")

    def test_experiment_output_is_confined_to_configured_data_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                run_experiment(
                    dataset_dir=Path(temporary) / "missing-data",
                    output_dir=Path(temporary) / "outside",
                )

    def test_feature_statistics_ignore_padded_frames(self):
        batch = {
            "features": torch.tensor(
                [
                    [[1.0] * 40, [3.0] * 40, [100.0] * 40],
                    [[5.0] * 40, [7.0] * 40, [9.0] * 40],
                ]
            ),
            "feature_lengths": torch.tensor([2, 3]),
        }

        stats = feature_statistics(batch)

        self.assertEqual(stats["min"], 1.0)
        self.assertEqual(stats["max"], 9.0)
        self.assertEqual(stats["mean"], 5.0)

    def test_train_step_produces_finite_nonzero_gradients(self):
        torch.manual_seed(7)
        model = STTModel(STTConfig(
            vocab_size=4,
            conv_channels=4,
            rnn_hidden_size=4,
            dropout=0.0,
        ))
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
        batch = {
            "features": torch.randn(2, 24, 40),
            "feature_lengths": torch.tensor([24, 20]),
            "targets": torch.tensor([2, 3]),
            "target_lengths": torch.tensor([1, 1]),
        }
        criterion = create_ctc_loss()

        loss, gradient_norm = train_step(
            model,
            batch,
            criterion,
            optimizer,
        )

        self.assertTrue(torch.isfinite(torch.tensor(loss)))
        self.assertGreater(gradient_norm, 0)


if __name__ == "__main__":
    unittest.main()
