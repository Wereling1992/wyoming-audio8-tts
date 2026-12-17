#!/usr/bin/env python3
"""RTF / first-audio latency / peak RSS bench for the Audio8 Wyoming server.

Two modes, because a Wyoming server is a separate process:

    # in-process (native): loads the model here so threads and RSS are exact
    python scripts/bench_rtf.py --mode inproc --threads 1 --out bench_results/native_t1.json

    # remote (container): talks Wyoming to an already running server
    python scripts/bench_rtf.py --mode uri --uri tcp://127.0.0.1:10201 \
        --out bench_results/container.json --docker-container a8test

Metrics per sentence: wall time, audio duration, RTF (wall / audio), time to
first audio event. Peak RSS comes from this process (inproc) or from
``docker stats`` (uri + --docker-container), because the server runs elsewhere.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_SENTENCES = (
    "今日天氣幾好，我哋去飲茶。",
    "我今日去銀行攞錢。",
    "銀行行長好忙。",
    "唔該，幫我訂一張聽日三點嘅檯。",
    "呢個價錢太貴啦，可唔可以平啲？",
)


def read_sentences(path: str | None) -> list[str]:
    if not path:
        return list(DEFAULT_SENTENCES)
    lines = [line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def peak_rss_mb() -> float:
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(value / 1024 / 1024, 1) if sys.platform == "darwin" else round(value / 1024, 1)


def docker_rss_mb(container: str) -> float | None:
    try:
        out = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", container],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    # e.g. "1.532GiB / 7.653GiB"
    used = out.split("/")[0].strip()
    units = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "B": 1 / 1024 / 1024}
    for suffix, factor in units.items():
        if used.endswith(suffix):
            return round(float(used[: -len(suffix)]) * factor, 1)
    return None


def run_inproc(sentences: list[str], threads: int, args) -> list[dict]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import torch

    torch.set_num_threads(threads)
    from wyoming_audio8 import __main__ as server

    server.load_model(os.environ.get("MODEL_ID", "Edge0/Audio8-TTS-Realistic-Air"))
    server.prepare_reference(
        os.environ.get("REFERENCE_AUDIO", "/voices/reference.wav"),
        os.environ.get("REFERENCE_TEXT", ""),
    )
    seed = server.resolve_seed(os.environ.get("SEED", "0"))

    rows = []
    for index, sentence in enumerate(sentences, start=1):
        started = time.perf_counter()
        audio = server.synthesize(
            sentence,
            os.environ.get("REFERENCE_AUDIO"),
            os.environ.get("REFERENCE_TEXT") or None,
            seed=seed,
        )
        elapsed = time.perf_counter() - started
        duration = len(audio) / server._sample_rate
        rows.append(
            {
                "index": index,
                "sentence": sentence,
                "wall_sec": round(elapsed, 2),
                "audio_sec": round(duration, 2),
                "rtf": round(elapsed / duration, 2) if duration else None,
                "first_audio_sec": round(elapsed, 2),  # whole-file synthesis
                "sample_rate": server._sample_rate,
            }
        )
        print(f"[{index}] {elapsed:.1f}s / {duration:.1f}s rtf={rows[-1]['rtf']}", flush=True)
    return rows


async def _synthesize_remote(host: str, port: int, text: str) -> tuple[float, float, int]:
    from wyoming.audio import AudioChunk, AudioStart, AudioStop
    from wyoming.client import AsyncTcpClient
    from wyoming.tts import Synthesize

    first_audio = None
    samples = 0
    started = time.perf_counter()
    async with AsyncTcpClient(host, port) as client:
        await client.write_event(Synthesize(text=text).event())
        while True:
            event = await client.read_event()
            if event is None:
                break
            if AudioStart.is_type(event.type):
                first_audio = time.perf_counter() - started
            elif AudioChunk.is_type(event.type):
                samples += len(AudioChunk.from_event(event).audio) // 2
            elif AudioStop.is_type(event.type):
                break
    return first_audio or 0.0, time.perf_counter() - started, samples


def run_uri(sentences: list[str], args) -> list[dict]:
    parsed = urlparse(args.uri)
    host, port = parsed.hostname or "127.0.0.1", parsed.port or 10200
    rows = []
    for index, sentence in enumerate(sentences, start=1):
        first_audio, wall, samples = asyncio.run(_synthesize_remote(host, port, sentence))
        duration = samples / args.rate
        rows.append(
            {
                "index": index,
                "sentence": sentence,
                "wall_sec": round(wall, 2),
                "audio_sec": round(duration, 2),
                "rtf": round(wall / duration, 2) if duration else None,
                "first_audio_sec": round(first_audio, 2),
                "sample_rate": args.rate,
            }
        )
        rtf = rows[-1]["rtf"]
        print(
            f"[{index}] {wall:.1f}s / {duration:.1f}s rtf={rtf} first={first_audio:.1f}s",
            flush=True,
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("inproc", "uri"), default="inproc")
    parser.add_argument("--threads", type=int, default=2, help="inproc: torch threads")
    parser.add_argument("--uri", default="tcp://127.0.0.1:10200")
    parser.add_argument("--rate", type=int, default=44100, help="uri: audio sample rate")
    parser.add_argument("--sentences", default=None, help="text file, one sentence per line")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--docker-container", default=None, help="uri: read RSS from docker stats")
    parser.add_argument("--label", default="")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    sentences = read_sentences(args.sentences)
    if args.limit:
        sentences = sentences[: args.limit]

    rows = (
        run_inproc(sentences, args.threads, args)
        if args.mode == "inproc"
        else run_uri(sentences, args)
    )
    rtfs = [row["rtf"] for row in rows if row["rtf"]]
    firsts = [row["first_audio_sec"] for row in rows if row["first_audio_sec"]]
    rss = peak_rss_mb() if args.mode == "inproc" else None
    if args.mode == "uri" and args.docker_container:
        rss = docker_rss_mb(args.docker_container)

    payload = {
        "label": args.label or args.mode,
        "mode": args.mode,
        "threads": args.threads if args.mode == "inproc" else None,
        "uri": args.uri if args.mode == "uri" else None,
        "summary": {
            "sentences": len(rows),
            "mean_rtf": round(statistics.mean(rtfs), 2) if rtfs else None,
            "median_rtf": round(statistics.median(rtfs), 2) if rtfs else None,
            "max_rtf": round(max(rtfs), 2) if rtfs else None,
            "mean_first_audio_sec": round(statistics.mean(firsts), 2) if firsts else None,
            "mean_audio_sec": round(statistics.mean(row["audio_sec"] for row in rows), 2),
            "peak_rss_mb": rss,
            "rss_source": "process"
            if args.mode == "inproc"
            else f"docker stats {args.docker_container}",
        },
        "rows": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
