
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from datetime import datetime, timezone
from pathlib import Path

from collections import deque
from threading import Lock, Timer
from typing import Any, Generator
from uuid import UUID, uuid4

import numpy as np



API_BASE_URL = "http://127.0.0.1:4800"
CHAT_ENDPOINT = f"{API_BASE_URL}/api/v1/chat"

DEFAULT_INPUT_DEVICE = 12
DEFAULT_SAMPLE_WINDOW = 3.0
DEFAULT_HOP_SECONDS = 0.75

WAKE_PHRASE = "hey xeron"

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)

VOICE_ENGINE_DIR = os.path.join(
    PROJECT_ROOT,
    "services",
    "voice-engine",
)

SPEAK_SCRIPT = os.path.join(
    VOICE_ENGINE_DIR,
    "speak.ps1",
)

MAX_SPEECH_TEXT = 500
DEFAULT_CONFIRM_KEY = "ctrl+alt+shift+y"
DEFAULT_CANCEL_KEY = "ctrl+alt+shift+n"
KEY_CONFIRM_TIMEOUT = 30.0



def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()



def check_api_connection() -> bool:
    request = urllib.request.Request(
        f"{API_BASE_URL}/api/v1/health",
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=3,
        ) as response:
            return response.status == 200

    except Exception:
        return False


def send_chat_message(
    message: str,
    session_id: str,
    channel: str = "voice",
) -> dict[str, Any]:

    payload = {
        "message": message,
        "sessionId": session_id,
        "channel": channel,
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        CHAT_ENDPOINT,
        data=data,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=60,
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

            if not isinstance(result, dict):
                raise RuntimeError("Invalid API response.")

            return result

    except urllib.error.HTTPError as error:
        details = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"API HTTP error {error.code}: {details}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not connect to XERON API: {error}"
        ) from error


def extract_reply(result: dict[str, Any]) -> str:

    for key in (
        "reply",
        "response",
        "message",
        "text",
    ):
        value = result.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip()

    data = result.get("data")

    if isinstance(data, dict):
        for key in (
            "reply",
            "response",
            "message",
            "text",
        ):
            value = data.get(key)

            if isinstance(value, str) and value.strip():
                return value.strip()

    return (
        "Sir, API se response mila hai, "
        "lekin reply text available nahi hai."
    )


def check_api() -> None:
    connection = http.client.HTTPConnection(
        "127.0.0.1",
        4800,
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
        "127.0.0.1",
        4800,
        timeout=10,
    )
    try:
        connection.request(
            "POST",
            "/api/v1/chat/sessions",
            body=b"{}",
            headers={"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        body = response.read().decode("utf-8")
    finally:
        connection.close()
    if response.status == 404:
        return None
    if response.status != 201:
        raise RuntimeError(
            f"Session API returned HTTP {response.status}: {body}"
        )
    try:
        result = json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError("Invalid XERON chat session response.") from error

    if not isinstance(result, dict) or not isinstance(result.get("id"), str):
        raise ValueError("Invalid XERON chat session response.")
    return result["id"]


def send_to_brain_result(
    message: str,
    session_id: str | None = None,
    channel: str = "voice",
) -> dict[str, Any]:
    # Fail closed: everything this module sends is treated as recognized speech unless the
    # caller says it was typed ("text") or came from a physical key press ("key").
    request_body: dict[str, str] = {"message": message, "channel": channel}
    if session_id is not None:
        request_body["sessionId"] = session_id
    payload = json.dumps(request_body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        CHAT_ENDPOINT,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not isinstance(result, dict):
        raise RuntimeError("Invalid chat API response.")
    return result


def send_to_brain(
    message: str,
    session_id: str | None = None,
    channel: str = "voice",
) -> str:
    return extract_reply(send_to_brain_result(message, session_id, channel))


def wait_for_key_confirmation(
    confirm_key: str = DEFAULT_CONFIRM_KEY,
    cancel_key: str = DEFAULT_CANCEL_KEY,
    timeout_seconds: float = KEY_CONFIRM_TIMEOUT,
) -> str | None:
    """Wait for a physical hotkey. Returns "yes", "no", or None on timeout or error.

    Fails closed: if the hotkeys cannot be registered, nothing is confirmed.
    """
    if VOICE_ENGINE_DIR not in sys.path:
        sys.path.insert(0, VOICE_ENGINE_DIR)
    try:
        from hotkeys import HotkeyError, HotkeyListener, parse_hotkey
    except ImportError as error:
        print(f"[XERON] Hotkeys unavailable: {error}")
        return None

    decision: list[str] = []
    try:
        listener = HotkeyListener()

        def choose(answer: str):
            def handler() -> None:
                decision.append(answer)
                listener.stop()

            return handler

        listener.register(parse_hotkey(confirm_key), choose("yes"))
        listener.register(parse_hotkey(cancel_key), choose("no"))
    except (HotkeyError, ValueError) as error:
        print(f"[XERON] Could not register the confirmation keys: {error}")
        return None

    timer = Timer(timeout_seconds, listener.stop)
    timer.daemon = True
    timer.start()
    try:
        listener.run()
    finally:
        timer.cancel()
        listener.close()
    return decision[0] if decision else None


def handle_brain_result(
    result: dict[str, Any],
    session_id: str | None,
    speak: bool,
    confirm_key: str,
    cancel_key: str,
) -> str:
    """Return the final reply. If the API wants a physical key, wait for it (fail closed)."""
    reply = extract_reply(result)
    if result.get("intent") != "confirm_requires_key":
        return reply

    print(f"[XERON] {reply}")
    speak_response(reply, enabled=speak)
    print(
        f"[XERON] Press {confirm_key} to confirm or {cancel_key} to cancel "
        f"({int(KEY_CONFIRM_TIMEOUT)} seconds)."
    )

    decision = wait_for_key_confirmation(confirm_key, cancel_key)
    if decision == "yes":
        answer = "haan"
    elif decision == "no":
        answer = "nahi"
    else:
        return "Sir, koi key nahi dabi, isliye kaam confirm nahi hua."

    return extract_reply(send_to_brain_result(answer, session_id, channel="key"))


def save_approved_example(
    audio: np.ndarray,
    sample_rate: int,
    transcript: str,
    examples_dir: str | os.PathLike[str] | None = None,
    data_root: str | os.PathLike[str] | None = None,
) -> Path:
    if data_root is None:
        data_root = os.environ.get("XERON_DATA_ROOT", r"D:\XERON-DATA")
    data_root_path = Path(data_root).resolve()
    if examples_dir is None:
        examples_dir = data_root_path / "stt-approved-corrections"
    destination_root = Path(examples_dir).resolve()

    if not destination_root.is_relative_to(data_root_path):
        raise ValueError(
            f"Approved examples must remain under {data_root_path}."
        )

    from xeron_ai.stt_tokenizer import STTTokenizer

    normalized_transcript = STTTokenizer.normalize(transcript)
    samples = np.asarray(audio, dtype=np.float32).reshape(-1)
    if not normalized_transcript:
        raise ValueError("Cannot save an empty approved transcript.")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive.")
    if samples.size == 0 or not np.isfinite(samples).all():
        raise ValueError("Cannot save empty or invalid audio.")

    destination_root.mkdir(parents=True, exist_ok=True)
    sample_dir = destination_root / str(uuid4())
    sample_dir.mkdir(exist_ok=False)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")

    with wave.open(str(sample_dir / "audio.wav"), "wb") as wav_file:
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



def get_input_device_info(
    device_id: int = DEFAULT_INPUT_DEVICE,
) -> tuple[dict[str, Any], int]:

    import sounddevice as sd

    device = sd.query_devices(
        device_id,
        "input",
    )

    if int(device["max_input_channels"]) < 1:
        raise RuntimeError(
            "Selected device has no microphone input."
        )

    sample_rate = int(
        device["default_samplerate"]
    )

    if sample_rate <= 0:
        raise RuntimeError(
            "Invalid microphone sample rate."
        )

    return device, sample_rate


def capture_audio(
    seconds: float,
    device_id: int,
) -> tuple[np.ndarray, int]:

    import sounddevice as sd

    device, sample_rate = get_input_device_info(
        device_id
    )

    print(
        f"Microphone: {device['name']} "
        f"({sample_rate} Hz)"
    )

    print(
        f"Listening for {seconds:g} seconds..."
    )

    recording = sd.rec(
        int(seconds * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype="float32",
        device=device_id,
    )

    sd.wait()

    audio = np.asarray(
        recording[:, 0],
        dtype=np.float32,
    ).copy()

    if audio.size == 0:
        raise RuntimeError(
            "Microphone returned empty audio."
        )

    if not np.isfinite(audio).all():
        raise RuntimeError(
            "Microphone returned invalid audio."
        )

    return audio, sample_rate


def stream_audio_windows(
    device_id: int = DEFAULT_INPUT_DEVICE,
    window_seconds: float = DEFAULT_SAMPLE_WINDOW,
    hop_seconds: float = DEFAULT_HOP_SECONDS,
) -> Generator[tuple[np.ndarray, int], None, None]:

    import sounddevice as sd

    if (
        window_seconds <= 0
        or hop_seconds <= 0
        or hop_seconds > window_seconds
    ):
        raise ValueError(
            "Invalid audio window configuration."
        )

    device, sample_rate = get_input_device_info(
        device_id
    )

    window_frames = int(
        window_seconds * sample_rate
    )

    hop_frames = int(
        hop_seconds * sample_rate
    )

    audio_buffer: deque[np.ndarray] = deque()

    total_frames = 0
    frames_since_emit = 0

    buffer_lock = Lock()
    warning: list[str] = []

    def callback(
        indata: np.ndarray,
        frames: int,
        *callback_args: Any,
    ) -> None:

        nonlocal total_frames
        nonlocal frames_since_emit

        status = (
            callback_args[-1]
            if callback_args
            else None
        )

        if status:
            with buffer_lock:
                warning.append(str(status))
                audio_buffer.clear()
                total_frames = 0
                frames_since_emit = 0
            return

        audio_chunk = np.asarray(
            indata[:, 0],
            dtype=np.float32,
        ).copy()

        with buffer_lock:

            audio_buffer.append(audio_chunk)

            total_frames += len(audio_chunk)
            frames_since_emit += len(audio_chunk)

            excess = total_frames - window_frames

            while excess > 0 and audio_buffer:

                first = audio_buffer[0]

                if len(first) <= excess:
                    audio_buffer.popleft()
                    total_frames -= len(first)
                    excess -= len(first)

                else:
                    audio_buffer[0] = first[excess:]
                    total_frames -= excess
                    excess = 0

    print(
        f"Microphone: {device['name']} "
        f"({sample_rate} Hz)"
    )

    print(
        "Listening locally. Audio is held "
        "in a short memory buffer."
    )

    with sd.InputStream(
        samplerate=sample_rate,
        channels=1,
        dtype="float32",
        device=device_id,
        callback=callback,
    ):

        while True:

            time.sleep(0.05)

            audio: np.ndarray | None = None

            with buffer_lock:

                if warning:
                    print(
                        "Microphone warning:",
                        warning.pop(0),
                    )

                if total_frames < window_frames:
                    continue

                if frames_since_emit < hop_frames:
                    continue

                frames_since_emit = 0

                chunks = list(audio_buffer)

                audio = np.concatenate(chunks)

                if len(audio) > window_frames:
                    audio = audio[-window_frames:]

            if audio is not None:
                yield audio.copy(), sample_rate



def load_stt_components(
    checkpoint_path: str,
    tokenizer_path: str,
) -> tuple[Any, Any]:

    import torch

    from xeron_ai.stt_model import (
        STTConfig,
        STTModel,
    )

    from xeron_ai.stt_tokenizer import (
        STTTokenizer,
    )

    tokenizer = STTTokenizer.load(
        tokenizer_path
    )

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=True,
    )

    if (
        not isinstance(checkpoint, dict)
        or checkpoint.get("format_version") != 1
    ):
        raise ValueError(
            "Unsupported STT checkpoint format."
        )

    config_data = checkpoint.get(
        "model_config"
    )

    state_dict = checkpoint.get(
        "model_state_dict"
    )

    if not isinstance(config_data, dict):
        raise ValueError(
            "Checkpoint has no valid model_config."
        )

    if not isinstance(state_dict, dict):
        raise ValueError(
            "Checkpoint has no valid model_state_dict."
        )

    config = STTConfig(**config_data)

    if config.vocab_size != tokenizer.vocab_size:
        raise ValueError(
            "Checkpoint vocabulary does not match tokenizer."
        )

    model = STTModel(config)

    model.load_state_dict(
        state_dict
    )

    model.eval()

    return model, tokenizer


def transcribe_audio(
    audio: np.ndarray,
    sample_rate: int,
    model: Any,
    tokenizer: Any,
) -> str:

    import torch

    from xeron_ai.evaluate_stt import (
        decode_prediction,
    )

    from xeron_ai.stt_audio import (
        extract_features,
        resample_audio,
    )

    if audio.size == 0:
        return ""

    audio = np.asarray(
        audio,
        dtype=np.float32,
    )

    if not np.isfinite(audio).all():
        raise ValueError(
            "Audio contains invalid values."
        )

    processed_audio = resample_audio(
        audio,
        sample_rate,
    )

    features = extract_features(
        processed_audio
    )

    if (
        features.ndim != 2
        or features.shape[1] != 40
    ):
        raise ValueError(
            f"Unexpected feature shape: {features.shape}"
        )

    feature_tensor = torch.from_numpy(
        features
    ).to(torch.float32).unsqueeze(0)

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

    valid_length = int(
        output_lengths[0].item()
    )

    predicted_ids = log_probs[
        :valid_length, 0
    ].argmax(dim=-1).tolist()

    return decode_prediction(
        predicted_ids,
        tokenizer,
    ).strip()


def load_recognizer(
    checkpoint_path: str | os.PathLike[str],
    tokenizer_path: str | os.PathLike[str],
) -> tuple[Any, Any]:
    return load_stt_components(
        os.fspath(checkpoint_path),
        os.fspath(tokenizer_path),
    )


def audio_is_silent(audio: np.ndarray) -> bool:
    return (
        audio.size == 0
        or float(np.max(np.abs(audio))) < 0.003
    )



def matches_wake_phrase(
    transcript: str,
    wake_phrase: str = WAKE_PHRASE,
) -> bool:

    normalized_transcript = normalize_text(
        transcript
    )

    normalized_wake_phrase = normalize_text(
        wake_phrase
    )

    if not normalized_transcript:
        return False

    return (
        normalized_wake_phrase in normalized_transcript
        or "wake up xeron" in normalized_transcript
    )


def is_affirmative(transcript: str) -> bool:
    normalized = normalize_text(transcript)
    raw = transcript.strip()
    return normalized in {
        "yes",
        "yeah",
        "haan",
        "han",
        "haan",
        "ha",
        "हां",
        "हाँ",
        "send",
    } or raw in {"हाँ", "हां", "haan", "ha"}


def is_stop_listening(transcript: str) -> bool:
    normalized = normalize_text(transcript)
    return normalized in {
        "stop listening",
        "go to sleep",
        "sleep xeron",
        "bas xeron",
        "बस",
        "सो जाओ",
    }



def speech_chunks(text: str) -> list[str]:
    chunks: list[str] = []
    remaining = text.strip()
    while len(remaining) > MAX_SPEECH_TEXT:
        split_at = remaining.rfind(" ", 0, MAX_SPEECH_TEXT + 1)
        if split_at < 1:
            split_at = MAX_SPEECH_TEXT
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


def speak_response(
    text: str,
    enabled: bool | str | os.PathLike[str] = True,
) -> None:
    speech_script = SPEAK_SCRIPT
    if isinstance(enabled, (str, os.PathLike)):
        speech_script = os.fspath(enabled)
        enabled = True

    if not enabled:
        return

    if not isinstance(text, str):
        return

    text = text.strip()
    if not text:
        return

    if not os.path.isfile(speech_script):
        print("[VOICE] Speech script not found.")
        return

    for chunk in speech_chunks(text):
        command = [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            speech_script,
            "-Text",
            chunk,
        ]

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

            output = process.communicate(timeout=45)
            error = output[1] if isinstance(output, tuple) and len(output) > 1 else ""

            return_code = getattr(process, "returncode", 0)
            if isinstance(return_code, int) and return_code != 0:
                print(
                    "[VOICE] Speech process failed:",
                    error or return_code,
                )

        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            print("[VOICE] Speech process timed out.")

        except Exception as error:
            print("[VOICE] Speech error:", error)



def process_user_message(
    message: str,
    session_id: str,
    speak: bool,
) -> None:

    message = message.strip()

    if not message:
        return

    print()
    print("[YOU]", message)

    try:

        result = send_chat_message(
            message,
            session_id,
        )

        reply = extract_reply(result)

        print("[XERON]", reply)

        speak_response(
            reply,
            enabled=speak,
        )

    except Exception as error:

        print(
            "[XERON ERROR]",
            error,
        )

        speak_response(
            "Sir, API se connection mein problem aa gayi hai.",
            enabled=speak,
        )

def is_uuid(value: str | None) -> bool:
    try:
        UUID(str(value))
    except ValueError:
        return False
    return True

def run_voice_only_loop(
    model: Any,
    tokenizer: Any,
    session_id: str = "default",
    seconds: float = 6.0,
    wake_phrase: str = WAKE_PHRASE,
    speak: bool = False,
    input_device: int = DEFAULT_INPUT_DEVICE,
    confirm_key: str = DEFAULT_CONFIRM_KEY,
    cancel_key: str = DEFAULT_CANCEL_KEY,
) -> None:
    active_session: str | None = session_id if is_uuid(session_id) else None
    try:
        check_api()
        created_session = create_chat_session()
        if created_session:
            active_session = created_session
    except Exception as error:
        print(f"[XERON] API unavailable. Local mode active: {error}")

        print(f"[XERON] Physical keys: {confirm_key} = confirm, {cancel_key} = cancel.")

    try:
        while True:
            windows = stream_audio_windows(device_id=input_device)
            wake_detected = False
            try:
                for audio, sample_rate in windows:
                    transcript = transcribe_audio(
                        audio,
                        sample_rate,
                        model,
                        tokenizer,
                    )
                    if transcript and matches_wake_phrase(transcript, wake_phrase):
                        print("[WAKE CHECK] Heard:", repr(transcript))
                        wake_detected = True
                        break
            finally:
                windows.close()

            if not wake_detected:
                continue

            print("[XERON] Wake phrase detected.")
            speak_response("Ji Sir, boliye.", enabled=speak)
            print("[XERON] Listening to your message...")

            message_audio, message_rate = capture_audio(seconds, input_device)
            message = transcribe_audio(
                message_audio,
                message_rate,
                model,
                tokenizer,
            )
            if not message:
                speak_response(
                    "Sir, mujhe aapki baat clear nahi sunai di.",
                    enabled=speak,
                )
                continue

            if is_stop_listening(message):
                speak_response("Ji Sir.", enabled=speak)
                break

            print(f"[USER] {message}")
            speak_response(
                f"Maine suna: {message}. Bhejne ke liye haan boliye.",
                enabled=speak,
            )

            confirmation_audio, confirmation_rate = capture_audio(2.5, input_device)
            confirmation = transcribe_audio(
                confirmation_audio,
                confirmation_rate,
                model,
                tokenizer,
            )
            if not is_affirmative(confirmation):
                speak_response(
                    "Theek hai Sir, message cancel kar diya.",
                    enabled=speak,
                )
                continue

            result = send_to_brain_result(message, active_session, channel="voice")
            reply = handle_brain_result(
                result, active_session, speak, confirm_key, cancel_key
            )
            print(f"[XERON] {reply}")
            speak_response(reply, enabled=speak)

    finally:
        print("\n[XERON] Voice loop stopped.")


def run_voice_loop(
    model: Any,
    tokenizer: Any,
    session_id: str = "default",
    seconds: float = 5.0,
    speak: bool = False,
    input_device: int = DEFAULT_INPUT_DEVICE,
    confirm_key: str = DEFAULT_CONFIRM_KEY,
    cancel_key: str = DEFAULT_CANCEL_KEY,
) -> None:

    print(
        "[XERON] Manual voice mode active."
    )

    print(
        "Press Enter to record. Type q to quit."
    )

    active_session_id: str | None = None
    try:
        check_api()
        created_session = create_chat_session()
        if created_session:
            active_session_id = created_session
        print("[XERON] API connected.")
    except Exception as error:
        print(f"[XERON] API unavailable. Local mode active: {error}")

    while True:

        try:

            command = input(
                "\n[XERON] Press Enter to speak: "
            ).strip().lower()

            if command in (
                "q",
                "quit",
                "exit",
            ):
                break

            audio, sample_rate = capture_audio(seconds, input_device)
            transcript = transcribe_audio(
                audio,
                sample_rate,
                model,
                tokenizer,
            )
            print(f"\nXERON heard: {transcript or '[no text decoded]'}")

            choice = input(
                "Send as shown? [y]es / [e]dit / [n]o: "
            ).strip().lower()
            channel = "voice" if choice == "y" else "text"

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

            try:
                result = send_to_brain_result(
                    message, active_session_id, channel=channel
                )
                reply = handle_brain_result(
                    result, active_session_id, speak, confirm_key, cancel_key
                )
            except Exception as error:
                reply = f"Sir, API se baat nahi ho pa rahi: {error}"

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

        except KeyboardInterrupt:
            break

        except Exception as error:

            print(
                "[XERON ERROR]",
                error,
            )



def main() -> None:

    parser = argparse.ArgumentParser(
        description="XERON Voice Interface"
    )

    parser.add_argument(
        "--checkpoint",
        required=True,
        help="STT model checkpoint path.",
    )

    parser.add_argument(
        "--tokenizer",
        required=True,
        help="STT tokenizer path.",
    )

    parser.add_argument(
        "--seconds",
        type=float,
        default=5.0,
        help="Manual recording duration.",
    )

    parser.add_argument(
        "--speak",
        action="store_true",
        help="Enable speech output.",
    )

    parser.add_argument(
        "--hands-free",
        action="store_true",
        help="Enable hands-free wake phrase mode.",
    )

    parser.add_argument(
        "--wake-phrase",
        type=str,
        default=WAKE_PHRASE,
        help="Wake phrase.",
    )

    parser.add_argument(
        "--input-device",
        type=int,
        default=DEFAULT_INPUT_DEVICE,
        help="Microphone device ID.",
    )

    parser.add_argument(
        "--session-id",
        type=str,
        default="default",
        help="API conversation session ID.",
    )

    parser.add_argument(
        "--confirm-key",
        default=DEFAULT_CONFIRM_KEY,
        help="Physical hotkey that confirms a pending action.",
    )

    parser.add_argument(
        "--cancel-key",
        default=DEFAULT_CANCEL_KEY,
        help="Physical hotkey that cancels a pending action.",
    )

    args = parser.parse_args()

    if args.seconds <= 0:
        parser.error("--seconds must be positive.")

    if not os.path.isfile(args.checkpoint):
        raise FileNotFoundError(
            f"STT checkpoint not found: {args.checkpoint}"
        )

    if not os.path.isfile(args.tokenizer):
        raise FileNotFoundError(
            f"Tokenizer not found: {args.tokenizer}"
        )

    if not check_api_connection():
        raise RuntimeError(
            "XERON API is unavailable at "
            f"{API_BASE_URL}"
        )

    print(
        "[XERON] Loading from-scratch STT model..."
    )

    model, tokenizer = load_stt_components(
        args.checkpoint,
        args.tokenizer,
    )

    print(
        "[XERON] STT model loaded."
    )

    if args.hands_free:

        run_voice_only_loop(
            model,
            tokenizer,
            session_id=args.session_id,
            wake_phrase=args.wake_phrase,
            speak=args.speak,
            input_device=args.input_device,
            confirm_key=args.confirm_key,
            cancel_key=args.cancel_key,
        )

    else:

        run_voice_loop(
            model,
            tokenizer,
            session_id=args.session_id,
            seconds=args.seconds,
            speak=args.speak,
            input_device=args.input_device,
            confirm_key=args.confirm_key,
            cancel_key=args.cancel_key,
        )


if __name__ == "__main__":
    main()


    
