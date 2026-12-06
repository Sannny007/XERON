
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import torch
from torch.nn.utils.rnn import pad_sequence
from torch.utils.data import Dataset

from .stt_audio import load_audio_features
from .stt_tokenizer import STTTokenizer


@dataclass(frozen=True)
class ManifestRecord:
    audio_path: Path
    transcript: str


class STTDataset(Dataset):
    """
    Common Voice style TSV dataset.

    Expected TSV columns:
        path, sentence

    Audio paths are resolved relative to dataset_dir.
    Audio is decoded on demand and is never copied into the project.
    """

    def __init__(
        self,
        dataset_dir: str | Path,
        manifest_path: str | Path,
        tokenizer: STTTokenizer,
        *,
        cache_features: bool = False,
    ) -> None:
        self.dataset_dir = Path(dataset_dir).resolve()
        self.manifest_path = Path(manifest_path).resolve()
        self.tokenizer = tokenizer
        self.cache_features = cache_features
        self._feature_cache: dict[int, torch.Tensor] = {}

        if not self.dataset_dir.is_dir():
            raise NotADirectoryError(self.dataset_dir)

        if not self.manifest_path.is_file():
            raise FileNotFoundError(self.manifest_path)

        self.records: list[ManifestRecord] = []
        self.skipped_empty_transcripts = 0

        with self.manifest_path.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as file:
            reader = csv.DictReader(file, delimiter="\t")

            required = {"path", "sentence"}
            columns = set(reader.fieldnames or [])

            if not required.issubset(columns):
                raise ValueError(
                    "Manifest must contain 'path' and 'sentence' columns."
                )

            for line_number, row in enumerate(reader, start=2):
                relative_path = (row.get("path") or "").strip()
                transcript = self.tokenizer.normalize(
                    row.get("sentence") or ""
                )

                if not relative_path or not transcript:
                    self.skipped_empty_transcripts += 1
                    continue

                candidate = (self.dataset_dir / relative_path).resolve()

                # Prevent paths from escaping the selected dataset directory.
                if not candidate.is_relative_to(self.dataset_dir):
                    raise ValueError(
                        f"Unsafe audio path at TSV line {line_number}."
                    )

                self.records.append(
                    ManifestRecord(
                        audio_path=candidate,
                        transcript=transcript,
                    )
                )

        if not self.records:
            raise ValueError("Manifest contains no usable records.")

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, index: int) -> dict[str, Any]:
        record = self.records[index]
        features_tensor = self._feature_cache.get(index)

        if features_tensor is None:
            try:
                features = load_audio_features(record.audio_path)
            except Exception as error:
                raise RuntimeError(
                    f"STT sample {index} failed: {record.audio_path}"
                ) from error

            if features.ndim != 2 or features.shape[1] != 40:
                raise ValueError(
                    f"Expected [time, 40] features, got {features.shape}."
                )

            if features.shape[0] < 1:
                raise ValueError("Audio produced no feature frames.")

            features_tensor = torch.from_numpy(features).to(torch.float32)
            if self.cache_features:
                self._feature_cache[index] = features_tensor

        targets = self.tokenizer.encode(record.transcript)

        if not targets:
            raise ValueError("Transcript produced an empty target sequence.")

        return {
            "features": features_tensor,
            "targets": torch.tensor(targets, dtype=torch.long),
            "transcript": record.transcript,
            "path": str(record.audio_path),
        }

    def validate_audio_files(
        self,
        *,
        decode_audio: bool = False,
    ) -> dict[str, Any]:
        """
        Scan the manifest for missing files.

        Set decode_audio=True to also attempt decoding and feature extraction.
        This can take time because every clip is processed.
        """
        missing: list[str] = []
        unreadable: list[str] = []

        for record in self.records:
            if not record.audio_path.is_file():
                missing.append(str(record.audio_path))
                continue

            if decode_audio:
                try:
                    load_audio_features(record.audio_path)
                except Exception as error:
                    unreadable.append(
                        f"{record.audio_path}: {error}"
                    )

        return {
            "checked": len(self.records),
            "missing_count": len(missing),
            "missing": missing,
            "unreadable_count": len(unreadable),
            "unreadable": unreadable,
            "decode_checked": decode_audio,
        }


def collate_ctc_batch(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Prepare a variable-length batch for STTModel and torch.nn.CTCLoss.

    features:       [batch, max_time, 40]
    feature_lengths:[batch] raw feature lengths for STTModel.forward
    targets:        concatenated 1D CTC targets
    target_lengths: [batch]
    """
    if not samples:
        raise ValueError("Cannot collate an empty batch.")

    feature_tensors = [sample["features"] for sample in samples]
    target_tensors = [sample["targets"] for sample in samples]

    for features in feature_tensors:
        if features.ndim != 2 or features.shape[1] != 40:
            raise ValueError("Every feature tensor must have shape [time, 40].")
        if features.shape[0] < 1:
            raise ValueError("Feature sequences cannot be empty.")

    for targets in target_tensors:
        if targets.ndim != 1 or targets.numel() < 1:
            raise ValueError("Every target must be a non-empty 1D tensor.")

    feature_lengths = torch.tensor(
        [item.shape[0] for item in feature_tensors],
        dtype=torch.long,
    )
    target_lengths = torch.tensor(
        [item.numel() for item in target_tensors],
        dtype=torch.long,
    )

    # Two stride-2 convolutions in STTModel produce ceil(time / 4) frames.
    output_lengths = (feature_lengths + 3) // 4

    # CTC needs an extra frame for each adjacent repeated target token.
    minimum_ctc_lengths = torch.tensor(
        [
            target.numel()
            + int((target[1:] == target[:-1]).sum().item())
            for target in target_tensors
        ],
        dtype=torch.long,
    )

    invalid = output_lengths < minimum_ctc_lengths
    if torch.any(invalid):
        bad_indices = torch.where(invalid)[0].tolist()
        raise ValueError(
            "Some samples are too short for CTC alignment. "
            f"Batch positions: {bad_indices}"
        )

    features = pad_sequence(
        feature_tensors,
        batch_first=True,
        padding_value=0.0,
    )

    targets = torch.cat(target_tensors, dim=0)

    return {
        "features": features,
        "feature_lengths": feature_lengths,
        "targets": targets,
        "target_lengths": target_lengths,
        "transcripts": [sample["transcript"] for sample in samples],
        "paths": [sample["path"] for sample in samples],
    }
