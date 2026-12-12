import json
import unittest
from unittest import mock

from xeron_ai import voice_loop

SESSION = "7c9e6679-7425-40de-944b-e07fc1f90ae7"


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
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(b'{"reply": "ok"}'),
        ) as urlopen:
            voice_loop.send_to_brain("hello", SESSION)
        body = sent_body(urlopen)
        self.assertEqual(body["sessionId"], SESSION)
        self.assertEqual(body["channel"], "voice")

    def test_is_uuid(self):
        self.assertTrue(voice_loop.is_uuid(SESSION))
        self.assertFalse(voice_loop.is_uuid("default"))
        self.assertFalse(voice_loop.is_uuid(None))


if __name__ == "__main__":
    unittest.main()