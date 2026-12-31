import json
from pathlib import Path

from xeron_ai.dataset import INTENTS, load_jsonl

USER_PHRASES = Path(__file__).resolve().parent / "corpus" / "user_phrases.jsonl"
GOAL = 30


def main():
  phrases = load_jsonl(USER_PHRASES)
  seen = {item.text.strip().lower() for item in phrases}
  ends_with_newline = USER_PHRASES.read_bytes().endswith(b"\n")

  with USER_PHRASES.open("a", encoding="utf-8") as file:
    if not ends_with_newline:
      file.write("\n")

    for intent in INTENTS:
      count = sum(item.label == intent for item in phrases)
      if count >= GOAL:
        continue

      print(f"\n[{intent}] {count}/{GOAL}. Empty Enter = next, q = quit")
      while count < GOAL:
        text = input("> ").strip()
        if text == "q":
          return
        if not text:
          break
        if text.lower() in seen:
          print("Already added.")
          continue
        row = {"text": text, "label": intent}
        file.write(json.dumps(row, ensure_ascii=False) + "\n")
        file.flush()
        seen.add(text.lower())
        count += 1
if __name__ == "__main__":
  main()