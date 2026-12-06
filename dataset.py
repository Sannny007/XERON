"""Synthetic training data for the XERON intent model.

Why synthetic: no pretrained model and no private data may be used, so we write the
phrasing templates ourselves. The test set uses templates the model never saw in training,
so the test score measures generalization, not memorization.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

# Keep in sync with the Intent type in apps/api/src/modules/brain/interpret.ts
INTENTS = [
    "greet", "thanks", "who", "help", "time", "date", "system_status", "list_tasks",
    "add_task", "complete_task", "delete_task", "confirm_yes", "confirm_no", "unknown",
]

TEMPLATES: dict[str, list[str]] = {
    "greet": [
        "hello", "hi", "hey xeron", "namaste", "namaskar", "good morning", "good evening",
        "xeron", "hii xeron", "salaam", "suno xeron", "hello xeron kaise ho",
    ],
    "thanks": [
        "thanks", "thank you", "shukriya", "dhanyavad", "thanks xeron", "bahut shukriya",
        "thx", "thank you so much", "dhanyavaad xeron",
    ],
    "who": [
        "tum kaun ho", "aap kaun ho", "who are you", "apna naam batao", "tumhara naam kya hai",
        "tum kya ho", "what is your name", "apne baare mein batao",
    ],
    "help": [
        "help", "madad karo", "tum kya kya kar sakte ho", "commands batao", "what can you do",
        "kya kar sakte ho", "mujhe help chahiye", "help me xeron",
    ],
    "time": [
        "time kya hai", "kitne baje hain", "abhi kya samay hua hai", "what time is it",
        "time batao", "samay batao", "abhi kitne baj rahe hain", "kya waqt hua hai", "tell me the time",
    ],
    "date": [
        "aaj ki date kya hai", "aaj kaun sa din hai", "date batao", "what is the date today",
        "aaj ki tarikh batao", "kaun si tarikh hai aaj", "today's date", "aaj kya date hai",
    ],
    "system_status": [
        "system status", "ram kitni use ho rahi hai", "laptop ka status batao", "cpu kitna chal raha hai",
        "memory usage batao", "laptop ki ram dikhao", "system ka haal batao", "how much ram is used",
    ],
    "list_tasks": [
        "tasks dikhao", "mere tasks batao", "mere kaam batao", "kya kaam pending hain",
        "show my tasks", "task list dikhao", "aaj mere kya kaam hain", "list tasks", "pending kaam batao",
    ],
    "add_task": [
        "add task {title}", "task add karo {title}", "naya kaam {title}", "{title} task me add kar do",
        "mere tasks me {title} jodo", "new task {title}", "kaam jodo {title}",
        "{title} add karo task list me", "please add task {title}",
    ],
    "complete_task": [
        "task {n} ho gaya", "complete task {n}", "task {n} done", "{n} number ka task khatam",
        "mark task {n} as done", "kaam {n} complete ho gaya", "finish task {n}", "task number {n} done kar do",
    ],
    "delete_task": [
        "delete task {n}", "task {n} hatao", "remove task {n}", "task {n} mita do",
        "{n} number ka task delete karo", "task number {n} hata do", "kaam {n} delete kar do",
        "please delete task {n}",
    ],
    "confirm_yes": [
        "haan", "yes", "ha kar do", "ok", "okay", "confirm", "haan haan kar do",
        "yes please", "bilkul", "theek hai kar do",
    ],
    "confirm_no": [
        "nahi", "no", "cancel", "nahin mat karo", "rehne do", "ruko", "na",
        "no thanks", "mat karo", "cancel kar do",
    ],
    "unknown": [
        "aaj mausam kaisa hai", "france ki capital kya hai", "mujhe ek joke sunao", "kal cricket match hai kya",
        "tum kya khate ho", "bijli ka bill kitna aaya", "gaana chalao", "mera phone kahan hai",
        "python mein list kya hoti hai", "pizza order karo", "mera favourite color kya hai", "ghar kaise jaun",
    ],
}

TITLES = [
    "dudh lana", "gym jana", "bijli ka bill bharna", "README likhna", "packages install karna",
    "mummy ko call karna", "laptop charge karna", "report submit karna", "kapde dhona", "doctor ko dikhana",
    "XERON ka naam final karna", "project ki backup banana", "cricket dekhna", "pani peena", "chai banana",
    "email bhejna", "DSA practice karna", "OS ka lesson padhna", "train ticket book karna", "recharge karwana",
]

PREFIXES = ["", "", "", "xeron ", "xeron, ", "sir ", "suno "]
SUFFIXES = ["", "", "", "?", "!", ".", " please", " na", " jaldi"]


@dataclass(frozen=True)
class Example:
    text: str
    label: str


def split_templates(intent: str) -> tuple[list[str], list[str]]:
    """Every 4th template is held out for testing (never used in training)."""
    items = TEMPLATES[intent]
    train = [t for i, t in enumerate(items) if i % 4 != 3]
    test = [t for i, t in enumerate(items) if i % 4 == 3]
    return train, test


def _fill(template: str, rng: random.Random) -> str:
    return template.format(title=rng.choice(TITLES), n=rng.randint(1, 12))


def _augment(text: str, rng: random.Random) -> str:
    text = rng.choice(PREFIXES) + text + rng.choice(SUFFIXES)
    roll = rng.random()
    if roll < 0.15:
        text = text.upper()
    elif roll < 0.30:
        text = text.title()
    if rng.random() < 0.20 and len(text) > 4:  # typo: swap two neighbouring letters
        i = rng.randrange(len(text) - 1)
        text = text[:i] + text[i + 1] + text[i] + text[i + 2 :]
    return text


def generate(split: str, count: int, seed: int) -> list[Example]:
    if split not in ("train", "test"):
        raise ValueError("split must be 'train' or 'test'")
    rng = random.Random(seed)
    pools = {intent: split_templates(intent)[0 if split == "train" else 1] for intent in INTENTS}
    examples = []
    for i in range(count):
        intent = INTENTS[i % len(INTENTS)]  # balanced classes
        template = rng.choice(pools[intent])
        examples.append(Example(_augment(_fill(template, rng), rng), intent))
    rng.shuffle(examples)
    return examples


def load_jsonl(path: Path) -> list[Example]:
    """Your own real phrases: one JSON object per line, {"text": ..., "label": ...}."""
    examples = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        text, label = row.get("text"), row.get("label")
        if label not in INTENTS or not isinstance(text, str) or not text.strip():
            raise ValueError(f"{path.name} line {number}: needs a text and a known label")
        examples.append(Example(text.strip(), label))
    return examples