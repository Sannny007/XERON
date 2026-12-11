import json
import unittest
from unittest import mock

from xeron_ai import voice_loop


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


def sent_body(urlopen_mock) -> dict:
    request = urlopen_mock.call_args.args[0]
    return json.loads(request.data.decode("utf-8"))


class VoiceChannelTests(unittest.TestCase):
    def test_defaults_to_voice_channel(self):
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(b'{"reply": "ok"}'),
        ) as urlopen:
            voice_loop.send_to_brain("haan")
        self.assertEqual(sent_body(urlopen)["channel"], "voice")

    def test_explicit_text_channel_is_sent(self):
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(b'{"reply": "ok"}'),
        ) as urlopen:
            voice_loop.send_to_brain("yes", channel="text")
        self.assertEqual(sent_body(urlopen)["channel"], "text")

    def test_session_id_is_still_sent(self):
        session = "7c9e6679-7425-40de-944b-e07fc1f90ae7"
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(b'{"reply": "ok"}'),
        ) as urlopen:
            voice_loop.send_to_brain("hello", session)
        body = sent_body(urlopen)
        self.assertEqual(body["sessionId"], session)
        self.assertEqual(body["channel"], "voice")

SESSION = "7c9e6679-7425-40de-944b-e07fc1f90ae7"


class ConfirmHandlerTests(unittest.TestCase):
    def test_key_press_sends_haan_on_key_channel(self):
        with mock.patch.object(
            voice_loop, "send_to_brain", return_value="done"
        ) as send, mock.patch.object(voice_loop, "speak_response") as speak:
            voice_loop.make_confirm_handler(lambda: SESSION, speak=True)()
        send.assert_called_once_with("haan", SESSION, channel="key")
        speak.assert_called_once_with("done", enabled=True)

    def test_api_failure_does_not_raise(self):
        with mock.patch.object(
            voice_loop, "send_to_brain", side_effect=RuntimeError("down")
        ):
            voice_loop.make_confirm_handler(lambda: None)()

    def test_is_uuid(self):
        self.assertTrue(voice_loop.is_uuid(SESSION))
        self.assertFalse(voice_loop.is_uuid("default"))
        self.assertFalse(voice_loop.is_uuid(None))


if __name__ == "__main__":
    unittest.main()