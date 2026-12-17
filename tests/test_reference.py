"""Reference-voice loading: missing file, missing transcript, cached codes."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import torch

from wyoming_audio8 import __main__ as server


class _FakeModel:
    def __init__(self):
        self.called = 0

    def encode_audio(self, audio, lengths):
        self.called += 1
        return torch.zeros((1, 10, 3), dtype=torch.long), torch.tensor([3])

    def generate(self, **kwargs):
        self.called += 1
        return SimpleNamespace(codes=torch.zeros((1, 10, 3), dtype=torch.long))

    def decode_audio(self, codes):
        return torch.zeros((1, 4), dtype=torch.float32), torch.tensor([4])


class _FakeProcessor:
    def __init__(self):
        self.kwargs = None

    def _load_audio(self, path, sampling_rate):
        return torch.zeros(44100, dtype=torch.float32)

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return {"dummy": torch.zeros(1, dtype=torch.float32)}


@pytest.fixture(autouse=True)
def _reset_globals(monkeypatch):
    monkeypatch.setattr(server, "_reference_codes", None)
    monkeypatch.setattr(server, "_processor", _FakeProcessor())
    monkeypatch.setattr(server, "_model", _FakeModel())
    yield


def test_missing_reference_is_not_an_error(tmp_path, caplog):
    server.prepare_reference(str(tmp_path / "nope.wav"), "text")
    assert server._reference_codes is None
    assert "not found" in caplog.text


def test_empty_reference_text_is_not_an_error(tmp_path, caplog):
    wav = tmp_path / "ref.wav"
    wav.write_bytes(b"RIFF")
    server.prepare_reference(str(wav), "")
    assert server._reference_codes is None
    assert "REFERENCE_TEXT is empty" in caplog.text


def test_reference_is_encoded_once_at_startup(tmp_path):
    wav = tmp_path / "ref.wav"
    wav.write_bytes(b"RIFF")
    server.prepare_reference(str(wav), "我今日去銀行攞錢。")
    assert server._reference_codes is not None
    assert server._model.called == 1  # one codec encode, at startup


def test_synthesize_reuses_codes_instead_of_the_audio_file(tmp_path):
    wav = tmp_path / "ref.wav"
    wav.write_bytes(b"RIFF")
    server.prepare_reference(str(wav), "我今日去銀行攞錢。")

    server.synthesize("銀行行長好忙。", str(wav), "我今日去銀行攞錢。")

    kwargs = server._processor.kwargs
    assert "reference_codes" in kwargs
    assert "reference_audio" not in kwargs
    assert kwargs["reference_text"] == ["我今日去銀行攞錢。"]


def test_synthesize_falls_back_to_audio_when_cache_is_empty(tmp_path):
    wav = tmp_path / "ref.wav"
    wav.write_bytes(b"RIFF")
    server.synthesize("銀行行長好忙。", str(wav), "我今日去銀行攞錢。")
    assert "reference_audio" in server._processor.kwargs


def test_no_reference_means_no_codes():
    server.prepare_reference(None, None)
    assert server._reference_codes is None
