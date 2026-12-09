import unittest

from earcons import CUES, Earcons


class EarconTests(unittest.TestCase):
    def test_plays_each_beep_of_a_cue_in_order(self) -> None:
        calls: list[tuple[int, int]] = []
        Earcons(beeper=lambda f, d: calls.append((f, d))).play("done")
        self.assertEqual(calls, CUES["done"])

    def test_disabled_earcons_are_silent(self) -> None:
        calls: list[tuple[int, int]] = []
        Earcons(beeper=lambda f, d: calls.append((f, d)), enabled=False).play("listening")
        self.assertEqual(calls, [])

    def test_unknown_cue_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Earcons(beeper=lambda f, d: None).play("nope")

    def test_frequencies_are_valid_for_winsound(self) -> None:
        for steps in CUES.values():
            for frequency, duration in steps:
                self.assertTrue(37 <= frequency <= 32767)
                self.assertGreater(duration, 0)


if __name__ == "__main__":
    unittest.main()