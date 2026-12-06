import unittest

import numpy as np

from audio_features import (
    TARGET_RATE,
    extract_features,
    resample_audio,
)


class AudioFeatureTests(unittest.TestCase):

    def test_resampling_output_length(self):
        audio = np.zeros(44100, dtype=np.float32)

        result = resample_audio(audio, 44100)

        self.assertEqual(len(result), TARGET_RATE)

    def test_resampling_preserves_float_type(self):
        audio = np.zeros(44100, dtype=np.float32)

        result = resample_audio(audio, 44100)

        self.assertEqual(result.dtype, np.float32)

    def test_same_rate_returns_same_audio(self):
        audio = np.array(
            [0.1, 0.2, -0.1],
            dtype=np.float32,
        )

        result = resample_audio(audio, TARGET_RATE)

        np.testing.assert_array_equal(result, audio)

    def test_empty_audio_is_rejected(self):
        audio = np.array([], dtype=np.float32)

        with self.assertRaises(ValueError):
            resample_audio(audio, 44100)

    def test_invalid_sample_rate_is_rejected(self):
        audio = np.ones(100, dtype=np.float32)

        with self.assertRaises(ValueError):
            resample_audio(audio, 0)

    def test_non_finite_audio_is_rejected(self):
        audio = np.array(
            [0.1, np.nan, 0.2],
            dtype=np.float32,
        )

        with self.assertRaises(ValueError):
            resample_audio(audio, 44100)

    def test_high_frequency_alias_is_suppressed(self):
        source_rate = 44100
        duration = 1.0
        frequency = 10000

        time = np.arange(
            int(source_rate * duration)
        ) / source_rate

        audio = np.sin(
            2 * np.pi * frequency * time
        ).astype(np.float32)

        result = resample_audio(audio, source_rate)

        input_rms = np.sqrt(np.mean(audio ** 2))
        output_rms = np.sqrt(np.mean(result[100:-100] ** 2))

        self.assertLess(output_rms / input_rms, 0.05)

    def test_feature_shape(self):
        audio = np.zeros(16000, dtype=np.float32)

        features = extract_features(audio)

        self.assertEqual(features.shape, (98, 40))

    def test_features_are_finite(self):
        audio = np.random.default_rng(42).normal(
            0,
            0.1,
            16000,
        ).astype(np.float32)

        features = extract_features(audio)

        self.assertTrue(np.isfinite(features).all())


if __name__ == "__main__":
    unittest.main(verbosity=2)