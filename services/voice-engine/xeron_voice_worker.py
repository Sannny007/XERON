import sys
import re
from xeron_voice import speak

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")

print("VOICE_READY", flush=True)

for line in sys.stdin:
    text = line.strip()

    if text == "EXIT":
        break

    if text:
        try:
            sentences = re.split(
                r'(?<=[.!?])\s+',
                text
            )

            for sentence in sentences:
                if sentence.strip():
                    speak(sentence.strip())

            print("VOICE_DONE", flush=True)

        except Exception as e:
            print(f"VOICE_ERROR: {e}", flush=True)