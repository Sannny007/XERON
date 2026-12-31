"""Train the XERON intent model from random initialization.

Run from services/ai-engine:
    python -m xeron_ai.train
"""

from __future__ import annotations

import argparse
import json
import random
import time
from dataclasses import asdict
from pathlib import Path

import torch
from torch import nn

from .dataset import INTENTS, Example, generate, load_jsonl
from .model import IntentModel, ModelConfig, count_parameters
from .tokenizer import CharTokenizer

ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT_DIR = ROOT / "checkpoints" / "intent-v0"
USER_PHRASES = ROOT / "corpus" / "user_phrases.jsonl"
LABEL_TO_ID = {label: i for i, label in enumerate(INTENTS)}


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def split_user_phrases(
    phrases: list[Example],
) -> tuple[list[Example], list[Example]]:
    """Hold out every fourth phrase separately for each intent."""
    train: list[Example] = []
    test: list[Example] = []

    for label in INTENTS:
        group = [item for item in phrases if item.label == label]

        for index, example in enumerate(group):
            if index % 4 == 3:
                test.append(example)
            else:
                train.append(example)

    return train, test


def to_tensors(
    examples: list[Example],
    tokenizer: CharTokenizer,
) -> tuple[torch.Tensor, torch.Tensor]:
    if not examples:
        raise ValueError("Cannot create tensors from an empty dataset.")

    ids = torch.tensor(
        [tokenizer.encode(item.text) for item in examples],
        dtype=torch.long,
    )
    labels = torch.tensor(
        [LABEL_TO_ID[item.label] for item in examples],
        dtype=torch.long,
    )
    return ids, labels


@torch.no_grad()
def evaluate(
    model: nn.Module,
    ids: torch.Tensor,
    labels: torch.Tensor,
    batch_size: int = 256,
) -> tuple[float, torch.Tensor]:
    if ids.size(0) == 0:
        raise ValueError("Evaluation dataset is empty.")

    model.eval()
    predictions = []

    for start in range(0, ids.size(0), batch_size):
        batch = ids[start : start + batch_size]
        predictions.append(model(batch).argmax(dim=-1))

    predicted = torch.cat(predictions)
    accuracy = (predicted == labels).float().mean().item()

    return accuracy, predicted


def save_checkpoint(
    model: IntentModel,
    cfg: ModelConfig,
    tokenizer: CharTokenizer,
    epoch: int,
    val_acc: float,
) -> None:
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

    torch.save(
        {
            "state_dict": model.state_dict(),
            "config": asdict(cfg),
            "labels": INTENTS,
            "epoch": epoch,
            "val_acc": val_acc,
        },
        CHECKPOINT_DIR / "model.pt",
    )

    tokenizer.save(CHECKPOINT_DIR / "tokenizer.json")


def report(
    title: str,
    examples: list[Example],
    model: IntentModel,
    tokenizer: CharTokenizer,
) -> float:
    if not examples:
        print(f"\n{title}: skipped (no examples)")
        return 0.0

    ids, labels = to_tensors(examples, tokenizer)
    accuracy, predicted = evaluate(model, ids, labels)

    print(f"\n{title}: accuracy {accuracy:.3f} on {len(examples)} examples")

    per_class = {label: [0, 0] for label in INTENTS}
    mistakes = []

    for example, guess in zip(examples, predicted.tolist()):
        stats = per_class[example.label]
        stats[1] += 1

        if INTENTS[guess] == example.label:
            stats[0] += 1
        else:
            mistakes.append((example.text, example.label, INTENTS[guess]))

    for label, (correct, total) in per_class.items():
        if total:
            print(f"  {label:14s} {correct}/{total}")

    for text, expected, actual in mistakes[:10]:
        print(f"  wrong: {text!r} expected {expected}, got {actual}")

    return accuracy


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the XERON intent model")

    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=3e-3)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument("--user-weight", type=int, default=10)
    parser.add_argument("--train-size", type=int, default=5600)
    parser.add_argument("--epochs", type=int, default=12)

    args = parser.parse_args()

    if args.train_size < len(INTENTS):
        parser.error(f"--train-size must be at least {len(INTENTS)}")

    if args.train_size % len(INTENTS) != 0:
        parser.error(
            f"--train-size must be divisible by {len(INTENTS)} "
            "to keep classes balanced"
        )

    if args.epochs < 1:
        parser.error("--epochs must be at least 1")

    if args.batch_size < 1:
        parser.error("--batch-size must be at least 1")

    if args.user_weight < 0:
        parser.error("--user-weight cannot be negative")

    if args.lr <= 0:
        parser.error("--lr must be greater than zero")

    set_seed(args.seed)
    torch.set_num_threads(4)

    user_all = load_jsonl(USER_PHRASES) if USER_PHRASES.exists() else []

    user_train, user_test = split_user_phrases(user_all)

    train = generate("train", args.train_size, args.seed)
    train += user_train * args.user_weight
    extra = load_jsonl(USER_PHRASES.with_name("extra_phrases.jsonl"))
    held_out = {item.text.strip().lower() for item in user_test}
    train += [item for item in extra if item.text.strip().lower() not in held_out] * 5

    random.Random(args.seed).shuffle(train)

    val = generate("train", 1400, args.seed + 1)
    test = generate("test", 1400, args.seed + 2)

    print("XERON Intent Model Training")
    print(f"Intents: {len(INTENTS)}")
    print(f"Synthetic training examples: {args.train_size}")
    print(f"Real phrases used: {len(user_train)} x {args.user_weight}")
    print(f"Real phrases held out: {len(user_test)}")
    print(f"Total training examples: {len(train)}")

    tokenizer = CharTokenizer.train([example.text for example in train])

    train_ids, train_labels = to_tensors(train, tokenizer)
    val_ids, val_labels = to_tensors(val, tokenizer)

    cfg = ModelConfig(
        vocab_size=tokenizer.size,
        num_labels=len(INTENTS),
        max_len=tokenizer.max_len,
    )

    model = IntentModel(cfg)

    print(
        f"Vocabulary: {tokenizer.size} characters"
        f" | Parameters: {count_parameters(model):,}"
        f" | Seed: {args.seed}"
    )

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=args.lr,
        weight_decay=0.01,
    )

    loss_fn = nn.CrossEntropyLoss()
    best_val = -1.0
    best_epoch = 0
    started = time.time()

    for epoch in range(1, args.epochs + 1):
        model.train()

        order = torch.randperm(train_ids.size(0))
        total_loss = 0.0

        for start in range(0, order.numel(), args.batch_size):
            batch_indices = order[start : start + args.batch_size]

            optimizer.zero_grad()

            loss = loss_fn(
                model(train_ids[batch_indices]),
                train_labels[batch_indices],
            )

            loss.backward()

            torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                1.0,
            )

            optimizer.step()
            total_loss += loss.item() * batch_indices.numel()

        val_acc, _ = evaluate(model, val_ids, val_labels)

        average_loss = total_loss / order.numel()

        print(
            f"Epoch {epoch:02d}/{args.epochs}"
            f" | loss {average_loss:.4f}"
            f" | val_acc {val_acc:.3f}"
            f" | elapsed {time.time() - started:.0f}s"
        )

        if val_acc > best_val:
            best_val = val_acc
            best_epoch = epoch

            save_checkpoint(
                model,
                cfg,
                tokenizer,
                epoch,
                val_acc,
            )

    checkpoint = torch.load(
        CHECKPOINT_DIR / "model.pt",
        map_location="cpu",
        weights_only=True,
    )

    model.load_state_dict(checkpoint["state_dict"])

    test_acc = report(
        "UNSEEN TEMPLATE TEST",
        test,
        model,
        tokenizer,
    )

    user_acc = (
        report(
            "YOUR REAL PHRASES TEST",
            user_test,
            model,
            tokenizer,
        )
        if user_test
        else None
    )

    metrics = {
        "val_acc": best_val,
        "test_acc": test_acc,
        "user_acc": user_acc,
        "best_epoch": best_epoch,
        "parameters": count_parameters(model),
        "seed": args.seed,
        "epochs": args.epochs,
        "train_size": len(train),
    }

    (CHECKPOINT_DIR / "metrics.json").write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8",
    )

    print("\nTraining completed.")
    print(f"Best epoch: {best_epoch}")
    print(f"Best validation accuracy: {best_val:.3f}")
    print(f"Checkpoint: {CHECKPOINT_DIR}")


if __name__ == "__main__":
    main()
