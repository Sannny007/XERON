from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import torch

from xeron_ai.evaluate_stt import calculate_error_rates
from xeron_ai.overfit_stt import (
    DEFAULT_DATASET_DIR,
    DEFAULT_OUTPUT_DIR as EXPERIMENT_ROOT,
    create_fresh_output_directory,
    evaluate_batch,
    feature_statistics,
    select_indices,
    train_step,
)
from xeron_ai.stt_data import STTDataset, collate_ctc_batch
from xeron_ai.stt_model import STTConfig, STTModel, create_ctc_loss
from xeron_ai.stt_tokenizer import STTTokenizer
from xeron_ai.train_stt import build_tokenizer, set_seed


DEFAULT_OUTPUT_DIR = EXPERIMENT_ROOT / "cmvn-comparison" / "run-001"
MIN_SAMPLES = 8
MAX_SAMPLES = 16


def normalize_features(features: torch.Tensor) -> torch.Tensor:
    if features.ndim != 2 or features.shape[0] < 1:
        raise ValueError("features must have shape [time, feature_count].")
    if not torch.isfinite(features).all().item():
        raise ValueError("features contain non-finite values.")

    mean = features.mean(dim=0, keepdim=True)
    std = features.std(dim=0, keepdim=True, unbiased=False).clamp_min(1e-5)
    normalized = (features - mean) / std
    if not torch.isfinite(normalized).all().item():
        raise RuntimeError("Feature normalization produced non-finite values.")
    return normalized


def load_ctc_valid_samples(
    dataset: STTDataset,
    sample_count: int,
    seed: int,
) -> tuple[list[dict[str, Any]], list[int]]:
    candidates = select_indices(len(dataset), len(dataset), seed)
    samples: list[dict[str, Any]] = []
    selected_indices: list[int] = []

    for index in candidates:
        sample = dataset[index]
        targets = sample["targets"]
        required_frames = targets.numel() + int(
            (targets[1:] == targets[:-1]).sum().item()
        )
        output_frames = (sample["features"].shape[0] + 3) // 4
        if output_frames < required_frames:
            continue

        samples.append(sample)
        selected_indices.append(index)
        if len(samples) == sample_count:
            return samples, selected_indices

    raise RuntimeError(
        f"Found only {len(samples)} CTC-valid clips; needed {sample_count}."
    )


def score_predictions(
    references: list[str],
    predictions: list[str],
) -> dict[str, float]:
    char_errors = 0
    char_count = 0
    word_errors = 0
    word_count = 0

    for reference, prediction in zip(references, predictions, strict=True):
        result = calculate_error_rates(reference, prediction)
        char_errors += int(result["char_errors"])
        char_count += int(result["char_count"])
        word_errors += int(result["word_errors"])
        word_count += int(result["word_count"])

    return {
        "cer": char_errors / char_count if char_count else 0.0,
        "wer": word_errors / word_count if word_count else 0.0,
    }


def save_selection(
    path: Path,
    train_dataset: STTDataset,
    train_indices: list[int],
    dev_dataset: STTDataset,
    dev_indices: list[int],
    seed: int,
    dev_seed: int,
) -> None:
    def records(dataset: STTDataset, indices: list[int]) -> list[dict[str, Any]]:
        return [
            {
                "usable_record_index": index,
                "audio_path": str(dataset.records[index].audio_path),
                "transcript": dataset.records[index].transcript,
            }
            for index in indices
        ]

    path.write_text(
        json.dumps(
            {
                "train_seed": seed,
                "dev_seed": dev_seed,
                "selection_method": "random.Random(seed).sample",
                "train_manifest": str(train_dataset.manifest_path),
                "dev_manifest": str(dev_dataset.manifest_path),
                "train_samples": records(train_dataset, train_indices),
                "dev_samples": records(dev_dataset, dev_indices),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def transform_samples(
    samples: list[dict[str, Any]],
    *,
    use_cmvn: bool,
) -> list[dict[str, Any]]:
    if not use_cmvn:
        return samples
    return [
        {**sample, "features": normalize_features(sample["features"])}
        for sample in samples
    ]


def run_condition(
    *,
    name: str,
    seed: int,
    steps: int,
    report_every: int,
    train_batch: dict[str, Any],
    dev_batch: dict[str, Any],
    tokenizer: STTTokenizer,
    output_dir: Path,
    metrics_writer: csv.DictWriter,
    metrics_file: Any,
    predictions_file: Any,
) -> None:
    set_seed(seed)
    config = STTConfig(vocab_size=tokenizer.vocab_size)
    model = STTModel(config)
    criterion = create_ctc_loss(blank_id=tokenizer.blank_id)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=1e-3,
        weight_decay=1e-4,
    )

    for step in range(steps + 1):
        gradient_norm: float | None = None
        if step > 0:
            _, gradient_norm = train_step(
                model,
                train_batch,
                criterion,
                optimizer,
            )

        if (
            step == 0
            or step == 1
            or step % report_every == 0
            or step == steps
        ):
            train_loss, _ = evaluate_batch(
                model,
                train_batch,
                criterion,
                tokenizer,
            )
            dev_loss, dev_predictions = evaluate_batch(
                model,
                dev_batch,
                criterion,
                tokenizer,
            )
            scores = score_predictions(
                dev_batch["transcripts"],
                dev_predictions,
            )
            metrics_writer.writerow({
                "condition": name,
                "step": step,
                "train_ctc_loss": f"{train_loss:.8f}",
                "dev_ctc_loss": f"{dev_loss:.8f}",
                "dev_cer": f"{scores['cer']:.8f}",
                "dev_wer": f"{scores['wer']:.8f}",
                "gradient_norm": (
                    "" if gradient_norm is None else f"{gradient_norm:.8f}"
                ),
            })
            metrics_file.flush()
            print(
                f"{name} step {step}: train CTC={train_loss:.4f}, "
                f"dev CTC={dev_loss:.4f}, dev CER={scores['cer']:.2%}, "
                f"dev WER={scores['wer']:.2%}"
            )

            if step == steps:
                for index, (reference, prediction) in enumerate(
                    zip(
                        dev_batch["transcripts"],
                        dev_predictions,
                        strict=True,
                    ),
                    start=1,
                ):
                    print(f"  dev[{index}] ref : {reference}")
                    print(f"          pred: {prediction}")
                    predictions_file.write(json.dumps(
                        {
                            "condition": name,
                            "step": step,
                            "sample": index,
                            "reference": reference,
                            "prediction": prediction,
                        },
                        ensure_ascii=False,
                    ) + "\n")
                predictions_file.flush()

    torch.save(
        {
            "format_version": 1,
            "condition": name,
            "seed": seed,
            "steps": steps,
            "model_config": {
                "vocab_size": config.vocab_size,
                "input_features": config.input_features,
                "conv_channels": config.conv_channels,
                "rnn_hidden_size": config.rnn_hidden_size,
                "rnn_layers": config.rnn_layers,
                "dropout": config.dropout,
            },
            "model_state_dict": model.state_dict(),
        },
        output_dir / f"{name}.pt",
    )


def run_comparison(
    *,
    dataset_dir: Path = DEFAULT_DATASET_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    sample_count: int = 8,
    steps: int = 300,
    seed: int = 1337,
    report_every: int = 25,
) -> None:
    if not MIN_SAMPLES <= sample_count <= MAX_SAMPLES:
        raise ValueError(
            f"sample_count must be between {MIN_SAMPLES} and {MAX_SAMPLES}."
        )
    if steps < 1 or report_every < 1:
        raise ValueError("steps and report_every must be positive.")
    if output_dir.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output directory: {output_dir}"
        )

    experiment_root = EXPERIMENT_ROOT.resolve()
    resolved_output = output_dir.resolve()
    if (
        resolved_output != experiment_root
        and not resolved_output.is_relative_to(experiment_root)
    ):
        raise ValueError(
            f"Output must be inside the experiment directory: {experiment_root}"
        )

    dataset_dir = dataset_dir.resolve()
    train_manifest = dataset_dir / "train.tsv"
    dev_manifest = dataset_dir / "dev.tsv"
    clips_dir = dataset_dir / "clips"
    for path in (train_manifest, dev_manifest):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not clips_dir.is_dir():
        raise NotADirectoryError(clips_dir)

    tokenizer = build_tokenizer(train_manifest)
    train_dataset = STTDataset(clips_dir, train_manifest, tokenizer)
    dev_dataset = STTDataset(clips_dir, dev_manifest, tokenizer)
    train_samples, train_indices = load_ctc_valid_samples(
        train_dataset,
        sample_count,
        seed,
    )
    dev_samples, dev_indices = load_ctc_valid_samples(
        dev_dataset,
        sample_count,
        seed + 1,
    )

    output_dir = create_fresh_output_directory(output_dir)
    save_selection(
        output_dir / "selection.json",
        train_dataset,
        train_indices,
        dev_dataset,
        dev_indices,
        seed,
        seed + 1,
    )
    tokenizer.save(output_dir / "tokenizer.json")

    raw_train_stats = feature_statistics(collate_ctc_batch(train_samples))
    cmvn_train_samples = transform_samples(train_samples, use_cmvn=True)
    cmvn_dev_samples = transform_samples(dev_samples, use_cmvn=True)
    normalized_train_stats = feature_statistics(
        collate_ctc_batch(cmvn_train_samples)
    )
    (output_dir / "feature_statistics.json").write_text(
        json.dumps(
            {
                "raw_train": raw_train_stats,
                "utterance_cmvn_train": normalized_train_stats,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    raw_train_batch = collate_ctc_batch(train_samples)
    raw_dev_batch = collate_ctc_batch(dev_samples)
    cmvn_train_batch = collate_ctc_batch(cmvn_train_samples)
    cmvn_dev_batch = collate_ctc_batch(cmvn_dev_samples)

    metrics_path = output_dir / "metrics.csv"
    predictions_path = output_dir / "dev_predictions.jsonl"
    with (
        metrics_path.open("w", encoding="utf-8", newline="") as metrics_file,
        predictions_path.open("w", encoding="utf-8") as predictions_file,
    ):
        metrics_writer = csv.DictWriter(
            metrics_file,
            fieldnames=[
                "condition",
                "step",
                "train_ctc_loss",
                "dev_ctc_loss",
                "dev_cer",
                "dev_wer",
                "gradient_norm",
            ],
        )
        metrics_writer.writeheader()
        metrics_file.flush()

        print(
            f"Comparing raw features vs per-utterance CMVN: "
            f"{sample_count} train + {sample_count} dev clips, seed={seed}, "
            f"steps={steps}. Device: CPU."
        )
        run_condition(
            name="raw",
            seed=seed,
            steps=steps,
            report_every=report_every,
            train_batch=raw_train_batch,
            dev_batch=raw_dev_batch,
            tokenizer=tokenizer,
            output_dir=output_dir,
            metrics_writer=metrics_writer,
            metrics_file=metrics_file,
            predictions_file=predictions_file,
        )
        run_condition(
            name="utterance_cmvn",
            seed=seed,
            steps=steps,
            report_every=report_every,
            train_batch=cmvn_train_batch,
            dev_batch=cmvn_dev_batch,
            tokenizer=tokenizer,
            output_dir=output_dir,
            metrics_writer=metrics_writer,
            metrics_file=metrics_file,
            predictions_file=predictions_file,
        )

    print(f"Artifacts: {output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare raw log-Mel features with per-utterance CMVN "
            "on small fixed Common Voice subsets."
        )
    )
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument("--report-every", type=int, default=25)
    args = parser.parse_args()

    if not MIN_SAMPLES <= args.samples <= MAX_SAMPLES:
        parser.error(f"samples must be between {MIN_SAMPLES} and {MAX_SAMPLES}.")
    if args.steps < 1 or args.report_every < 1:
        parser.error("steps and report-every must be positive.")

    run_comparison(
        dataset_dir=args.dataset_dir,
        output_dir=args.output_dir,
        sample_count=args.samples,
        steps=args.steps,
        seed=args.seed,
        report_every=args.report_every,
    )


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
