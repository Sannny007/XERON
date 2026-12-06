
from __future__ import annotations

from functools import lru_cache
from math import gcd
from pathlib import Path

import numpy as np


TARGET_RATE = 16000
FRAME_SIZE = 400
HOP_SIZE = 160
FFT_SIZE = 512
MEL_BANDS = 40
RESAMPLE_RADIUS = 32
RESAMPLE_KAISER_BETA = 8.6


@lru_cache(maxsize=16)
def _resampling_phase_weights(
    source_rate: int,
) -> tuple[int, int, np.ndarray, np.ndarray]:
    divisor = gcd(source_rate, TARGET_RATE)
    upsample_factor = TARGET_RATE // divisor
    downsample_factor = source_rate // divisor
    offsets = np.arange(
        -RESAMPLE_RADIUS + 1,
        RESAMPLE_RADIUS + 1,
        dtype=np.int64,
    )
    fractions = (
        np.arange(upsample_factor, dtype=np.float64)
        / upsample_factor
    )
    distances = fractions[:, None] - offsets[None, :]
    window_positions = distances / RESAMPLE_RADIUS
    mask = np.abs(window_positions) <= 1.0
    window = np.zeros_like(distances)
    kaiser_denominator = np.i0(RESAMPLE_KAISER_BETA)
    window[mask] = (
        np.i0(
            RESAMPLE_KAISER_BETA
            * np.sqrt(1.0 - window_positions[mask] ** 2)
        )
        / kaiser_denominator
    )

    cutoff = 0.5 * min(1.0, TARGET_RATE / source_rate)
    weights = (
        2.0 * cutoff
        * np.sinc(2.0 * cutoff * distances)
        * window
    )
    return upsample_factor, downsample_factor, offsets, weights


class AudioDecodeError(RuntimeError):
    """Raised when an audio file cannot be decoded or processed."""


def hz_to_mel(hz: float) -> float:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def mel_to_hz(mel: float) -> float:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def resample_audio(audio: np.ndarray, source_rate: int) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float32)

    if audio.ndim != 1:
        raise ValueError("Audio must be a one-dimensional array.")
    if len(audio) == 0:
        raise ValueError("Audio cannot be empty.")
    if source_rate <= 0:
        raise ValueError("Source sample rate must be positive.")
    if not np.isfinite(audio).all():
        raise ValueError("Audio contains invalid values.")

    if source_rate == TARGET_RATE:
        return audio.copy()

    new_length = round(len(audio) * TARGET_RATE / source_rate)
    if new_length < 1:
        raise ValueError("Audio is too short to resample.")

    upsample_factor, downsample_factor, offsets, phase_weights = (
        _resampling_phase_weights(source_rate)
    )
    output = np.empty(new_length, dtype=np.float32)

    batch_size = 2048

    for batch_start in range(0, new_length, batch_size):
        batch_end = min(batch_start + batch_size, new_length)
        output_indices = np.arange(batch_start, batch_end, dtype=np.int64)
        source_positions = output_indices * downsample_factor
        centers = source_positions // upsample_factor
        phase_indices = source_positions % upsample_factor
        indices = centers[:, None] + offsets[None, :]
        weights = phase_weights[phase_indices]

        valid = (indices >= 0) & (indices < len(audio))
        weights *= valid

        safe_indices = np.clip(indices, 0, len(audio) - 1)
        weight_sums = np.sum(weights, axis=1)

        if np.any(np.abs(weight_sums) < 1e-12):
            raise RuntimeError("Resampling filter produced invalid weights.")

        weights /= weight_sums[:, None]

        output[batch_start:batch_end] = np.sum(
            audio[safe_indices] * weights,
            axis=1,
        )

    return output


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
        left, center, right = bins[band:band + 3]

        for index in range(left, center):
            if center > left:
                filters[band, index] = (
                    index - left
                ) / (center - left)

        for index in range(center, right):
            if right > center:
                filters[band, index] = (
                    right - index
                ) / (right - center)

    return filters


def extract_features(audio: np.ndarray) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float32)

    if audio.ndim != 1 or len(audio) < FRAME_SIZE:
        raise ValueError(
            f"Audio must contain at least {FRAME_SIZE} mono samples."
        )
    if not np.isfinite(audio).all():
        raise ValueError("Audio contains invalid values.")

    emphasized = np.empty_like(audio)
    emphasized[0] = audio[0]
    emphasized[1:] = audio[1:] - 0.97 * audio[:-1]

    window = np.hamming(FRAME_SIZE).astype(np.float32)
    filters = create_mel_filterbank()
    frame_count = 1 + (len(emphasized) - FRAME_SIZE) // HOP_SIZE

    features = np.empty(
        (frame_count, MEL_BANDS),
        dtype=np.float32,
    )

    for frame_index, start in enumerate(
        range(0, len(emphasized) - FRAME_SIZE + 1, HOP_SIZE)
    ):
        frame = emphasized[start:start + FRAME_SIZE] * window
        spectrum = np.fft.rfft(frame, n=FFT_SIZE)
        power = np.abs(spectrum) ** 2 / FFT_SIZE
        mel_energy = filters @ power

        features[frame_index] = np.log(
            np.maximum(mel_energy, 1e-10)
        )

    return features


def load_audio_features(path: str | Path) -> np.ndarray:
    """
    Decode one audio file to mono 16 kHz and return [time, 40] features.

    miniaudio is imported lazily so feature utilities and their tests
    do not require the decoder package at import time.
    """
    source = Path(path)

    if not source.is_file():
        raise FileNotFoundError(f"Audio file not found: {source}")

    try:
        import miniaudio

        info = miniaudio.get_file_info(str(source))

        decoded = miniaudio.decode_file(
            str(source),
            output_format=miniaudio.SampleFormat.FLOAT32,
            nchannels=1,
            sample_rate=info.sample_rate,
        )

        audio = np.asarray(decoded.samples, dtype=np.float32)

        if decoded.nchannels != 1:
            raise AudioDecodeError(
                f"Expected mono audio, got {decoded.nchannels} channels."
            )

        audio = resample_audio(audio, decoded.sample_rate)
        features = extract_features(audio)

        if features.shape[1] != MEL_BANDS:
            raise AudioDecodeError("Unexpected feature dimension.")

        return np.ascontiguousarray(features, dtype=np.float32)

    except Exception as error:
        if isinstance(error, AudioDecodeError):
            raise
        raise AudioDecodeError(
            f"Failed to process audio '{source}': {error}"
        ) from error
