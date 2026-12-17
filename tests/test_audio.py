"""Audio conversion / chunking and Wyoming event round-trips."""

from __future__ import annotations

import numpy as np
from wyoming.audio import AudioChunk, AudioStart, AudioStop

from wyoming_audio8 import __main__ as server


def test_float_to_pcm16_is_clipped_and_little_endian():
    audio = np.array([-2.0, -1.0, 0.0, 1.0, 2.0], dtype=np.float32)
    pcm = server.to_pcm16(audio)
    assert pcm.dtype == np.dtype("<i2")
    assert pcm.tolist() == [-32767, -32767, 0, 32767, 32767]


def test_iter_chunks_covers_every_sample_once():
    audio = np.arange(10, dtype=np.int16)
    chunks = list(server.iter_chunks(audio, 4))
    assert [len(chunk) for chunk in chunks] == [4, 4, 2]
    assert np.concatenate(chunks).tolist() == audio.tolist()


def test_iter_chunks_rejects_zero_size():
    with np.testing.assert_raises(ValueError):
        list(server.iter_chunks(np.zeros(4, dtype=np.int16), 0))


def test_event_round_trip_preserves_audio_and_format():
    rate, width, channels = 44100, 2, 1
    pcm = server.to_pcm16(np.linspace(-0.5, 0.5, rate // 4, dtype=np.float32))

    start = AudioStart.from_event(AudioStart(rate=rate, width=width, channels=channels).event())
    assert (start.rate, start.width, start.channels) == (rate, width, channels)

    chunk = AudioChunk(rate=rate, width=width, channels=channels, audio=pcm.tobytes())
    parsed = AudioChunk.from_event(chunk.event())
    assert (parsed.rate, parsed.width, parsed.channels) == (rate, width, channels)
    assert parsed.audio == pcm.tobytes()

    assert isinstance(AudioStop.from_event(AudioStop().event()), AudioStop)


def test_empty_audio_is_skipped_not_sent():
    # The handler returns early on an empty waveform; emulate that branch.
    audio = server.synthesize("")
    assert audio.size == 0
