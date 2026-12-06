"""Add your own real phrases to corpus/user_phrases.jsonl, one intent at a time.

Run from services/ai-engine with the project's Python:
    python -m xeron_ai.collect

Type a phrase (Roman Hinglish, like you chat) and press Enter. An empty line moves to the
next intent. Type /quit to stop. Do not type private information.
"""

from __future__ import annotations

import json
from pathlib import Path

from .dataset import INTENTS

CORPUS = Path(__file__).resolve().parent.parent / "corpus" / "user_phrases.jsonl"

EXPLAIN = {
    "greet": "XERON ko hello bolna (hello, namaste, ...)",
    "thanks": "shukriya kehna",
    "who": "poochna ki XERON kaun hai",
    "help": "poochna ki XERON kya kar sakta hai",
    "time": "abhi ka samay poochna",
    "date": "aaj ki date ya din poochna",
    "system_status": "laptop ki RAM ya CPU ka haal poochna",
    "list_tasks": "apne tasks dekhna",
    "add_task": "naya task jodna (task ka naam bhi likho, jaise: kal dudh lana yaad dilao)",
    "complete_task": "task ko done karna (number likho, jaise: pehla kaam ho gaya, task 3 khatam)",
    "delete_task": "task hatana (number likho)",
    "confirm_yes": "haan bolna, jab XERON poochhe",
    "confirm_no": "nahi bolna, jab XERON poochhe",
    "unknown": "aisi baatein jo XERON abhi nahi jaanta (mausam, joke, gaana, cricket...)",
}


def existing_texts() -> set[str]:
    texts: set[str] = set()
    if CORPUS.exists():
        for line in CORPUS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                texts.add(str(json.loads(line)["text"]).lower())
    return texts


def main() -> None:
    CORPUS.parent.mkdir(parents=True, exist_ok=True)
    seen = existing_texts()
    needs_newline = (
        CORPUS.exists() and CORPUS.stat().st_size > 0 and not CORPUS.read_text(encoding="utf-8").endswith("\n")
    )
    added = 0
    with CORPUS.open("a", encoding="utf-8") as handle:
        if needs_newline:
            handle.write("\n")
        for intent in INTENTS:
            print(f"\n=== {intent}: {EXPLAIN[intent]} ===")
            print("   (is intent ko aap kitne alag tareeke se bologe? 5 se 10 likho, khali line = agla)")
            while True:
                text = input(f"[{intent}] > ").strip()
                if text == "/quit":
                    print(f"\nadded {added} phrases")
                    return
                if not text:
                    break
                if text.lower() in seen:
                    print("   (ye pehle se hai)")
                    continue
                handle.write(json.dumps({"text": text, "label": intent}, ensure_ascii=False) + "\n")
                handle.flush()
                seen.add(text.lower())
                added += 1
    print(f"\nadded {added} phrases")


if __name__ == "__main__":
    main()
    