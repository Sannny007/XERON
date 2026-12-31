import os
import json
import urllib.request
import urllib.error
from pathlib import Path

API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-20b"

MEMORY_FILE = Path(__file__).with_name("xeron_memory.json")

def load_memory():
    if MEMORY_FILE.exists():
        try:
            return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []

history = load_memory()

def ask_brain(prompt):
    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        return "Groq API key is missing."

    messages = [
        {
            "role": "system",
            "content": "You are XERON, a helpful personal AI assistant. Keep replies short."
        }
    ]

    messages.extend(history)
    messages.append({"role": "user", "content": prompt})

    data = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.6,
        "max_completion_tokens": 1024
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(data).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "XERON/1.0"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            reply = result["choices"][0]["message"]["content"]

        history.append({"role": "user", "content": prompt})
        history.append({"role": "assistant", "content": reply})

        del history[:-10]

        MEMORY_FILE.write_text(
            json.dumps(history, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        return reply

    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        return f"Groq API error: {e.code} - {detail}"

    except Exception as e:
        return f"Brain error: {e}"


if __name__ == "__main__":
    print("XERON Brain Ready")

    while True:
        prompt = input("You: ").strip()

        if prompt.lower() == "exit":
            break

        if prompt:
            print("XERON:", ask_brain(prompt))