import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
KOKORO_PYTHON = BASE_DIR / ".venv-kokoro/Scripts/python.exe"
API_URL = "http://127.0.0.1:4800/api/v1/chat"


def start_voice():
    worker = subprocess.Popen(
        [str(KOKORO_PYTHON), "-u", "xeron_voice_worker.py"],
        cwd=BASE_DIR,
        env={**os.environ, "HF_HUB_OFFLINE": "1"},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    wait_for(worker, "VOICE_READY")
    return worker


def wait_for(worker, marker):
    for line in worker.stdout:
        line = line.strip()
        if line.startswith(marker):
            return
        if line.startswith("VOICE_ERROR"):
            print(line)
            return
        print(line)
    raise RuntimeError("Voice worker stopped.")


def ask_api(message):
    body = json.dumps({"message": message, "channel": "text"}).encode("utf-8")
    request = urllib.request.Request(
        API_URL, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)["reply"]
    except urllib.error.HTTPError as error:
        return f"API error {error.code}."
    except urllib.error.URLError:
        return "API is not running."


def clean_for_speech(text):
    if text.count("\n") >= 3:
        return "Sir, I have put the details on your screen."
    text = re.sub(r"\b0?(\d{1,2}):00\b", r"\1", text)
    text = re.sub(r"\b0?(\d{1,2}):0(\d)\b", r"\1 oh \2", text)
    text = re.sub(r"\b0?(\d{1,2}):(\d\d)\b", r"\1 \2", text)
    text = re.sub(r"\bam\b", "A M", text)
    text = re.sub(r"\bpm\b", "P M", text, flags=re.IGNORECASE)
    text = text.replace("/", " or ")
    text = re.sub(r"[,;:<>()\[\]{}_*#|\"'`\\-]", " ", text)
    return " ".join(text.split())


SAY = {
    "xeron": "[Xeron](/zˈiɹɑn/)",
    "main": "[main](/mˈɛn/)",
    "mai": "[mai](/mˈɛ/)",
    "abhi": "[abhi](/əbhˈi/)",
    "nahi": "[nahi](/nəhˈi/)",
    "hai": "[hai](/hˈɛ/)",
    "kya": "[kya](/kjˈɑ/)",
}


def speak(worker, text):
    speech = clean_for_speech(text)
    for word, sound in SAY.items():
        speech = re.sub(rf"\b{word}\b", sound, speech, flags=re.IGNORECASE)
    speech = re.sub(r"[.!?]+\s+", ", ", speech)
    worker.stdin.write(speech + "\n")
    worker.stdin.flush()
    wait_for(worker, "VOICE_DONE")


def main():
    print("Loading XERON voice...")
    worker = start_voice()
    print("Type a message. Type 'exit' to quit.")
    try:
        while True:
            message = input("You: ").strip()
            if message.lower() == "exit":
                break
            if message:
                reply = ask_api(message)
                print("XERON:", reply)
                speak(worker, reply)
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        worker.terminate()


if __name__ == "__main__":
    main()
