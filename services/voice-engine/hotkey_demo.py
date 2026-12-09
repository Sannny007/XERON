"""Hotkey and beep demo for XERON's voice-only mode. It does NOT use the microphone.

Run from services/voice-engine with the project's Python:
    python hotkey_demo.py

Press the listen hotkey anywhere in Windows: a rising beep (the microphone would open),
a pause (pretend listening), a short "thinking" beep, then a "done" double beep.
Press the stop hotkey for the stop cue and to leave. Ctrl+C also exits.
"""

from __future__ import annotations

import argparse
import time

from earcons import Earcons
from hotkeys import HotkeyError, HotkeyListener, parse_hotkey


def main() -> None:
    parser = argparse.ArgumentParser(description="XERON hotkey and beep demo (no microphone)")
    parser.add_argument("--listen-key", default="ctrl+alt+x")
    parser.add_argument("--stop-key", default="ctrl+alt+k")
    parser.add_argument("--silent", action="store_true", help="print only, no beeps")
    args = parser.parse_args()

    earcons = Earcons(enabled=not args.silent)
    listener = HotkeyListener()

    def on_listen() -> None:
        print("hotkey: listen")
        earcons.play("listening")
        time.sleep(1.5)  # pretend to listen; the real microphone comes later
        earcons.play("thinking")
        time.sleep(0.8)
        earcons.play("done")
        print("done")

    def on_stop() -> None:
        print("hotkey: stop")
        earcons.play("stopped")
        listener.stop()

    try:
        listener.register(parse_hotkey(args.listen_key), on_listen)
        listener.register(parse_hotkey(args.stop_key), on_stop)
    except (HotkeyError, ValueError) as error:
        listener.close()
        raise SystemExit(f"error: {error}")

    print(f"Press {args.listen_key} to listen, {args.stop_key} to stop (Ctrl+C also exits).")
    try:
        listener.run()
    except KeyboardInterrupt:
        pass
    finally:
        listener.close()
        print("bye")


if __name__ == "__main__":
    main()