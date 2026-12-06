from __future__ import annotations

import argparse
import io
import json
import sys
import wave
from pathlib import Path

import numpy as np

from xeron_ai.voice_loop import load_recognizer, transcribe_audio


MAX_WAV_BYTES = 1024 * 1024
MIN_SIGNAL_PEAK = 0.001


def has_audio_signal(audio: np.ndarray) -> bool:
    return audio.size > 0 and float(np.max(np.abs(audio))) >= MIN_SIGNAL_PEAK


def decode_wav(payload: bytes) -> tuple[np.ndarray, int]:
    if not payload or len(payload) > MAX_WAV_BYTES:
        raise ValueError("WAV payload is empty or too large.")

    try:
        with wave.open(io.BytesIO(payload), "rb") as wav_file:
            if wav_file.getcomptype() != "NONE":
                raise ValueError("Only uncompressed PCM WAV is supported.")
            if wav_file.getnchannels() != 1 or wav_file.getsampwidth() != 2:
                raise ValueError("WAV must be mono, 16-bit PCM.")
            sample_rate = wav_file.getframerate()
            frames = wav_file.readframes(wav_file.getnframes())
    except (wave.Error, EOFError) as error:
        raise ValueError("Invalid PCM WAV payload.") from error

    if sample_rate <= 0 or not frames:
        raise ValueError("WAV has an invalid sample rate or no samples.")

    audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    return audio, sample_rate


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcribe one local PCM WAV from standard input."
    )
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    args = parser.parse_args()

    payload = sys.stdin.buffer.read(MAX_WAV_BYTES + 1)
    audio, sample_rate = decode_wav(payload)
    if has_audio_signal(audio):
        model, tokenizer = load_recognizer(args.checkpoint, args.tokenizer)
        transcript = transcribe_audio(audio, sample_rate, model, tokenizer)
    else:
        transcript = ""
    output = json.dumps(
        {"transcript": transcript},
        ensure_ascii=False,
    )
    sys.stdout.buffer.write(output.encode("utf-8") + b"\n")


if __name__ == "__main__":
    main()
