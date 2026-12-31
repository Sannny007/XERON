from kokoro import KPipeline
import soundfile as sf
import subprocess
import numpy as np
import time
import torch
import hashlib
from pathlib import Path

torch.set_num_threads(6)

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "voice_cache"
CACHE_DIR.mkdir(exist_ok=True)

pipeline = KPipeline(
    lang_code="a",
    repo_id="hexgrad/Kokoro-82M"
)

def speak(text):
    cache_key = hashlib.sha256(
        ("v1_am_michael_085_" + text).encode()
    ).hexdigest()

    final_path = CACHE_DIR / f"{cache_key}.wav"

    if final_path.exists():
        print("XERON: Playing cached voice", flush=True)

    else:
        start = time.perf_counter()
        chunks = []

        for _, _, audio in pipeline(
            text,
            voice="am_michael",
            speed=0.85
        ):
            chunks.append(audio)

        if not chunks:
            return

        combined = np.concatenate(chunks)
        raw_path = CACHE_DIR / "raw.wav"

        sf.write(raw_path, combined, 24000)

        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(raw_path),
            "-af",
            "asetrate=21000,aresample=24000,"
            "atempo=1.08,bass=g=9:f=110,"
            "treble=g=2,aecho=0.8:0.85:35:0.12,"
            "alimiter=limit=0.95:level=0",
            str(final_path)
        ], check=True)

        raw_path.unlink(missing_ok=True)

        print(
            f"Voice generated in {time.perf_counter() - start:.2f}s",
            flush=True
        )

    subprocess.run([
        "ffplay", "-nodisp", "-autoexit",
        "-loglevel", "error", "-nostats",
        str(final_path)
    ], check=True)

if __name__ == "__main__":
    speak("I am Xeron. All systems are now online.")