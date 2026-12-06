
from __future__ import annotations

import argparse
import csv
import math
import random
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import DataLoader

from xeron_ai.stt_data import STTDataset, collate_ctc_batch
from xeron_ai.stt_model import STTConfig, STTModel, create_ctc_loss
from xeron_ai.stt_tokenizer import STTTokenizer


class SafeCTCCollator:
    """Skip samples whose feature length cannot align with their CTC target."""

    def __init__(self) -> None:
        self.skipped = 0

    def __call__(
        self,
        samples: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        valid = []

        for sample in samples:
            features = sample["features"]
            targets = sample["targets"]

            output_length = (features.shape[0] + 3) // 4
            repeated = int(
                (targets[1:] == targets[:-1]).sum().item()
            )
            minimum_length = targets.numel() + repeated

            if output_length < minimum_length:
                self.skipped += 1
                continue

            valid.append(sample)

        if not valid:
            return None

        return collate_ctc_batch(valid)


def build_tokenizer(train_manifest: Path) -> STTTokenizer:
    with train_manifest.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.DictReader(file, delimiter="\t")

        if not reader.fieldnames or not {
            "path", "sentence"
        }.issubset(reader.fieldnames):
            raise ValueError("Invalid Common Voice training manifest.")

        return STTTokenizer.from_texts(
            row["sentence"] for row in reader
        )


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def run_epoch(
    model: STTModel,
    loader: DataLoader,
    criterion: torch.nn.CTCLoss,
    optimizer: torch.optim.Optimizer | None,
    *,
    max_batches: int | None = None,
) -> tuple[float, int, int]:
    training = optimizer is not None
    model.train(training)

    total_loss = 0.0
    total_samples = 0
    processed_batches = 0

    for batch in loader:
        if max_batches is not None and processed_batches >= max_batches:
            break

        if batch is None:
            continue

        features = batch["features"]
        feature_lengths = batch["feature_lengths"]
        targets = batch["targets"]
        target_lengths = batch["target_lengths"]

        if training:
            optimizer.zero_grad(set_to_none=True)

        with torch.set_grad_enabled(training):
            log_probs, output_lengths = model(
                features,
                feature_lengths,
            )

            loss = criterion(
                log_probs,
                targets,
                output_lengths,
                target_lengths,
            )

            if not torch.isfinite(loss).item():
                raise RuntimeError(
                    "Non-finite CTC loss detected. Training stopped."
                )

            if training:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(),
                    max_norm=5.0,
                )
                optimizer.step()

        batch_size = features.shape[0]
        total_loss += loss.item() * batch_size
        total_samples += batch_size
        processed_batches += 1

    if total_samples == 0:
        raise RuntimeError(
            "No valid samples were processed in this epoch."
        )

    return (
        total_loss / total_samples,
        processed_batches,
        total_samples,
    )


def save_checkpoint(
    path: Path,
    model: STTModel,
    optimizer: torch.optim.Optimizer,
    epoch: int,
    val_loss: float,
    config: STTConfig,
) -> None:
    temporary_path = path.with_suffix(".tmp")

    torch.save(
        {
            "format_version": 1,
            "epoch": epoch,
            "validation_loss": val_loss,
            "model_config": {
                "vocab_size": config.vocab_size,
                "input_features": config.input_features,
                "conv_channels": config.conv_channels,
                "rnn_hidden_size": config.rnn_hidden_size,
                "rnn_layers": config.rnn_layers,
                "dropout": config.dropout,
            },
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
        },
        temporary_path,
    )

    temporary_path.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train XERON Hindi STT from random initialization."
    )
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--patience", type=int, default=3)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument("--max-train-batches", type=int)
    parser.add_argument("--max-val-batches", type=int)
    parser.add_argument(
        "--cache-features",
        action="store_true",
        help="Keep decoded audio features in RAM to avoid repeated extraction.",
    )

    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1:
        parser.error("epochs and batch-size must be positive.")

    if args.learning_rate <= 0 or args.patience < 1:
        parser.error("learning-rate and patience must be positive.")

    dataset_dir = args.dataset_dir.resolve()
    clips_dir = dataset_dir / "clips"
    train_manifest = dataset_dir / "train.tsv"
    dev_manifest = dataset_dir / "dev.tsv"

    if not clips_dir.is_dir():
        raise NotADirectoryError(clips_dir)

    if not train_manifest.is_file() or not dev_manifest.is_file():
        raise FileNotFoundError(
            "Expected train.tsv and dev.tsv in dataset directory."
        )

    output_dir = args.output_dir.resolve()

    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. "
            "Choose a new directory to protect previous checkpoints."
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    set_seed(args.seed)

    print("Building tokenizer from training transcripts...")
    tokenizer = build_tokenizer(train_manifest)
    tokenizer.save(output_dir / "tokenizer.json")

    print(f"Vocabulary size: {tokenizer.vocab_size}")

    train_dataset = STTDataset(
        clips_dir,
        train_manifest,
        tokenizer,
        cache_features=args.cache_features,
    )
    dev_dataset = STTDataset(
        clips_dir,
        dev_manifest,
        tokenizer,
        cache_features=args.cache_features,
    )

    train_collator = SafeCTCCollator()
    dev_collator = SafeCTCCollator()

    train_loader = DataLoader(
        train_dataset,
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=0,
        collate_fn=train_collator,
    )
    dev_loader = DataLoader(
        dev_dataset,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
        collate_fn=dev_collator,
    )

    config = STTConfig(vocab_size=tokenizer.vocab_size)
    model = STTModel(config)

    criterion = create_ctc_loss(blank_id=tokenizer.blank_id)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=args.learning_rate,
        weight_decay=1e-4,
    )

    print(f"Model parameters: {model.count_parameters():,}")
    print("Device: CPU")
    print(f"Training samples: {len(train_dataset)}")
    print(f"Validation samples: {len(dev_dataset)}")
    print(f"Feature cache: {'enabled' if args.cache_features else 'disabled'}")

    metrics_path = output_dir / "metrics.csv"

    with metrics_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as metrics_file:
        writer = csv.DictWriter(
            metrics_file,
            fieldnames=[
                "epoch",
                "train_loss",
                "val_loss",
                "train_batches",
                "val_batches",
                "train_samples",
                "val_samples",
                "train_skipped_ctc",
                "val_skipped_ctc",
            ],
        )
        writer.writeheader()

        best_val_loss = math.inf
        epochs_without_improvement = 0

        for epoch in range(1, args.epochs + 1):
            print(f"\nEpoch {epoch}/{args.epochs}")

            train_loss, train_batches, train_samples = run_epoch(
                model,
                train_loader,
                criterion,
                optimizer,
                max_batches=args.max_train_batches,
            )

            val_loss, val_batches, val_samples = run_epoch(
                model,
                dev_loader,
                criterion,
                None,
                max_batches=args.max_val_batches,
            )

            print(f"Train loss: {train_loss:.4f}")
            print(f"Validation loss: {val_loss:.4f}")
            print(
                f"Processed samples: train={train_samples}, "
                f"validation={val_samples}"
            )
            print(
                f"Skipped CTC samples: train={train_collator.skipped}, "
                f"validation={dev_collator.skipped}"
            )

            writer.writerow({
                "epoch": epoch,
                "train_loss": train_loss,
                "val_loss": val_loss,
                "train_batches": train_batches,
                "val_batches": val_batches,
                "train_samples": train_samples,
                "val_samples": val_samples,
                "train_skipped_ctc": train_collator.skipped,
                "val_skipped_ctc": dev_collator.skipped,
            })
            metrics_file.flush()

            save_checkpoint(
                output_dir / "checkpoint_last.pt",
                model,
                optimizer,
                epoch,
                val_loss,
                config,
            )

            if val_loss < best_val_loss:
                best_val_loss = val_loss
                epochs_without_improvement = 0

                save_checkpoint(
                    output_dir / "checkpoint_best.pt",
                    model,
                    optimizer,
                    epoch,
                    val_loss,
                    config,
                )
                print("Best checkpoint updated.")
            else:
                epochs_without_improvement += 1

            if (
                args.max_train_batches is None
                and args.max_val_batches is None
                and epochs_without_improvement >= args.patience
            ):
                print("Early stopping: validation loss did not improve.")
                break

    print("\nTraining run completed.")
    print(f"Artifacts: {output_dir}")


if __name__ == "__main__":
    main()
