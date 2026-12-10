import io
import wave

import numpy as np

from wav import to_wav_bytes


def read_wav(data: bytes) -> tuple[wave._wave_params, bytes]:
    with wave.open(io.BytesIO(data), "rb") as wav_file:
        return wav_file.getparams(), wav_file.readframes(wav_file.getnframes())


def test_header_is_mono_16_bit_at_the_given_rate():
    params, _ = read_wav(to_wav_bytes(np.zeros(100, dtype=np.float32), 24000))
    assert params.nchannels == 1
    assert params.sampwidth == 2
    assert params.framerate == 24000
    assert params.nframes == 100


def test_samples_are_scaled_to_16_bits():
    _, frames = read_wav(to_wav_bytes(np.array([0.0, 0.5, -0.5], dtype=np.float32), 24000))
    assert np.frombuffer(frames, dtype="<i2").tolist() == [0, 16383, -16383]


def test_loud_samples_are_clipped_not_wrapped():
    _, frames = read_wav(to_wav_bytes(np.array([2.0, -2.0], dtype=np.float32), 24000))
    assert np.frombuffer(frames, dtype="<i2").tolist() == [32767, -32767]
