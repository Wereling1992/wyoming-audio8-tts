"""Argument / env parsing and the seed convention (0 or unset = random)."""

from __future__ import annotations

import pytest

from wyoming_audio8 import __main__ as server


def test_defaults_match_the_documented_env(monkeypatch):
    for name in (
        "URI",
        "MODEL_ID",
        "LANGUAGE",
        "VOICE_NAME",
        "REFERENCE_AUDIO",
        "REFERENCE_TEXT",
        "DEVICE",
        "SEED",
    ):
        monkeypatch.delenv(name, raising=False)
    args = server.build_parser().parse_args([])
    assert args.uri == "tcp://0.0.0.0:10200"
    assert args.model_id == "Edge0/Audio8-TTS-Realistic-Air"
    assert args.language == "yue"
    assert args.voice_name == "cantonese"
    assert args.reference_audio == "/voices/reference.wav"
    assert args.reference_text == ""
    assert args.device == "cpu"
    assert args.seed is None


def test_env_vars_are_read(monkeypatch):
    monkeypatch.setenv("URI", "tcp://0.0.0.0:10300")
    monkeypatch.setenv("LANGUAGE", "zh")
    monkeypatch.setenv("REFERENCE_TEXT", "我今日去銀行攞錢。")
    monkeypatch.setenv("SEED", "42")
    args = server.build_parser().parse_args([])
    assert args.uri == "tcp://0.0.0.0:10300"
    assert args.language == "zh"
    assert args.reference_text == "我今日去銀行攞錢。"
    assert args.seed == 42


def test_flags_override_env(monkeypatch):
    monkeypatch.setenv("URI", "tcp://0.0.0.0:10300")
    args = server.build_parser().parse_args(["--uri", "unix:///tmp/a8.sock", "--seed", "7"])
    assert args.uri == "unix:///tmp/a8.sock"
    assert args.seed == 7


@pytest.mark.parametrize(
    "raw,expected", [("0", None), ("", None), (None, None), ("-3", None), ("1", 1)]
)
def test_seed_zero_and_unset_mean_random(raw, expected):
    assert server.resolve_seed(raw) == expected


def test_bad_seed_is_a_usage_error(monkeypatch):
    with pytest.raises(SystemExit) as exit_info:
        server.build_parser().parse_args(["--seed", "abc"])
    assert exit_info.value.code == 2

    monkeypatch.setenv("SEED", "not-a-number")
    with pytest.raises(SystemExit):
        server.build_parser().parse_args([])


def test_version_flag(capsys):
    version = __import__("wyoming_audio8").__version__
    with pytest.raises(SystemExit) as exit_info:
        server.build_parser().parse_args(["--version"])
    assert exit_info.value.code == 0
    assert version in capsys.readouterr().out
