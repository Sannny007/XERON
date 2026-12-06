import sys

import numpy as np
import sounddevice as sd


TARGET_RATE = 16000
DURATION = 4
FRAME_SIZE = 400
HOP_SIZE = 160
FFT_SIZE = 512
MEL_BANDS = 40


def hz_to_mel(hz: float) -> float:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def mel_to_hz(mel: float) -> float:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def resample_audio(audio: np.ndarray, source_rate: int) -> np.ndarray:
    if source_rate == TARGET_RATE:
        return audio

    new_length = round(len(audio) * TARGET_RATE / source_rate)

    old_positions = np.arange(len(audio))
    new_positions = np.linspace(0, len(audio) - 1, new_length)

    return np.interp(
        new_positions,
        old_positions,
        audio,
    ).astype(np.float32)


def create_mel_filterbank() -> np.ndarray:
    low_mel = hz_to_mel(0)
    high_mel = hz_to_mel(TARGET_RATE / 2)

    mel_points = np.linspace(
        low_mel,
        high_mel,
        MEL_BANDS + 2,
    )

    hz_points = mel_to_hz(mel_points)

    bins = np.floor(
        (FFT_SIZE + 1) * hz_points / TARGET_RATE
    ).astype(int)

    filters = np.zeros(
        (MEL_BANDS, FFT_SIZE // 2 + 1),
        dtype=np.float32,
    )

    for band in range(MEL_BANDS):
        left = bins[band]
        center = bins[band + 1]
        right = bins[band + 2]

        for i in range(left, center):
            if center > left:
                filters[band, i] = (
                    i - left
                ) / (center - left)

        for i in range(center, right):
            if right > center:
                filters[band, i] = (
                    right - i
                ) / (right - center)

    return filters


def extract_features(audio: np.ndarray) -> np.ndarray:
    emphasized = np.empty_like(audio)
    emphasized[0] = audio[0]
    emphasized[1:] = (
        audio[1:] - 0.97 * audio[:-1]
    )

    window = np.hamming(FRAME_SIZE).astype(np.float32)

    filters = create_mel_filterbank()
    frames = []

    for start in range(
        0,
        len(emphasized) - FRAME_SIZE + 1,
        HOP_SIZE,
    ):
        frame = emphasized[start:start + FRAME_SIZE]
        frame = frame * window

        spectrum = np.fft.rfft(frame, n=FFT_SIZE)
        power = np.abs(spectrum) ** 2 / FFT_SIZE

        mel_energy = filters @ power

        log_mel = np.log(
            np.maximum(mel_energy, 1e-10)
        )

        frames.append(log_mel)

    return np.asarray(frames, dtype=np.float32)


def main() -> None:
    try:
        device_id = sd.default.device[0]

        if device_id is None or device_id < 0:
            raise RuntimeError("No default microphone found.")

        device = sd.query_devices(device_id, "input")

        if device["max_input_channels"] < 1:
            raise RuntimeError("No microphone input available.")

        source_rate = int(device["default_samplerate"])

        print(f"Microphone: {device['name']}")
        print(f"Input sample rate: {source_rate} Hz")
        print("Speak clearly for 4 seconds...")

        audio = sd.rec(
            int(DURATION * source_rate),
            samplerate=source_rate,
            channels=1,
            dtype="float32",
            device=device_id,
        )

        sd.wait()

        audio = audio.flatten()

        if np.max(np.abs(audio)) < 0.001:
            raise RuntimeError("No usable microphone audio detected.")

        audio = resample_audio(audio, source_rate)

        features = extract_features(audio)

        print("\nAudio processing successful!")
        print(f"Processed samples: {len(audio)}")
        print(f"Feature shape: {features.shape}")
        print(f"Feature range: {features.min():.3f} to {features.max():.3f}")
        print(f"Feature values: {features.size}")
        print("Audio and features were not saved to disk.")

    except Exception as error:
        print(f"Audio processing failed: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()