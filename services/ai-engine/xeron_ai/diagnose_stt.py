
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from xeron_ai.stt_data import STTDataset
from xeron_ai.stt_model import STTConfig, STTModel
from xeron_ai.stt_tokenizer import STTTokenizer
from xeron_ai.train_stt import SafeCTCCollator


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Diagnose CTC blank and token predictions."
    )
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--max-batches", type=int, default=20)
    parser.add_argument("--show-samples", type=int, default=5)
    args = parser.parse_args()

    if args.batch_size < 1 or args.max_batches < 1:
        parser.error("Batch size and max batches must be positive.")

    tokenizer = STTTokenizer.load(args.tokenizer)

    checkpoint = torch.load(
        args.checkpoint,
        map_location="cpu",
        weights_only=True,
    )

    if checkpoint.get("format_version") != 1:
        raise ValueError("Unsupported checkpoint format.")

    config = STTConfig(**checkpoint["model_config"])

    if config.vocab_size != tokenizer.vocab_size:
        raise ValueError("Checkpoint and tokenizer vocabulary mismatch.")

    model = STTModel(config)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    dataset_dir = args.dataset_dir.resolve()

    dataset = STTDataset(
        dataset_dir / "clips",
        dataset_dir / "dev.tsv",
        tokenizer,
    )

    collator = SafeCTCCollator()

    loader = DataLoader(
        dataset,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
        collate_fn=collator,
    )

    token_counts: Counter[int] = Counter()
    total_frames = 0
    blank_probability_sum = 0.0
    max_probability_sum = 0.0
    shown_samples = 0
    processed_batches = 0

    print("Running CTC prediction diagnostics...")
    print(f"Checkpoint epoch: {checkpoint['epoch']}")
    print(f"Checkpoint validation loss: {checkpoint['validation_loss']:.4f}")

    with torch.inference_mode():
        for batch in loader:
            if batch is None:
                continue

            if processed_batches >= args.max_batches:
                break

            log_probs, output_lengths = model(
                batch["features"],
                batch["feature_lengths"],
            )

            probabilities = log_probs.exp()
            predictions = log_probs.argmax(dim=-1)

            for index in range(predictions.shape[1]):
                valid_length = int(output_lengths[index].item())

                predicted_ids = predictions[
                    :valid_length, index
                ].tolist()

                token_counts.update(predicted_ids)
                total_frames += valid_length

                valid_probs = probabilities[:valid_length, index]

                blank_probability_sum += (
                    valid_probs[:, tokenizer.blank_id].sum().item()
                )
                max_probability_sum += (
                    valid_probs.max(dim=-1).values.sum().item()
                )

                if shown_samples < args.show_samples:
                    decoded = tokenizer.decode(
                        predicted_ids,
                        collapse_repeats=True,
                    )

                    print(f"\nSample {shown_samples + 1}")
                    print(f"Reference : {tokenizer.normalize(batch['transcripts'][index])}")
                    print(f"Prediction: {decoded}")
                    print(
                        f"Blank frames: "
                        f"{sum(token == tokenizer.blank_id for token in predicted_ids)}"
                        f"/{valid_length}"
                    )

                    shown_samples += 1

            processed_batches += 1

    if total_frames == 0:
        raise RuntimeError("No prediction frames were evaluated.")

    blank_frames = token_counts[tokenizer.blank_id]

    print("\n========== CTC DIAGNOSTIC ==========")
    print(f"Batches processed       : {processed_batches}")
    print(f"Total output frames     : {total_frames}")
    print(
        f"Blank-predicted frames  : {blank_frames} "
        f"({blank_frames / total_frames:.2%})"
    )
    print(
        f"Average blank probability: "
        f"{blank_probability_sum / total_frames:.4f}"
    )
    print(
        f"Average maximum probability: "
        f"{max_probability_sum / total_frames:.4f}"
    )

    print("\nTop predicted tokens:")

    for token_id, count in token_counts.most_common(12):
        if token_id == tokenizer.blank_id:
            token_text = "<blank>"
        else:
            token_text = tokenizer.decode(
                [token_id],
                collapse_repeats=False,
            )

        print(
            f"ID {token_id:3d} | "
            f"{token_text!r:12s} | "
            f"{count:6d} | "
            f"{count / total_frames:.2%}"
        )

    print("====================================")
    print(f"Skipped CTC samples: {collator.skipped}")


if __name__ == "__main__":
    main()
