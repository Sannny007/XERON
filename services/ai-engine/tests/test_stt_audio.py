
import unittest

import numpy as np

from xeron_ai.stt_audio import (
    MEL_BANDS,
    RESAMPLE_KAISER_BETA,
    RESAMPLE_RADIUS,
    TARGET_RATE,
    extract_features,
    resample_audio,
)


def reference_resample(audio: np.ndarray, source_rate: int) -> np.ndarray:
    new_length = round(len(audio) * TARGET_RATE / source_rate)
    offsets = np.arange(-RESAMPLE_RADIUS + 1, RESAMPLE_RADIUS + 1)
    cutoff = 0.5 * min(1.0, TARGET_RATE / source_rate)
    denominator = np.i0(RESAMPLE_KAISER_BETA)
    output = np.empty(new_length, dtype=np.float32)

    for output_index in range(new_length):
        position = output_index * source_rate / TARGET_RATE
        center = int(np.floor(position))
        indices = center + offsets
        distances = position - indices
        window_positions = distances / RESAMPLE_RADIUS
        mask = np.abs(window_positions) <= 1.0
        window = np.zeros_like(distances)
        window[mask] = (
            np.i0(
                RESAMPLE_KAISER_BETA
                * np.sqrt(1.0 - window_positions[mask] ** 2)
            )
            / denominator
        )
        weights = (
            2.0 * cutoff
            * np.sinc(2.0 * cutoff * distances)
            * window
        )
        valid = (indices >= 0) & (indices < len(audio))
        weights *= valid
        weights /= weights.sum()
        output[output_index] = np.sum(
            audio[np.clip(indices, 0, len(audio) - 1)] * weights
        )

    return output


class TestSTTAudio(unittest.TestCase):
    def test_resample_to_target_rate(self):
        audio = np.ones(8000, dtype=np.float32)

        result = resample_audio(audio, 8000)

        self.assertEqual(len(result), 16000)
        self.assertEqual(result.dtype, np.float32)

    def test_same_rate_returns_copy(self):
        audio = np.ones(1600, dtype=np.float32)

        result = resample_audio(audio, TARGET_RATE)

        self.assertEqual(len(result), len(audio))
        self.assertFalse(np.shares_memory(audio, result))

    def test_resampling_matches_the_windowed_sinc_reference(self):
        audio = np.random.default_rng(42).normal(
            0,
            0.1,
            1103,
        ).astype(np.float32)

        result = resample_audio(audio, 44100)
        expected = reference_resample(audio, 44100)

        np.testing.assert_allclose(result, expected, rtol=1e-6, atol=1e-6)

    def test_invalid_audio_dimensions(self):
        with self.assertRaises(ValueError):
            resample_audio(np.zeros((10, 2)), 16000)

    def test_invalid_sample_rate(self):
        with self.assertRaises(ValueError):
            resample_audio(np.ones(100), 0)

    def test_extract_feature_shape(self):
        audio = np.random.default_rng(7).normal(
            0,
            0.1,
            16000,
        ).astype(np.float32)

        features = extract_features(audio)

        self.assertEqual(features.ndim, 2)
        self.assertEqual(features.shape[1], MEL_BANDS)
        self.assertEqual(features.dtype, np.float32)
        self.assertTrue(np.isfinite(features).all())

    def test_audio_too_short_for_features(self):
        with self.assertRaises(ValueError):
            extract_features(np.zeros(100, dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
