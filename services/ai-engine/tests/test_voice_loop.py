import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

from xeron_ai.voice_loop import (
    audio_is_silent,
    create_chat_session,
    is_stop_listening,
    is_affirmative,
    matches_wake_phrase,
    run_voice_only_loop,
    run_voice_loop,
    save_approved_example,
    speech_chunks,
    speak_response,
)


class TestVoiceLoop(unittest.TestCase):
    def test_approved_example_saves_audio_and_transcript_only_when_called(self):
        with tempfile.TemporaryDirectory() as temporary:
            data_root = Path(temporary) / "XERON-DATA"
            examples_dir = data_root / "corrections"
            audio = np.array([0.0, 0.25, -0.25], dtype=np.float32)

            saved = save_approved_example(
                audio,
                16000,
                "  मैं Hindi पसंद करता हूं।  ",
                examples_dir,
                data_root=data_root,
            )

            self.assertTrue(saved.joinpath("audio.wav").is_file())
            self.assertEqual(
                saved.joinpath("transcript.txt").read_text(encoding="utf-8"),
                "मैं hindi पसंद करता हूं।",
            )
            metadata = json.loads(
                saved.joinpath("metadata.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                metadata["training_status"],
                "approved_example_not_yet_trained",
            )
            with wave.open(str(saved / "audio.wav"), "rb") as wav_file:
                self.assertEqual(wav_file.getframerate(), 16000)
                self.assertEqual(wav_file.getnframes(), 3)

    def test_speech_response_splits_long_text_within_the_windows_voice_limit(self):
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / "speak.ps1"
            script.touch()
            process = MagicMock()
            process.wait.return_value = 0
            text = "Hindi phrase " * 100

            with patch("xeron_ai.voice_loop.subprocess.Popen", return_value=process) as popen:
                speak_response(text, script)

            spoken_chunks = [
                call.args[0][-1]
                for call in popen.call_args_list
            ]
            self.assertGreater(len(spoken_chunks), 1)
            self.assertTrue(all(len(chunk) <= 500 for chunk in spoken_chunks))

    def test_speech_chunks_preserve_long_unbroken_tokens(self):
        chunks = speech_chunks("x" * 1001)

        self.assertEqual(list(map(len, chunks)), [500, 500, 1])
        self.assertEqual("".join(chunks), "x" * 1001)

    def test_wake_phrase_and_spoken_confirmation_match_complete_phrases(self):
        self.assertTrue(matches_wake_phrase("Hey, XERON", "hey xeron"))
        self.assertTrue(matches_wake_phrase("wake up xeron"))
        self.assertFalse(matches_wake_phrase("xeron please"))
        self.assertTrue(is_affirmative("haan"))
        self.assertTrue(is_affirmative("हाँ"))
        self.assertFalse(is_affirmative("haan maybe"))
        self.assertTrue(is_stop_listening("stop listening"))
        self.assertTrue(audio_is_silent(np.zeros(16000, dtype=np.float32)))

    def test_voice_only_loop_closes_wake_stream_and_confirms_before_sending(self):
        wake_audio = np.full(16000 * 3, 0.1, dtype=np.float32)
        spoken_audio = np.full(16000 * 2, 0.1, dtype=np.float32)
        silence = np.zeros(16000, dtype=np.float32)
        stream_closed = False

        def wake_windows():
            nonlocal stream_closed
            try:
                yield wake_audio, 16000
            finally:
                stream_closed = True

        captures = iter([
            (spoken_audio, 16000),
            (spoken_audio, 16000),
            (silence, 16000),
            (silence, 16000),
        ])

        def capture(seconds, device_id):
            self.assertTrue(stream_closed)
            self.assertIn(seconds, {2.5, 6})
            return next(captures)

        with (
            patch("xeron_ai.voice_loop.check_api"),
            patch("xeron_ai.voice_loop.create_chat_session", return_value="session-1"),
            patch(
                "xeron_ai.voice_loop.stream_audio_windows",
                side_effect=[wake_windows(), KeyboardInterrupt],
            ),
            patch("xeron_ai.voice_loop.capture_audio", side_effect=capture),
            patch(
                "xeron_ai.voice_loop.transcribe_audio",
                side_effect=["hey xeron", "add task buy milk", "haan"],
            ),
            patch(
                "xeron_ai.voice_loop.send_to_brain_result",
                return_value={"reply": "Task added."},
            ) as send_to_brain,
            patch("xeron_ai.voice_loop.speak_response"),
            self.assertRaises(KeyboardInterrupt),
        ):
            run_voice_only_loop(
                MagicMock(),
                MagicMock(),
                seconds=6,
                wake_phrase="hey xeron",
            )

            send_to_brain.assert_called_once_with(
            "add task buy milk", "session-1", channel="voice"
        )

    def test_voice_only_mode_reports_when_the_running_api_lacks_sessions(self):
        connection = MagicMock()
        connection.getresponse.return_value.status = 404
        connection.getresponse.return_value.read.return_value = b"not found"

        with patch("xeron_ai.voice_loop.http.client.HTTPConnection", return_value=connection):
            self.assertIsNone(create_chat_session())

        connection.close.assert_called_once()

    def test_declined_transcript_is_not_sent_or_saved(self):
        audio = np.array([0.0, 0.1], dtype=np.float32)
        with (
            patch("xeron_ai.voice_loop.check_api"),
            patch(
                "xeron_ai.voice_loop.capture_audio",
                return_value=(audio, 16000),
            ),
            patch(
                "xeron_ai.voice_loop.transcribe_audio",
                return_value="unreviewed transcript",
            ),
            patch("xeron_ai.voice_loop.send_to_brain") as send_to_brain,
            patch("xeron_ai.voice_loop.save_approved_example") as save_example,
            patch("xeron_ai.voice_loop.speak_response") as speak,
            patch("builtins.input", side_effect=["", "n", "q"]),
        ):
            run_voice_loop(MagicMock(), MagicMock(), seconds=6, speak=False)

        send_to_brain.assert_not_called()
        save_example.assert_not_called()
        speak.assert_not_called()

    def test_edited_transcript_is_sent_and_only_saved_after_approval(self):
        audio = np.array([0.0, 0.1], dtype=np.float32)
        with (
            patch("xeron_ai.voice_loop.check_api"),
            patch(
                "xeron_ai.voice_loop.capture_audio",
                return_value=(audio, 16000),
            ),
            patch(
                "xeron_ai.voice_loop.transcribe_audio",
                return_value="misheard words",
            ),
            patch(
                "xeron_ai.voice_loop.send_to_brain_result",
                return_value={"reply": "XERON reply"},
            ) as send_to_brain,
            patch("xeron_ai.voice_loop.save_approved_example") as save_example,
            patch("xeron_ai.voice_loop.speak_response") as speak,
            patch(
                "builtins.input",
                side_effect=["", "e", "corrected words", "y", "q"],
            ),
        ):
            run_voice_loop(MagicMock(), MagicMock(), seconds=6, speak=False)

        send_to_brain.assert_called_once_with(
            "corrected words", None, channel="text"
        )
        save_example.assert_called_once_with(audio, 16000, "corrected words")
        speak.assert_not_called()


if __name__ == "__main__":
    unittest.main()
