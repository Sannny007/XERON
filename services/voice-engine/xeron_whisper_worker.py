
import sys
from faster_whisper import WhisperModel

print("Loading Whisper Base...", flush=True)

model = WhisperModel(
    "base",
    device="cpu",
    compute_type="int8",
    cpu_threads=4
)

print("WHISPER_READY", flush=True)

for line in sys.stdin:
    audio_path = line.strip()

    if audio_path == "EXIT":
        break

    if not audio_path:
        continue

    try:
        segments, info = model.transcribe(
            audio_path,
            language="en",
            beam_size=1,
            vad_filter=True
        )

        text = " ".join(
            segment.text.strip() for segment in segments
        ).strip()

        print(f"TRANSCRIPT:{text}", flush=True)

    except Exception as e:
        print(f"ERROR:{e}", flush=True)
