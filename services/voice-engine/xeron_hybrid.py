
import json
import subprocess
import time
import wave
import numpy as np
import sounddevice as sd
from pathlib import Path
from vosk import Model, KaldiRecognizer
from xeron_brain import ask_brain

BASE_DIR = Path(__file__).resolve().parent

MODEL_PATH = BASE_DIR / (
    "models/vosk-model-small-en-us-0.15/"
    "vosk-model-small-en-us-0.15"
)

KOKORO_PYTHON = BASE_DIR / ".venv-kokoro/Scripts/python.exe"
WHISPER_PYTHON = BASE_DIR / ".venv-whisper/Scripts/python.exe"
AUDIO_PATH = BASE_DIR / "hybrid_command.wav"

MIC_DEVICE = 1
SAMPLE_RATE = 16000
BLOCK_SIZE = 2000
SILENCE_TIMEOUT = 1.0
SILENCE_THRESHOLD = 350

print("Loading XERON speech model...")
model = Model(str(MODEL_PATH))

wake_recognizer = KaldiRecognizer(
    model, SAMPLE_RATE,
    '["hello ron", "ron", "[unk]"]'
)

def start_worker(python, script):
    return subprocess.Popen(
        [str(python), "-u", script],
        cwd=BASE_DIR,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1
    )

def wait_for(worker, marker):
    for line in worker.stdout:
        line = line.strip()
        if line.startswith("ERROR:"):
            raise RuntimeError(line)
        if line.startswith(marker):
            return line[len(marker):]
        print(line, flush=True)
    raise RuntimeError("Worker stopped unexpectedly.")

voice = start_worker(KOKORO_PYTHON, "xeron_voice_worker.py")
whisper = start_worker(WHISPER_PYTHON, "xeron_whisper_worker.py")

def speak(text):
    print("XERON:", text)
    voice.stdin.write(text + "\n")
    voice.stdin.flush()
    wait_for(voice, "VOICE_DONE")

def transcribe(chunks):
    with wave.open(str(AUDIO_PATH), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(b"".join(chunks))

    whisper.stdin.write(str(AUDIO_PATH) + "\n")
    whisper.stdin.flush()
    return wait_for(whisper, "TRANSCRIPT:").strip()

active = False
chunks = []
last_speech = None

try:
    wait_for(voice, "VOICE_READY")
    wait_for(whisper, "WHISPER_READY")

    print("XERON is listening...")
    print("Say 'Hello Ron' to activate.")

    with sd.RawInputStream(
        device=MIC_DEVICE,
        samplerate=SAMPLE_RATE,
        blocksize=BLOCK_SIZE,
        dtype="int16",
        channels=1
    ) as stream:

        while True:
            data, overflow = stream.read(BLOCK_SIZE)
            audio = bytes(data)

            if not active:
                if wake_recognizer.AcceptWaveform(audio):
                    result = json.loads(wake_recognizer.Result())
                    text = result.get("text", "")
                else:
                    result = json.loads(
                        wake_recognizer.PartialResult()
                    )
                    text = result.get("partial", "")

                if text in ["hello ron", "ron"]:
                    stream.stop()
                    speak("Yes, I am listening.")
                    wake_recognizer.Reset()
                    chunks = []
                    last_speech = None
                    active = True
                    stream.start()

            else:
                samples = np.frombuffer(audio, dtype=np.int16)
                volume = np.sqrt(
                    np.mean(samples.astype(np.float32) ** 2)
                )

                if volume > SILENCE_THRESHOLD:
                    last_speech = time.monotonic()

                if last_speech is not None:
                    chunks.append(audio)

                    if time.monotonic() - last_speech >= SILENCE_TIMEOUT:
                        stream.stop()

                        print("Transcribing...")
                        start = time.perf_counter()
                        command = transcribe(chunks)
                        print(f"Whisper time: {time.perf_counter() - start:.2f}s")

                        chunks = []
                        last_speech = None
                        wake_recognizer.Reset()

                        if command:
                            print("You:", command)
                            command = command.lower()

                            if (
                                "stop listening" in command
                                or "go to sleep" in command
                            ):
                                speak("Going into standby mode.")
                                active = False

                            elif "your name" in command:
                                speak("My name is Xeron.")

                            else:
                                start = time.perf_counter()

                                reply = ask_brain(command)

                                print(f"Brain time: {time.perf_counter() - start:.2f}s")

                                start = time.perf_counter()

                                speak(reply)

                                print(f"Voice total time: {time.perf_counter() - start:.2f}s")

                                stream.start()

                        if not active:
                            print("Waiting for wake word...")

except KeyboardInterrupt:
    print("\nXERON stopped.")

finally:
    for worker in [voice, whisper]:
        if worker.poll() is None:
            worker.terminate()

