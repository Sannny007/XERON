
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

from xeron_ai.stt_data import STTDataset, collate_ctc_batch
from xeron_ai.stt_tokenizer import STTTokenizer


class TestSTTDataset(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.clips = self.root / "clips"
        self.clips.mkdir()

        (self.clips / "one.mp3").touch()
        (self.clips / "two.mp3").touch()

        self.manifest = self.root / "train.tsv"

        with self.manifest.open(
            "w",
            encoding="utf-8",
            newline="",
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["path", "sentence"],
                delimiter="\t",
            )
            writer.writeheader()
            writer.writerow({
                "path": "clips/one.mp3",
                "sentence": "नमस्ते दुनिया",
            })
            writer.writerow({
                "path": "clips/two.mp3",
                "sentence": "भारत",
            })

        self.tokenizer = STTTokenizer.from_texts([
            "नमस्ते दुनिया",
            "भारत",
        ])

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_manifest_loading(self):
        dataset = STTDataset(
            self.root,
            self.manifest,
            self.tokenizer,
        )

        self.assertEqual(len(dataset), 2)
        self.assertEqual(dataset.skipped_empty_transcripts, 0)

    def test_dataset_item(self):
        dataset = STTDataset(
            self.root,
            self.manifest,
            self.tokenizer,
        )

        fake_features = np.ones((40, 40), dtype=np.float32)

        with patch(
            "xeron_ai.stt_data.load_audio_features",
            return_value=fake_features,
        ):
            item = dataset[0]

        self.assertEqual(tuple(item["features"].shape), (40, 40))
        self.assertEqual(item["features"].dtype, torch.float32)
        self.assertGreater(item["targets"].numel(), 0)
        self.assertEqual(item["transcript"], "नमस्ते दुनिया")

    def test_feature_cache_avoids_redecoding_samples(self):
        dataset = STTDataset(
            self.root,
            self.manifest,
            self.tokenizer,
            cache_features=True,
        )
        fake_features = np.ones((40, 40), dtype=np.float32)

        with patch(
            "xeron_ai.stt_data.load_audio_features",
            return_value=fake_features,
        ) as load_features:
            first = dataset[0]
            second = dataset[0]

        load_features.assert_called_once_with(dataset.records[0].audio_path)
        torch.testing.assert_close(first["features"], second["features"])

    def test_missing_audio_is_reported(self):
        dataset = STTDataset(
            self.root,
            self.manifest,
            self.tokenizer,
        )

        (self.clips / "one.mp3").unlink()

        report = dataset.validate_audio_files()

        self.assertEqual(report["checked"], 2)
        self.assertEqual(report["missing_count"], 1)
        self.assertFalse(report["decode_checked"])

    def test_unsafe_manifest_path_is_rejected(self):
        unsafe_manifest = self.root / "unsafe.tsv"

        with unsafe_manifest.open(
            "w",
            encoding="utf-8",
            newline="",
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["path", "sentence"],
                delimiter="\t",
            )
            writer.writeheader()
            writer.writerow({
                "path": "../outside.mp3",
                "sentence": "नमस्ते",
            })

        with self.assertRaises(ValueError):
            STTDataset(
                self.root,
                unsafe_manifest,
                self.tokenizer,
            )


class TestCTCCollation(unittest.TestCase):
    def make_sample(self, feature_length, target_ids):
        return {
            "features": torch.ones(feature_length, 40),
            "targets": torch.tensor(target_ids, dtype=torch.long),
            "transcript": "sample",
            "path": "sample.mp3",
        }

    def test_variable_length_batch(self):
        batch = collate_ctc_batch([
            self.make_sample(40, [2, 3, 4]),
            self.make_sample(32, [5, 6]),
        ])

        self.assertEqual(tuple(batch["features"].shape), (2, 40, 40))
        self.assertEqual(batch["feature_lengths"].tolist(), [40, 32])
        self.assertEqual(batch["target_lengths"].tolist(), [3, 2])
        self.assertEqual(batch["targets"].tolist(), [2, 3, 4, 5, 6])

    def test_ctc_repeated_tokens_need_extra_frame(self):
        # 8 feature frames become 2 model output frames.
        # [2, 2] needs at least 3 CTC frames.
        with self.assertRaises(ValueError):
            collate_ctc_batch([
                self.make_sample(8, [2, 2]),
            ])

    def test_empty_batch_rejected(self):
        with self.assertRaises(ValueError):
            collate_ctc_batch([])


if __name__ == "__main__":
    unittest.main()
