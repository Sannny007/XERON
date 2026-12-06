from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path
from typing import Any

import torch

from xeron_ai.evaluate_stt import decode_prediction
from xeron_ai.stt_data import STTDataset, collate_ctc_batch
from xeron_ai.stt_model import STTConfig, STTModel, create_ctc_loss
from xeron_ai.stt_tokenizer import STTTokenizer
from xeron_ai.train_stt import build_tokenizer, set_seed


DEFAULT_DATASET_DIR = Path(
    r"D:\XERON-DATA\common-voice-hi-27"
    r"\cv-corpus-27.0-2026-09-11\hi"
)
DEFAULT_OUTPUT_DIR = Path(r"D:\XERON-DATA\stt-hi-overfit-test")
MIN_SAMPLES = 8
MAX_SAMPLES = 16


def select_indices(
    dataset_size: int,
    sample_count: int,
    seed: int,
) -> list[int]:
    if dataset_size < 1:
        raise ValueError("The training dataset contains no usable records.")
    if sample_count < 1 or sample_count > dataset_size:
        raise ValueError(
            "sample_count must be positive and no greater than dataset_size."
        )

    return random.Random(seed).sample(range(dataset_size), sample_count)


def create_fresh_output_directory(path: Path) -> Path:
    destination = path.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.mkdir(exist_ok=False)
    return destination


def feature_statistics(batch: dict[str, Any]) -> dict[str, float]:
    valid_features = torch.cat(
        [
            batch["features"][index, :int(length)]
            for index, length in enumerate(batch["feature_lengths"])
        ],
        dim=0,
    )
    if not torch.isfinite(valid_features).all().item():
        raise RuntimeError("Feature batch contains non-finite values.")

    return {
        "min": float(valid_features.min().item()),
        "max": float(valid_features.max().item()),
        "mean": float(valid_features.mean().item()),
        "std": float(valid_features.std(unbiased=False).item()),
    }


def train_step(
    model: STTModel,
    batch: dict[str, Any],
    criterion: torch.nn.CTCLoss,
    optimizer: torch.optim.Optimizer,
) -> tuple[float, float]:
    model.train()
    optimizer.zero_grad(set_to_none=True)

    log_probs, output_lengths = model(
        batch["features"],
        batch["feature_lengths"],
    )
    loss = criterion(
        log_probs,
        batch["targets"],
        output_lengths,
        batch["target_lengths"],
    )
    if not torch.isfinite(loss).item():
        raise RuntimeError("Non-finite CTC loss detected; training stopped.")

    loss.backward()
    gradients = [
        parameter.grad
        for parameter in model.parameters()
        if parameter.grad is not None
    ]
    if not gradients:
        raise RuntimeError("No model gradients were produced.")
    if any(not torch.isfinite(gradient).all().item() for gradient in gradients):
        raise RuntimeError("Non-finite model gradients detected; training stopped.")

    gradient_norm = torch.linalg.vector_norm(
        torch.stack([torch.linalg.vector_norm(gradient) for gradient in gradients])
    )
    if not torch.isfinite(gradient_norm).item() or gradient_norm.item() <= 0:
        raise RuntimeError("Model gradients have an invalid or zero norm.")

    torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
    optimizer.step()
    return float(loss.item()), float(gradient_norm.item())


def evaluate_batch(
    model: STTModel,
    batch: dict[str, Any],
    criterion: torch.nn.CTCLoss,
    tokenizer: STTTokenizer,
) -> tuple[float, list[str]]:
    model.eval()
    with torch.inference_mode():
        log_probs, output_lengths = model(
            batch["features"],
            batch["feature_lengths"],
        )
        loss = criterion(
            log_probs,
            batch["targets"],
            output_lengths,
            batch["target_lengths"],
        )
        predictions = log_probs.argmax(dim=-1).transpose(0, 1)

    if not torch.isfinite(loss).item():
        raise RuntimeError("Non-finite CTC loss detected during evaluation.")

    decoded = [
        decode_prediction(
            predictions[index, :int(output_lengths[index].item())].tolist(),
            tokenizer,
        )
        for index in range(predictions.shape[0])
    ]
    return float(loss.item()), decoded


def save_selection(
    path: Path,
    dataset: STTDataset,
    indices: list[int],
    seed: int,
) -> None:
    selections = []
    for order, index in enumerate(indices, start=1):
        record = dataset.records[index]
        selections.append({
            "order": order,
            "usable_record_index": index,
            "audio_path": str(record.audio_path),
            "transcript": record.transcript,
        })

    path.write_text(
        json.dumps(
            {
                "seed": seed,
                "selection_method": "random.Random(seed).sample",
                "manifest": str(dataset.manifest_path),
                "clips_directory": str(dataset.dataset_dir),
                "samples": selections,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def write_report(
    step: int,
    loss: float,
    gradient_norm: float | None,
    batch: dict[str, Any],
    predictions: list[str],
    metrics_writer: csv.DictWriter,
    metrics_file: Any,
    prediction_file: Any,
) -> None:
    print(f"\nStep {step}: CTC loss={loss:.4f}")
    if gradient_norm is not None:
        print(f"Gradient norm (before clipping): {gradient_norm:.6f}")

    metrics_writer.writerow({
        "step": step,
        "ctc_loss": f"{loss:.8f}",
        "gradient_norm": (
            "" if gradient_norm is None else f"{gradient_norm:.8f}"
        ),
    })
    metrics_file.flush()

    for index, (reference, prediction) in enumerate(
        zip(batch["transcripts"], predictions, strict=True),
        start=1,
    ):
        print(f"  [{index}] Reference : {reference}")
        print(f"      Prediction: {prediction}")
        prediction_file.write(json.dumps(
            {
                "step": step,
                "sample": index,
                "reference": reference,
                "prediction": prediction,
            },
            ensure_ascii=False,
        ) + "\n")
    prediction_file.flush()


def run_experiment(
    *,
    dataset_dir: Path = DEFAULT_DATASET_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    sample_count: int = 8,
    steps: int = 300,
    learning_rate: float = 1e-3,
    seed: int = 1337,
    report_every: int = 25,
) -> None:
    if not MIN_SAMPLES <= sample_count <= MAX_SAMPLES:
        raise ValueError(
            f"sample_count must be between {MIN_SAMPLES} and {MAX_SAMPLES}."
        )
    if steps < 1 or report_every < 1 or learning_rate <= 0:
        raise ValueError("steps, report_every, and learning_rate must be positive.")
    if output_dir.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output directory: {output_dir}"
        )
    output_root = DEFAULT_OUTPUT_DIR.resolve()
    resolved_output_dir = output_dir.resolve()
    if (
        resolved_output_dir != output_root
        and not resolved_output_dir.is_relative_to(output_root)
    ):
        raise ValueError(
            f"Output must be the configured directory or a child of it: "
            f"{output_root}"
        )

    dataset_dir = dataset_dir.resolve()
    train_manifest = dataset_dir / "train.tsv"
    clips_dir = dataset_dir / "clips"
    if not train_manifest.is_file():
        raise FileNotFoundError(train_manifest)
    if not clips_dir.is_dir():
        raise NotADirectoryError(clips_dir)

    set_seed(seed)
    tokenizer = build_tokenizer(train_manifest)
    dataset = STTDataset(clips_dir, train_manifest, tokenizer)
    indices = select_indices(len(dataset), sample_count, seed)
    samples = [dataset[index] for index in indices]
    batch = collate_ctc_batch(samples)
    stats = feature_statistics(batch)

    output_dir = create_fresh_output_directory(output_dir)
    save_selection(output_dir / "selection.json", dataset, indices, seed)
    tokenizer.save(output_dir / "tokenizer.json")
    (output_dir / "feature_statistics.json").write_text(
        json.dumps(stats, indent=2),
        encoding="utf-8",
    )

    config = STTConfig(vocab_size=tokenizer.vocab_size)
    model = STTModel(config)
    criterion = create_ctc_loss(blank_id=tokenizer.blank_id)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=learning_rate,
        weight_decay=1e-4,
    )

    print(f"Fixed samples: {sample_count}; seed: {seed}; steps: {steps}")
    print(f"Feature statistics: {json.dumps(stats)}")
    print(f"Model parameters: {model.count_parameters():,}; device: CPU")
    print(f"Artifacts: {output_dir}")

    metrics_path = output_dir / "metrics.csv"
    predictions_path = output_dir / "predictions.jsonl"
    with (
        metrics_path.open("w", encoding="utf-8", newline="") as metrics_file,
        predictions_path.open("w", encoding="utf-8") as prediction_file,
    ):
        metrics_writer = csv.DictWriter(
            metrics_file,
            fieldnames=["step", "ctc_loss", "gradient_norm"],
        )
        metrics_writer.writeheader()
        metrics_file.flush()

        initial_loss, initial_predictions = evaluate_batch(
            model,
            batch,
            criterion,
            tokenizer,
        )
        write_report(
            0,
            initial_loss,
            None,
            batch,
            initial_predictions,
            metrics_writer,
            metrics_file,
            prediction_file,
        )

        last_loss = initial_loss
        last_gradient_norm: float | None = None
        for step in range(1, steps + 1):
            last_loss, last_gradient_norm = train_step(
                model,
                batch,
                criterion,
                optimizer,
            )
            if step == 1 or step % report_every == 0 or step == steps:
                report_loss, predictions = evaluate_batch(
                    model,
                    batch,
                    criterion,
                    tokenizer,
                )
                write_report(
                    step,
                    report_loss,
                    last_gradient_norm if step == 1 else None,
                    batch,
                    predictions,
                    metrics_writer,
                    metrics_file,
                    prediction_file,
                )
                last_loss = report_loss

    torch.save(
        {
            "format_version": 1,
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
        output_dir / "checkpoint_final.pt",
    )
    print(f"\nInitial CTC loss: {initial_loss:.4f}")
    print(f"Final CTC loss: {last_loss:.4f}")
    print(f"Artifacts: {output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Overfit the from-scratch STT model on a fixed Common Voice subset."
        )
    )
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument("--report-every", type=int, default=25)
    args = parser.parse_args()

    if not MIN_SAMPLES <= args.samples <= MAX_SAMPLES:
        parser.error(f"samples must be between {MIN_SAMPLES} and {MAX_SAMPLES}.")
    if args.steps < 1 or args.report_every < 1 or args.learning_rate <= 0:
        parser.error("steps, report-every, and learning-rate must be positive.")

    run_experiment(
        dataset_dir=args.dataset_dir,
        output_dir=args.output_dir,
        sample_count=args.samples,
        steps=args.steps,
        learning_rate=args.learning_rate,
        seed=args.seed,
        report_every=args.report_every,
    )


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
