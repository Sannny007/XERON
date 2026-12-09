"""Global hotkeys for XERON's voice-only mode (Windows only, standard library only).

parse_hotkey() is a pure function and is unit-tested. HotkeyListener talks to Windows.
RegisterHotKey reports only key-down events, so the design is "press once to start
listening", not "hold to talk". It does not see any other key (it is not a keylogger).
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
PM_REMOVE = 0x0001

_MODIFIERS = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
}
_SPECIAL_KEYS = {"space": 0x20, "enter": 0x0D, "esc": 0x1B, "escape": 0x1B, "pause": 0x13}


class HotkeyError(RuntimeError):
    pass


@dataclass(frozen=True)
class Hotkey:
    modifiers: int
    vk: int
    label: str


def parse_hotkey(text: str) -> Hotkey:
    """Turn 'ctrl+alt+x' into modifier flags and a virtual-key code."""
    parts = [p.strip().lower() for p in text.split("+") if p.strip()]
    if len(parts) < 2:
        raise ValueError("Use at least one modifier and one key, for example ctrl+alt+x")
    *modifier_names, key = parts

    modifiers = 0
    for name in modifier_names:
        if name not in _MODIFIERS:
            raise ValueError(f"Unknown modifier: {name}")
        modifiers |= _MODIFIERS[name]
    if not modifiers & (MOD_CONTROL | MOD_ALT | MOD_WIN):
        raise ValueError("Include ctrl, alt or win so that normal typing is never captured")

    if key in _SPECIAL_KEYS:
        vk = _SPECIAL_KEYS[key]
    elif len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key.upper())  # letters and digits share their ASCII codes with virtual keys
    else:
        raise ValueError(f"Unsupported key: {key}")

    return Hotkey(modifiers | MOD_NOREPEAT, vk, "+".join(parts))


class HotkeyListener:
    """Registers hotkeys and runs a message loop in the calling thread."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise HotkeyError("Global hotkeys are implemented for Windows only")
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user32.RegisterHotKey.restype = wintypes.BOOL
        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UnregisterHotKey.restype = wintypes.BOOL
        user32.PeekMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
            wintypes.UINT,
        ]
        user32.PeekMessageW.restype = wintypes.BOOL
        self._user32 = user32
        self._handlers: dict[int, Callable[[], None]] = {}
        self._next_id = 1
        self._running = False

    def register(self, hotkey: Hotkey, handler: Callable[[], None]) -> None:
        hotkey_id = self._next_id
        if not self._user32.RegisterHotKey(None, hotkey_id, hotkey.modifiers, hotkey.vk):
            code = ctypes.get_last_error()
            raise HotkeyError(
                f"Could not register {hotkey.label} (Windows error {code}). "
                "Another program probably uses this combination; choose a different one."
            )
        self._handlers[hotkey_id] = handler
        self._next_id += 1

    def run(self, poll_seconds: float = 0.05) -> None:
        """Handle hotkey presses until stop() is called. Polling keeps Ctrl+C working."""
        message = wintypes.MSG()
        self._running = True
        try:
            while self._running:
                if self._user32.PeekMessageW(ctypes.byref(message), None, 0, 0, PM_REMOVE):
                    if message.message == WM_HOTKEY:
                        handler = self._handlers.get(int(message.wParam))
                        if handler is not None:
                            try:
                                handler()
                            except Exception as error:  # a broken handler must not kill the loop
                                print(f"hotkey handler error: {error}", file=sys.stderr)
                else:
                    time.sleep(poll_seconds)
        finally:
            self.close()

    def stop(self) -> None:
        self._running = False

    def close(self) -> None:
        for hotkey_id in list(self._handlers):
            self._user32.UnregisterHotKey(None, hotkey_id)
        self._handlers.clear()