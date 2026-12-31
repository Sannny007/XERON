import json
import shutil
from collections import Counter

from add_phrases import USER_PHRASES


def main():
    shutil.copy(USER_PHRASES, USER_PHRASES.with_suffix(".bak"))
    good, bad = [], 0
    for line in USER_PHRASES.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["text"].strip().startswith(("{", '"')):
            bad += 1
        else:
            good.append(row)

    with USER_PHRASES.open("w", encoding="utf-8") as file:
        for row in good:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")

    print("Removed:", bad)
    print("Kept:", len(good))
    for intent, count in Counter(row["label"] for row in good).items():
        print(intent, count)


if __name__ == "__main__":
    main()