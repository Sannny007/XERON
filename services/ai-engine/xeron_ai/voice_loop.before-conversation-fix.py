
from __future__ import annotations

import argparse
import http.client
import json
import re
import subprocess
import time
import unicodedata
import wave
from collections import deque
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

import numpy as np
import torch

from xeron_ai.evaluate_stt import decode_prediction
from xeron_ai.console import configure_utf8_console
from xeron_ai.stt_audio import extract_features, resample_audio
from xeron_ai.stt_model import STTConfig, STTModel
from xeron_ai.stt_tokenizer import STTTokenizer


DEFAULT_CHECKPOINT = Path(
    r"D:\XERON-DATA\stt-hi-overfit-test\run-001\checkpoint_final.pt"
)
DEFAULT_TOKENIZER = Path(
    r"D:\XERON-DATA\stt-hi-overfit-test\run-001\tokenizer.json"
)
DEFAULT_EXAMPLES_DIR = Path(r"D:\XERON-DATA\stt-approved-corrections")

SPEAK_SCRIPT = (
    Path(__file__).resolve().parents[2] / "voice-engine" / "speak.ps1"
)

API_HOST = "127.0.0.1"
API_PORT = 4800
API_CHAT_PATH = "/api/v1/chat"

MAX_SPEECH_TEXT = 500

# Local conversational memory, process ke dauraan.
_LOCAL_HISTORY: deque[tuple[str, str]] = deque(maxlen=12)
_LOCAL_USER_NAME: str | None = None


def load_recognizer(
    checkpoint_path: Path,
    tokenizer_path: Path,
) -> tuple[STTModel, STTTokenizer]:
    tokenizer = STTTokenizer.load(tokenizer_path)

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True,
    )

    if (
        not isinstance(checkpoint, dict)
        or checkpoint.get("format_version") != 1
    ):
        raise ValueError("Unsupported STT checkpoint format.")

    config_data = checkpoint.get("model_config")
    state_dict = checkpoint.get("model_state_dict")

    if not isinstance(config_data, dict) or not isinstance(state_dict, dict):
        raise ValueError("Checkpoint is missing model configuration or weights.")

    config = STTConfig(**config_data)

    if config.vocab_size != tokenizer.vocab_size:
        raise ValueError("Checkpoint vocabulary does not match tokenizer.")

    model = STTModel(config)
    model.load_state_dict(state_dict)
    model.eval()

    return model, tokenizer


def capture_audio(seconds: float) -> tuple[np.ndarray, int]:
    import sounddevice as sd

    device_id = sd.default.device[0]

    if device_id is None or int(device_id) < 0:
        raise RuntimeError("No default microphone is available.")

    device = sd.query_devices(int(device_id), "input")

    if int(device["max_input_channels"]) < 1:
        raise RuntimeError("The default audio device has no microphone input.")

    sample_rate = int(device["default_samplerate"])

    if sample_rate <= 0:
        raise RuntimeError("The microphone reported an invalid sample rate.")

    print(f"Microphone: {device['name']} ({sample_rate} Hz)")
    print(f"Listening for {seconds:g} seconds...")

    recording = sd.rec(
        int(seconds * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype="float32",
        device=int(device_id),
    )

    sd.wait()

    audio = np.asarray(recording[:, 0], dtype=np.float32).copy()

    if audio.size == 0 or not np.isfinite(audio).all():
        raise RuntimeError("Microphone returned empty or invalid audio.")

    return audio, sample_rate


def stream_audio_windows(
    *,
    window_seconds: float = 3.0,
    hop_seconds: float = 0.75,
) -> Generator[tuple[np.ndarray, int], None, None]:
    import sounddevice as sd

    if (
        window_seconds <= 0
        or hop_seconds <= 0
        or hop_seconds > window_seconds
    ):
        raise ValueError("Audio window and hop sizes are invalid.")

    device_id = sd.default.device[0]

    if device_id is None or int(device_id) < 0:
        raise RuntimeError("No default microphone is available.")

    device = sd.query_devices(int(device_id), "input")

    if int(device["max_input_channels"]) < 1:
        raise RuntimeError("The default audio device has no microphone input.")

    sample_rate = int(device["default_samplerate"])

    if sample_rate <= 0:
        raise RuntimeError("The microphone reported an invalid sample rate.")

    window_frames = int(window_seconds * sample_rate)

    chunks: deque[np.ndarray] = deque()
    frame_count = 0
    lock = Lock()
    warning: list[str] = []

    def callback(
        indata: np.ndarray,
        frames: int,
        *callback_args: Any,
    ) -> None:
        nonlocal frame_count

        status = callback_args[-1] if callback_args else None

        if status:
            with lock:
                warning.append(str(status))
                chunks.clear()
                frame_count = 0
            return

        audio_chunk = np.asarray(
            indata[:, 0],
            dtype=np.float32,
        ).copy()

        with lock:
            chunks.append(audio_chunk)
            frame_count += frames

            excess = frame_count - window_frames

            while excess > 0 and chunks:
                first = chunks[0]

                if len(first) <= excess:
                    chunks.popleft()
                    frame_count -= len(first)
                    excess -= len(first)
                else:
                    chunks[0] = first[excess:]
                    frame_count -= excess
                    excess = 0

    print(f"Microphone: {device['name']} ({sample_rate} Hz)")
    print("Listening locally. Audio is held in a short memory buffer.")

    with sd.InputStream(
        samplerate=sample_rate,
        channels=1,
        dtype="float32",
        device=int(device_id),
        callback=callback,
    ):
        while True:
            time.sleep(hop_seconds)

            audio_window: np.ndarray | None = None
            stream_warning: str | None = None

            with lock:
                if warning:
                    stream_warning = warning.pop(0)
                elif frame_count >= window_frames:
                    audio_window = np.concatenate(
                        tuple(chunks)
                    )[-window_frames:].copy()

            if stream_warning:
                print(f"Microphone warning; rebuffering: {stream_warning}")

            if audio_window is not None:
                yield audio_window, sample_rate


def transcribe_audio(
    audio: np.ndarray,
    sample_rate: int,
    model: STTModel,
    tokenizer: STTTokenizer,
) -> str:
    resampled = resample_audio(audio, sample_rate)
    features = extract_features(resampled)

    feature_tensor = (
        torch.from_numpy(features)
        .to(torch.float32)
        .unsqueeze(0)
    )

    feature_lengths = torch.tensor(
        [features.shape[0]],
        dtype=torch.long,
    )

    model.eval()

    with torch.inference_mode():
        log_probs, output_lengths = model(
            feature_tensor,
            feature_lengths,
        )

    predicted_ids = log_probs[
        :int(output_lengths[0].item()), 0
    ].argmax(dim=-1).tolist()

    return decode_prediction(predicted_ids, tokenizer)


def check_api() -> None:
    connection = http.client.HTTPConnection(
        API_HOST,
        API_PORT,
        timeout=3,
    )

    try:
        connection.request("GET", "/api/v1/health")
        response = connection.getresponse()
        body = json.loads(response.read().decode("utf-8"))
    finally:
        connection.close()

    if (
        response.status != 200
        or not isinstance(body, dict)
        or body.get("status") != "ok"
    ):
        raise RuntimeError("XERON API health check failed.")


def create_chat_session() -> str | None:
    connection = http.client.HTTPConnection(
        API_HOST,
        API_PORT,
        timeout=10,
    )

    try:
        connection.request(
            "POST",
            f"{API_CHAT_PATH}/sessions",
            body=b"{}",
            headers={"Content-Type": "application/json"},
        )

        response = connection.getresponse()
        response_body = response.read().decode("utf-8")
    finally:
        connection.close()

    if response.status == 404:
        return None

    if response.status != 201:
        raise RuntimeError(
            f"Session API returned HTTP {response.status}: {response_body}"
        )

    result: Any = json.loads(response_body)

    if not isinstance(result, dict) or not isinstance(result.get("id"), str):
        raise ValueError("Invalid XERON chat session response.")

    return result["id"]


def send_to_brain(
    message: str,
    session_id: str | None = None,
) -> str:
    request: dict[str, str] = {"message": message}

    if session_id is not None:
        request["sessionId"] = session_id

    payload = json.dumps(
        request,
        ensure_ascii=False,
    ).encode("utf-8")

    connection = http.client.HTTPConnection(
        API_HOST,
        API_PORT,
        timeout=10,
    )

    try:
        connection.request(
            "POST",
            API_CHAT_PATH,
            body=payload,
            headers={"Content-Type": "application/json"},
        )

        response = connection.getresponse()
        response_body = response.read().decode("utf-8")
    finally:
        connection.close()

    if response.status < 200 or response.status >= 300:
        raise RuntimeError(
            f"XERON API returned HTTP {response.status}: {response_body}"
        )

    result: Any = json.loads(response_body)

    if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
        raise ValueError("XERON API returned an invalid chat response.")

    reply = result["reply"].strip()

    if not reply:
        raise ValueError("XERON API returned an empty reply.")

    return reply


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def local_conversation(message: str) -> str:
    """
    Basic offline conversational fallback.
    This is not the trained neural conversation model.
    """

    global _LOCAL_USER_NAME

    text = normalize_text(message)

    if not text:
        return "Sir, aapki awaaz clear nahi aayi. Ek baar phir boliye."

    previous_user_messages = [
        content
        for role, content in _LOCAL_HISTORY
        if role == "user"
    ]

    _LOCAL_HISTORY.append(("user", message))

    if re.search(r"\b(hello|hi|hey|namaste|namaskar)\b|नमस्ते", text):
        reply = "Namaste Sir. Main sun raha hoon. Bataiye, kya chal raha hai?"

    elif re.search(
        r"\b(who are you|tum kaun ho|kaun ho tum|your name)\b",
        text,
    ):
        reply = "Sir, main XERON hoon. Aapka personal assistant."

    elif re.search(r"\b(how are you|kaise ho|kaisa hai)\b", text):
        reply = "Main ready hoon Sir. Aap bataiye, aap kaise hain?"

    elif re.search(r"\b(thank you|thanks|shukriya|dhanyawad)\b", text):
        reply = "You're welcome Sir. Main yahin hoon."

    elif re.search(r"\b(bye|goodbye|see you)\b", text):
        reply = "Theek hai Sir. Jab zaroorat ho, mujhe bula lijiye."

    elif re.search(r"\b(what did i say|maine kya kaha|pichhli baat)\b", text):
        if previous_user_messages:
            reply = f"Sir, aapne pehle kaha tha: {previous_user_messages[-1]}"
        else:
            reply = "Sir, abhi hamari koi previous conversation nahi hai."

    elif re.search(r"\b(continue|aage bolo|aur batao|phir batao)\b", text):
        if previous_user_messages:
            reply = (
                "Ji Sir, main conversation continue kar raha hoon. "
                f"Aapki pichhli baat thi: {previous_user_messages[-1]}"
            )
        else:
            reply = "Bilkul Sir. Bataiye kis topic par continue karein?"

    elif re.search(r"\b(tired|thak gaya|thak gaye|bored|pareshan)\b", text):
        reply = (
            "Samajh raha hoon Sir. "
            "Aap chahein toh mujhse baat kar sakte hain."
        )

    elif re.search(r"\b(xeron|project|coding|code|error|bug)\b", text):
        reply = (
            "Samajh gaya Sir. XERON development par baat karte hain. "
            "Aap mujhe problem ke baare mein batayein."
        )

    elif re.search(r"\b(my name is|mera naam)\s+(.+)", text):
        match = re.search(r"\b(?:my name is|mera naam)\s+(.+)", text)

        if match:
            _LOCAL_USER_NAME = match.group(1).strip().title()
            reply = f"Milkar achha laga, {_LOCAL_USER_NAME} Sir."
        else:
            reply = "Ji Sir, bataiye."

    elif text.endswith("?") or re.search(
        r"\b(why|how|what|when|where|kaise|kyun|kya|kab|kahan)\b",
        text,
    ):
        reply = (
            "Sir, main aapka sawaal samajh raha hoon. "
            "Thoda aur context dijiye, taaki main sahi jawab de sakoon."
        )

    elif len(text.split()) <= 3:
        reply = "Ji Sir, main sun raha hoon. Thoda aur bataiye."

    else:
        reply = (
            "Samajh gaya Sir. Main aapki baat follow kar raha hoon. "
            "Aage bataiye."
        )

    _LOCAL_HISTORY.append(("assistant", reply))
    return reply


def get_brain_reply(
    message: str,
    session_id: str | None,
) -> str:
    """
    API first. Local fallback if API is unavailable.
    """

    try:
        return send_to_brain(message, session_id)

    except (
        OSError,
        TimeoutError,
        http.client.HTTPException,
        RuntimeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"[XERON] API unavailable: {exc}")
        print("[XERON] Switching to local conversation.")

        return local_conversation(message)


def speech_chunks(
    text: str,
    maximum_chars: int = MAX_SPEECH_TEXT,
) -> list[str]:
    if maximum_chars < 1:
        raise ValueError("maximum_chars must be positive.")

    remaining = text.strip()
    chunks: list[str] = []

    while remaining:
        if len(remaining) <= maximum_chars:
            chunks.append(remaining)
            break

        split_at = remaining.rfind(" ", 0, maximum_chars + 1)

        if split_at <= 0:
            split_at = maximum_chars

        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()

    return chunks


def speak_response(
    text: str,
    script_path: Path = SPEAK_SCRIPT,
) -> None:
    if not text.strip():
        return

    if not script_path.is_file():
        raise FileNotFoundError(
            f"Local speech script not found: {script_path}"
        )

    for chunk in speech_chunks(text):
        process = subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-File",
                str(script_path),
                "-Text",
                chunk,
            ],
            shell=False,
        )

        try:
            return_code = process.wait()
        except KeyboardInterrupt:
            process.kill()
            process.wait()
            raise

        if return_code != 0:
            raise RuntimeError(
                f"Speech process exited with code {return_code}."
            )


def save_approved_example(
    audio: np.ndarray,
    sample_rate: int,
    transcript: str,
    examples_dir: Path = DEFAULT_EXAMPLES_DIR,
    *,
    data_root: Path = Path(r"D:\XERON-DATA"),
) -> Path:
    normalized_transcript = STTTokenizer.normalize(transcript)

    samples = np.asarray(
        audio,
        dtype=np.float32,
    ).reshape(-1)

    if not normalized_transcript:
        raise ValueError("Cannot save an empty approved transcript.")

    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive.")

    if samples.size == 0 or not np.isfinite(samples).all():
        raise ValueError("Cannot save empty or invalid audio.")

    data_root = data_root.resolve()
    destination_root = examples_dir.resolve()

    if not destination_root.is_relative_to(data_root):
        raise ValueError(
            f"Approved examples must remain under {data_root}."
        )

    destination_root.mkdir(parents=True, exist_ok=True)

    sample_dir = destination_root / str(uuid4())
    sample_dir.mkdir(exist_ok=False)

    wav_path = sample_dir / "audio.wav"

    pcm = (
        np.clip(samples, -1.0, 1.0) * 32767
    ).astype("<i2")

    with wave.open(str(wav_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())

    (sample_dir / "transcript.txt").write_text(
        normalized_transcript,
        encoding="utf-8",
    )

    (sample_dir / "metadata.json").write_text(
        json.dumps(
            {
                "approved_at": datetime.now(timezone.utc).isoformat(),
                "sample_rate": sample_rate,
                "transcript": normalized_transcript,
                "training_status": "approved_example_not_yet_trained",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return sample_dir


def normalize_voice_command(value: str) -> str:
    normalized = STTTokenizer.normalize(value)

    characters = [
        " "
        if unicodedata.category(character)[0] in {"P", "Z", "C"}
        else character
        for character in normalized
    ]

    return " ".join("".join(characters).split())


def matches_wake_phrase(
    transcript: str,
    wake_phrase: str = "hey xeron",
) -> bool:
    heard = f" {normalize_voice_command(transcript)} "

    phrases = {
        normalize_voice_command(wake_phrase),
        "wake up xeron",
    }

    return any(
        phrase and f" {phrase} " in heard
        for phrase in phrases
    )


def is_affirmative(transcript: str) -> bool:
    normalized = normalize_voice_command(transcript)

    return normalized in {
        "yes",
        "yeah",
        "haan",
        "han",
        "हां",
        "हाँ",
        "send",
    }


def is_stop_listening(transcript: str) -> bool:
    normalized = normalize_voice_command(transcript)

    return normalized in {
        "stop listening",
        "go to sleep",
        "sleep xeron",
        "bas xeron",
        "बस",
        "सो जाओ",
    }


def audio_is_silent(audio: np.ndarray) -> bool:
    return (
        audio.size == 0
        or float(np.max(np.abs(audio))) < 0.003
    )


def run_voice_only_loop(
    model: STTModel,
    tokenizer: STTTokenizer,
    *,
    seconds: float,
    wake_phrase: str,
) -> None:
    session_id: str | None = None

    try:
        check_api()
        session_id = create_chat_session()
        print("[XERON] Main API brain connected.")

    except Exception as exc:
        print(f"[XERON] API not available: {exc}")
        print("[XERON] Local conversation mode enabled.")

    speak_response(
        "XERON ready hai Sir. Wake word ke liye Hey XERON boliye."
    )

    print(
        f"Voice-only mode active. Say '{wake_phrase}' to start. "
        "Press Ctrl+C to stop. No audio is saved."
    )

    while True:
        wake_detected = False
        windows = stream_audio_windows()

        try:
            for audio, sample_rate in windows:
                if audio_is_silent(audio):
                    continue

                transcript = transcribe_audio(
                    audio,
                    sample_rate,
                    model,
                    tokenizer,
                )

                del audio

                if matches_wake_phrase(transcript, wake_phrase):
                    wake_detected = True
                    break

        finally:
            windows.close()

        if not wake_detected:
            continue

        speak_response("Haan Sir, boliye.")

        silent_turns = 0

        while silent_turns < 2:
            audio, sample_rate = capture_audio(seconds)

            if audio_is_silent(audio):
                silent_turns += 1
                del audio
                continue

            silent_turns = 0

            transcript = transcribe_audio(
                audio,
                sample_rate,
                model,
                tokenizer,
            )

            del audio

            if not transcript.strip():
                continue

            print(f"[USER] {transcript}")

            if is_stop_listening(transcript):
                speak_response(
                    "Theek hai Sir. Main wake word ka intezar karunga."
                )
                break

            speak_response(
                f"Maine suna: {transcript}. "
                "Bhejne ke liye haan boliye. "
                "Cancel karne ke liye kuch aur kahiye."
            )

            confirmation_audio, confirmation_rate = capture_audio(2.5)

            confirmation = transcribe_audio(
                confirmation_audio,
                confirmation_rate,
                model,
                tokenizer,
            )

            del confirmation_audio

            if not is_affirmative(confirmation):
                speak_response("Theek hai Sir, message cancel kar diya.")
                continue

            reply = get_brain_reply(transcript, session_id)

            print(f"[XERON] {reply}")
            speak_response(reply)

            time.sleep(0.3)

        print(f"Waiting for '{wake_phrase}'.")

        
def run_voice_loop(
    model: STTModel,
    tokenizer: STTTokenizer,
    *,
    seconds: float,
    speak: bool,
) -> None:
    try:
        check_api()
        session_id = create_chat_session()
        print("[XERON] API connected.")

    except Exception as exc:
        session_id = None
        print(f"[XERON] API unavailable. Local mode active: {exc}")

    print(
        "Experimental voice loop. "
        "Review transcripts before sending."
    )

    print(
        "Press Enter to record, or type q to quit. "
        "Audio stays in memory unless you approve saving it."
    )

    while True:
        command = input("\nReady> ").strip().lower()

        if command in {"q", "quit", "exit"}:
            return

        audio, sample_rate = capture_audio(seconds)

        transcript = transcribe_audio(
            audio,
            sample_rate,
            model,
            tokenizer,
        )

        print(f"\nXERON heard: {transcript or '[no text decoded]'}")

        choice = input("Send as shown? [y]es / [e]dit / [n]o: ").strip().lower()

        if choice == "e":
            message = input("Correct transcript: ").strip()
        elif choice == "y":
            message = transcript
        else:
            message = ""

        if not message:
            del audio
            print("Turn discarded.")
            continue

        reply = get_brain_reply(message, session_id)

        print(f"XERON: {reply}")

        if speak:
            speak_response(reply)

        save_choice = input(
            "Save approved audio for supervised training? [y/N]: "
        ).strip().lower()

        if save_choice == "y":
            sample_dir = save_approved_example(
                audio,
                sample_rate,
                message,
            )
            print(f"Approved example saved: {sample_dir}")

        del audio


def main() -> None:
    configure_utf8_console()

    parser = argparse.ArgumentParser(
        description="Run XERON's local voice assistant."
    )

    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=DEFAULT_CHECKPOINT,
    )

    parser.add_argument(
        "--tokenizer",
        type=Path,
        default=DEFAULT_TOKENIZER,
    )

    parser.add_argument(
        "--seconds",
        type=float,
        default=6.0,
    )

    parser.add_argument(
        "--speak",
        action="store_true",
        help="Speak replies using the temporary local Windows voice.",
    )

    parser.add_argument(
        "--hands-free",
        action="store_true",
        help="Listen locally for the wake phrase.",
    )

    parser.add_argument(
        "--wake-phrase",
        default="hey xeron",
    )

    args = parser.parse_args()

    if not 0.5 <= args.seconds <= 10:
        parser.error("seconds must be between 0.5 and 10.")

    model, tokenizer = load_recognizer(
        args.checkpoint,
        args.tokenizer,
    )

    try:
        if args.hands_free:
            run_voice_only_loop(
                model,
                tokenizer,
                seconds=args.seconds,
                wake_phrase=args.wake_phrase,
            )
        else:
            run_voice_loop(
                model,
                tokenizer,
                seconds=args.seconds,
                speak=args.speak,
            )

    except KeyboardInterrupt:
        print("\nXERON voice loop stopped.")


if __name__ == "__main__":
    main()
