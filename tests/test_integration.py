"""Real model end-to-end (slow): download-free once the weights are cached.

Run with: pytest -m slow
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
import pytest

from wyoming_audio8 import __main__ as server

REFERENCE = Path(os.environ.get("REFERENCE_AUDIO", "/voices/reference.wav"))
REFERENCE_TEXT = "我今日去銀行攞錢。"

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def model():
    server.load_model()
    return server


def test_reference_audio_is_available():
    if not REFERENCE.is_file():
        pytest.skip(f"no reference voice at {REFERENCE}")


def test_synthesize_produces_audible_audio(model):
    if not REFERENCE.is_file():
        pytest.skip(f"no reference voice at {REFERENCE}")
    audio = model.synthesize("今日天氣幾好。", str(REFERENCE), REFERENCE_TEXT, seed=1234)
    assert audio.ndim == 1
    assert len(audio) / model._sample_rate > 0.5
    assert np.isfinite(audio).all()
    assert float(np.abs(audio).max()) > 0.01


def test_same_seed_gives_the_same_audio(model):
    if not REFERENCE.is_file():
        pytest.skip(f"no reference voice at {REFERENCE}")
    first = model.synthesize("銀行行長好忙。", str(REFERENCE), REFERENCE_TEXT, seed=1234)
    second = model.synthesize("銀行行長好忙。", str(REFERENCE), REFERENCE_TEXT, seed=1234)
    digest = lambda a: hashlib.sha256(a.tobytes()).hexdigest()  # noqa: E731
    assert digest(first) == digest(second)
