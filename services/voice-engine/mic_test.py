import sys

import numpy as np
import sounddevice as sd


def main() -> None:
    try:
        device_id = sd.default.device[0]

        if device_id is None or device_id < 0:
            print("No default microphone found.")
            sys.exit(1)

        device = sd.query_devices(device_id, "input")

        if device["max_input_channels"] < 1:
            print("Selected device has no microphone input.")
            sys.exit(1)

        sample_rate = int(device["default_samplerate"])

        print(f"Microphone: {device['name']}")
        print("Speak now. Capturing audio for 4 seconds...")

        audio = sd.rec(
            int(4 * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            device=device_id,
        )

        sd.wait()

        peak = float(np.max(np.abs(audio)))
        rms = float(np.sqrt(np.mean(np.square(audio))))

        del audio

        print(f"Peak level: {peak:.4f}")
        print(f"Average level: {rms:.4f}")

        if peak < 0.01:
            print("Very low input detected. Check microphone permissions.")
        else:
            print("Microphone capture successful!")

        print("Audio was not saved to disk.")

    except Exception as error:
        print(f"Microphone test failed: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()