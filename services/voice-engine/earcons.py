"""Audio cues (beeps) for XERON's voice-only mode. Windows, standard library only.

There is no screen, so the state must be audible:
listening = one rising beep, thinking = one short beep, done = two beeps,
error = one low long beep, stopped = three falling beeps.
"""

from __future__ import annotations

from typing import Callable

Beeper = Callable[[int, int], None]  # frequency in Hz, duration in milliseconds

CUES: dict[str, list[tuple[int, int]]] = {
    "listening": [(880, 120)],
    "thinking": [(660, 70)],
    "done": [(660, 70), (880, 90)],
    "error": [(220, 300)],
    "stopped": [(440, 80), (330, 80), (220, 120)],
}


def default_beeper() -> Beeper:
    import winsound

    return winsound.Beep


class Earcons:
    def __init__(self, beeper: Beeper | None = None, enabled: bool = True) -> None:
        self._beeper = beeper
        self.enabled = enabled

    def play(self, name: str) -> None:
        if name not in CUES:
            raise ValueError(f"Unknown cue: {name}")
        if not self.enabled:
            return
        if self._beeper is None:
            self._beeper = default_beeper()
        for frequency, duration in CUES[name]:
            self._beeper(frequency, duration)