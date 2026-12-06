
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence, Any

import torch
from torch.utils.data import DataLoader

from xeron_ai.console import configure_utf8_console
from xeron_ai.stt_data import STTDataset
from xeron_ai.stt_model import STTConfig, STTModel
from xeron_ai.stt_tokenizer import STTTokenizer
from xeron_ai.train_stt import SafeCTCCollator


def edit_distance(
    reference: Sequence[Any],
    hypothesis: Sequence[Any],
) -> int:
    """Calculate Levenshtein distance using memory-efficient DP."""
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference

    previous = list(range(len(hypothesis) + 1))

    for i, ref_item in enumerate(reference, start=1):
        current = [i]

        for j, hyp_item in enumerate(hypothesis, start=1):
            substitution_cost = 0 if ref_item == hyp_item else 1

            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + substitution_cost,
                )
            )

        previous = current

    return previous[-1]


def calculate_error_rates(
    reference: str,
    hypothesis: str,
) -> dict[str, float]:
    """Return CER and WER for normalized reference and hypothesis."""
    reference_chars = list(reference)
    hypothesis_chars = list(hypothesis)

    reference_words = reference.split()
    hypothesis_words = hypothesis.split()

    char_errors = edit_distance(reference_chars, hypothesis_chars)
    word_errors = edit_distance(reference_words, hypothesis_words)

    cer = (
        char_errors / len(reference_chars)
        if reference_chars else 0.0
    )
    wer = (
        word_errors / len(reference_words)
        if reference_words else 0.0
    )

    return {
        "char_errors": char_errors,
        "char_count": len(reference_chars),
        "word_errors": word_errors,
        "word_count": len(reference_words),
        "cer": cer,
        "wer": wer,
    }


def decode_prediction(
    token_ids: Sequence[int],
    tokenizer: STTTokenizer,
) -> str:
    """Greedy CTC decoding; represent unknown predictions as one character."""
    decoded = tokenizer.decode(token_ids, collapse_repeats=True)
    return decoded.replace(STTTokenizer.UNK_TOKEN, "\uFFFD")


def main() -> None:
    configure_utf8_console()
    parser = argparse.ArgumentParser(
        description="Evaluate XERON STT using greedy CTC decoding."
    )
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--max-batches", type=int)
    parser.add_argument("--show-samples", type=int, default=5)

    args = parser.parse_args()

    if args.batch_size < 1:
        parser.error("batch-size must be positive.")

    if args.max_batches is not None and args.max_batches < 1:
        parser.error("max-batches must be positive.")

    if args.show_samples < 0:
        parser.error("show-samples cannot be negative.")

    dataset_dir = args.dataset_dir.resolve()
    checkpoint_path = args.checkpoint.resolve()
    tokenizer_path = args.tokenizer.resolve()

    split_manifest = dataset_dir / f"{args.split}.tsv"
    clips_dir = dataset_dir / "clips"

    for path in (split_manifest, clips_dir, checkpoint_path, tokenizer_path):
        if not path.exists():
            raise FileNotFoundError(path)

    print("Loading tokenizer...")
    tokenizer = STTTokenizer.load(tokenizer_path)

    print("Loading checkpoint...")
    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True,
    )

    if checkpoint.get("format_version") != 1:
        raise ValueError("Unsupported checkpoint format.")

    config_data = checkpoint.get("model_config")
    state_dict = checkpoint.get("model_state_dict")

    if not isinstance(config_data, dict) or not isinstance(state_dict, dict):
        raise ValueError("Checkpoint is missing model configuration or weights.")

    config = STTConfig(**config_data)

    if config.vocab_size != tokenizer.vocab_size:
        raise ValueError(
            "Checkpoint vocabulary size does not match tokenizer."
        )

    model = STTModel(config)
    model.load_state_dict(state_dict)
    model.eval()

    print("Loading evaluation dataset...")
    dataset = STTDataset(
        clips_dir,
        split_manifest,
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

    total_char_errors = 0
    total_chars = 0
    total_word_errors = 0
    total_words = 0
    total_samples = 0
    processed_batches = 0
    shown_samples = 0

    print(f"Evaluation samples available: {len(dataset)} ({args.split} split)")
    print("Device: CPU")
    print("\nStarting greedy decoding...\n")

    with torch.inference_mode():
        for batch in loader:
            if batch is None:
                continue

            if (
                args.max_batches is not None
                and processed_batches >= args.max_batches
            ):
                break

            log_probs, output_lengths = model(
                batch["features"],
                batch["feature_lengths"],
            )

            predictions = log_probs.argmax(dim=-1).transpose(0, 1)

            for index in range(predictions.shape[0]):
                valid_length = int(output_lengths[index].item())

                predicted_ids = predictions[index, :valid_length].tolist()
                hypothesis = decode_prediction(
                    predicted_ids,
                    tokenizer,
                )

                reference = tokenizer.normalize(
                    batch["transcripts"][index]
                )

                metrics = calculate_error_rates(reference, hypothesis)

                total_char_errors += int(metrics["char_errors"])
                total_chars += int(metrics["char_count"])
                total_word_errors += int(metrics["word_errors"])
                total_words += int(metrics["word_count"])
                total_samples += 1

                if shown_samples < args.show_samples:
                    print(f"Sample {shown_samples + 1}")
                    print(f"Reference : {reference}")
                    print(f"Prediction: {hypothesis}")
                    print(f"CER       : {metrics['cer']:.2%}")
                    print(f"WER       : {metrics['wer']:.2%}")
                    print()
                    shown_samples += 1

            processed_batches += 1

    if total_samples == 0:
        raise RuntimeError("No valid validation samples were evaluated.")

    cer = total_char_errors / total_chars if total_chars else 0.0
    wer = total_word_errors / total_words if total_words else 0.0

    print("========== EVALUATION SUMMARY ==========")
    print(f"Samples evaluated : {total_samples}")
    print(f"Batches evaluated : {processed_batches}")
    print(f"Skipped CTC samples: {collator.skipped}")
    print(f"Character errors  : {total_char_errors}/{total_chars}")
    print(f"Word errors       : {total_word_errors}/{total_words}")
    print(f"CER               : {cer:.2%}")
    print(f"WER               : {wer:.2%}")
    print("=========================================")


if __name__ == "__main__":
    main()
