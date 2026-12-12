import json
import unittest
from unittest import mock

from xeron_ai import voice_loop

BLOCKED = {"reply": "Keyboard dabaiye.", "intent": "confirm_requires_key"}


class KeyConfirmationTests(unittest.TestCase):
    def run_blocked(self, decision, send_result=None):
        with (
            mock.patch.object(voice_loop, "wait_for_key_confirmation", return_value=decision) as wait,
            mock.patch.object(
                voice_loop, "send_to_brain_result", return_value=send_result or {"reply": "ok"}
            ) as send,
            mock.patch.object(voice_loop, "speak_response"),
        ):
            reply = voice_loop.handle_brain_result(BLOCKED, "s1", False, "ctrl+alt+y", "ctrl+alt+n")
        return reply, wait, send

    def test_a_normal_reply_does_not_wait_for_a_key(self) -> None:
        with mock.patch.object(voice_loop, "wait_for_key_confirmation") as wait:
            reply = voice_loop.handle_brain_result(
                {"reply": "Namaste", "intent": "greet"}, None, False, "ctrl+alt+y", "ctrl+alt+n"
            )
        self.assertEqual(reply, "Namaste")
        wait.assert_not_called()

    def test_the_yes_key_confirms_with_the_key_channel(self) -> None:
        reply, _, send = self.run_blocked("yes", {"reply": "Notepad open kar diya."})
        send.assert_called_once_with("haan", "s1", channel="key")
        self.assertEqual(reply, "Notepad open kar diya.")

    def test_the_cancel_key_sends_nahi_with_the_key_channel(self) -> None:
        _, _, send = self.run_blocked("no", {"reply": "Cancel kar diya."})
        send.assert_called_once_with("nahi", "s1", channel="key")

    def test_a_timeout_never_confirms(self) -> None:
        reply, _, send = self.run_blocked(None)
        send.assert_not_called()
        self.assertIn("confirm nahi hua", reply)

    def test_messages_from_this_module_default_to_the_voice_channel(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"reply": "ok", "intent": "greet"}'
        with mock.patch.object(voice_loop.urllib.request, "urlopen", return_value=response) as opened:
            voice_loop.send_to_brain_result("haan")
        request = opened.call_args.args[0]
        self.assertEqual(json.loads(request.data)["channel"], "voice")


if __name__ == "__main__":
    unittest.main()