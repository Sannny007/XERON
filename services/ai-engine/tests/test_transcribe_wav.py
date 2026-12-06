import io
import unittest
import wave

import numpy as np

from xeron_ai.transcribe_wav import (
    MAX_WAV_BYTES,
    decode_wav,
    has_audio_signal,
)


def make_wav(
    samples: np.ndarray,
    *,
    channels: int = 1,
    sample_rate: int = 16000,
    sample_width: int = 2,
) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(samples.tobytes())
    return output.getvalue()


class TestTranscribeWav(unittest.TestCase):
    def test_decodes_mono_16_bit_pcm(self):
        samples = np.array([0, 16384, -16384], dtype="<i2")

        audio, sample_rate = decode_wav(make_wav(samples))

        self.assertEqual(sample_rate, 16000)
        np.testing.assert_allclose(audio, [0.0, 0.5, -0.5])

    def test_rejects_empty_or_oversized_payloads(self):
        for payload in (b"", b"x" * (MAX_WAV_BYTES + 1)):
            with self.subTest(payload_size=len(payload)):
                with self.assertRaises(ValueError):
                    decode_wav(payload)

    def test_rejects_non_mono_and_non_16_bit_audio(self):
        stereo = make_wav(np.array([0, 0], dtype="<i2"), channels=2)
        eight_bit = make_wav(
            np.array([0, 1], dtype="u1"),
            sample_width=1,
        )

        for payload in (stereo, eight_bit):
            with self.subTest(payload=payload[:12]):
                with self.assertRaises(ValueError):
                    decode_wav(payload)

    def test_rejects_invalid_wav(self):
        with self.assertRaises(ValueError):
            decode_wav(b"not a wav file")

    def test_silence_is_not_sent_to_the_recognizer(self):
        silence = np.zeros(16000, dtype=np.float32)
        audible = np.array([0.0, 0.01], dtype=np.float32)

        self.assertFalse(has_audio_signal(silence))
        self.assertTrue(has_audio_signal(audible))


if __name__ == "__main__":
    unittest.main()
