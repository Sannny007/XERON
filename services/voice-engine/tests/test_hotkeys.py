import unittest

from hotkeys import MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, parse_hotkey


class ParseHotkeyTests(unittest.TestCase):
    def test_letter_key(self) -> None:
        hotkey = parse_hotkey("Ctrl+Alt+X")
        self.assertEqual(hotkey.vk, ord("X"))
        self.assertTrue(hotkey.modifiers & MOD_CONTROL)
        self.assertTrue(hotkey.modifiers & MOD_ALT)
        self.assertTrue(hotkey.modifiers & MOD_NOREPEAT)
        self.assertEqual(hotkey.label, "ctrl+alt+x")

    def test_digit_and_special_keys(self) -> None:
        self.assertEqual(parse_hotkey("ctrl+alt+5").vk, ord("5"))
        self.assertEqual(parse_hotkey("ctrl+alt+space").vk, 0x20)

    def test_rejects_a_missing_modifier(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey("x")

    def test_rejects_an_unknown_modifier(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey("super+x")

    def test_rejects_shift_only_combinations(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey("shift+x")

    def test_rejects_unsupported_keys(self) -> None:
        for text in ("ctrl+alt+f13", "ctrl+alt+é", "ctrl+alt+"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_hotkey(text)


if __name__ == "__main__":
    unittest.main()