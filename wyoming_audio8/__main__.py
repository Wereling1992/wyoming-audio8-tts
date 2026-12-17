#!/usr/bin/env python3
"""Wyoming protocol server for Audio8-TTS-Realistic-Air (CPU, simple version)."""

import argparse
import asyncio
import logging
import os
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoProcessor
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.event import Event
from wyoming.info import Attribution, Describe, Info, TtsProgram, TtsVoice
from wyoming.server import AsyncEventHandler, AsyncServer
from wyoming.tts import Synthesize

from . import __version__

_LOGGER = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Model loader (singleton)
# ---------------------------------------------------------------------------

_model = None
_processor = None
_sample_rate = 44100
# Codec-encoded reference voice, computed once per process (see prepare_reference).
_reference_codes = None


def load_model(model_id: str = "Edge0/Audio8-TTS-Realistic-Air", device: str = "cpu"):
    global _model, _processor, _sample_rate

    if _model is not None:
        return

    _LOGGER.info("Loading model %s on %s ...", model_id, device)
    dtype = torch.float32  # CPU only

    _processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
    _model = (
        AutoModel.from_pretrained(
            model_id,
            trust_remote_code=True,
            torch_dtype=dtype,
        )
        .eval()
        .to(device)
    )

    _sample_rate = getattr(_model.config, "codec_sample_rate", 44100)
    _LOGGER.info("Model loaded. Sample rate = %d", _sample_rate)


def resolve_seed(raw) -> int | None:
    """0, empty, None or negative means "random"; a positive int is fixed."""
    if raw is None or raw == "":
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"seed must be an integer, got {raw!r}") from exc
    return value if value > 0 else None


def seed_arg(raw: str) -> int | None:
    """argparse wrapper so a bad --seed/SEED is a usage error, not a traceback."""
    try:
        return resolve_seed(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def apply_seed(seed: int | None) -> None:
    """Seed torch sampling; None means leave the RNG alone (random each call)."""
    if seed is not None:
        torch.manual_seed(seed)


def prepare_reference(reference_audio: str | None, reference_text: str | None):
    """Encode the reference voice once and cache its codec codes.

    ``generate()`` re-runs the codec encoder on the reference audio for every
    request when it is handed raw samples. Encoding it once here removes that
    per-request cost (~0.9 s on an M1 for a 3.4 s reference).
    """
    global _reference_codes

    if not reference_audio:
        return
    if not Path(reference_audio).is_file():
        _LOGGER.warning("Reference audio not found: %s (running without cloning)", reference_audio)
        return
    if not reference_text:
        _LOGGER.warning(
            "REFERENCE_TEXT is empty; the model refuses a reference without its transcript. "
            "Running without cloning. Set REFERENCE_TEXT to the exact words in %s.",
            reference_audio,
        )
        return

    if not hasattr(_processor, "_load_audio"):
        _LOGGER.warning("Processor has no _load_audio; encoding the reference per request")
        return

    audio = _processor._load_audio(reference_audio, None)
    codes, _lengths = _model.encode_audio(audio.unsqueeze(0), torch.tensor([audio.numel()]))
    _reference_codes = codes[0].detach()
    _LOGGER.info(
        "Reference voice cached: %s (%d codebooks x %d frames)",
        reference_audio,
        _reference_codes.shape[0],
        _reference_codes.shape[1],
    )


def synthesize(
    text: str,
    reference_audio: str | None = None,
    reference_text: str | None = None,
    device: str = "cpu",
    seed: int | None = None,
) -> np.ndarray:
    """Generate waveform (float32 mono)."""
    global _model, _processor, _sample_rate

    if not text or not text.strip():
        return np.zeros(0, dtype=np.float32)

    kwargs = {
        "text": [text.strip()],
        "return_tensors": "pt",
    }

    if _reference_codes is not None:
        kwargs["reference_codes"] = [_reference_codes]
        kwargs["reference_text"] = [reference_text or ""]
    elif reference_audio and Path(reference_audio).is_file():
        kwargs["reference_audio"] = [reference_audio]
        if reference_text:
            kwargs["reference_text"] = [reference_text]
        _LOGGER.debug("Using reference voice (uncached): %s", reference_audio)
    else:
        _LOGGER.debug("Generating without reference voice")

    inputs = _processor(**kwargs)
    inputs = {k: v.to(device) for k, v in inputs.items()}

    apply_seed(seed)
    with torch.inference_mode():
        output = _model.generate(
            **inputs,
            max_new_tokens=2048,
            temperature=0.8,
            top_p=0.95,
            top_k=50,
            do_sample=True,
            return_dict_in_generate=True,
        )
        waveforms, waveform_lengths = _model.decode_audio(output.codes)

    audio = waveforms[0, : int(waveform_lengths[0])].float().cpu().numpy()
    return audio


# ---------------------------------------------------------------------------
# Audio helpers (kept pure so they can be unit-tested without the model)
# ---------------------------------------------------------------------------


def to_pcm16(audio: np.ndarray) -> np.ndarray:
    """float32 [-1, 1] -> little-endian int16 samples."""
    return (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")


def iter_chunks(audio: np.ndarray, chunk_samples: int) -> Iterator[np.ndarray]:
    """Yield fixed-size slices of *audio*; the last one may be short."""
    if chunk_samples < 1:
        raise ValueError("chunk_samples must be >= 1")
    for start in range(0, len(audio), chunk_samples):
        yield audio[start : start + chunk_samples]


# ---------------------------------------------------------------------------
# Event handler
# ---------------------------------------------------------------------------


class Audio8EventHandler(AsyncEventHandler):
    def __init__(
        self,
        wyoming_info: Info,
        cli_args: argparse.Namespace,
        *args,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.wyoming_info_event = wyoming_info.event()
        self.cli_args = cli_args

    async def handle_event(self, event: Event) -> bool:
        if Describe.is_type(event.type):
            await self.write_event(self.wyoming_info_event)
            _LOGGER.debug("Sent info")
            return True

        if Synthesize.is_type(event.type):
            synth_event = Synthesize.from_event(event)
            text = synth_event.text
            _LOGGER.info("Synthesize: %s", text[:80] + ("..." if len(text) > 80 else ""))

            try:
                # Run blocking inference in executor
                loop = asyncio.get_running_loop()
                audio = await loop.run_in_executor(
                    None,
                    lambda: synthesize(
                        text=text,
                        reference_audio=self.cli_args.reference_audio,
                        reference_text=self.cli_args.reference_text or None,
                        device=self.cli_args.device,
                        seed=self.cli_args.seed,
                    ),
                )

                if audio is None or len(audio) == 0:
                    _LOGGER.warning("Empty audio generated")
                    return True

                audio_int16 = to_pcm16(audio)
                rate = _sample_rate
                width = 2  # 16-bit
                channels = 1

                await self.write_event(
                    AudioStart(rate=rate, width=width, channels=channels).event()
                )

                for chunk in iter_chunks(audio_int16, rate // 4):  # ~250 ms
                    await self.write_event(
                        AudioChunk(
                            rate=rate,
                            width=width,
                            channels=channels,
                            audio=chunk.tobytes(),
                        ).event()
                    )

                await self.write_event(AudioStop().event())
                _LOGGER.info("Sent %d samples (%.1f s)", len(audio_int16), len(audio_int16) / rate)

            except Exception as e:
                _LOGGER.exception("Synthesis failed: %s", e)

            return True

        return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--uri",
        default=os.environ.get("URI", "tcp://0.0.0.0:10200"),
        help="unix:// or tcp:// (env: URI)",
    )
    parser.add_argument(
        "--model-id",
        default=os.environ.get("MODEL_ID", "Edge0/Audio8-TTS-Realistic-Air"),
        help="Hugging Face model id (env: MODEL_ID)",
    )
    parser.add_argument(
        "--language",
        default=os.environ.get("LANGUAGE", "yue"),
        help="Language code, yue = Cantonese (env: LANGUAGE)",
    )
    parser.add_argument(
        "--voice-name",
        default=os.environ.get("VOICE_NAME", "cantonese"),
        help="Voice name shown in HA (env: VOICE_NAME)",
    )
    parser.add_argument(
        "--reference-audio",
        default=os.environ.get("REFERENCE_AUDIO", "/voices/reference.wav"),
        help="Reference voice wav for cloning (env: REFERENCE_AUDIO)",
    )
    parser.add_argument(
        "--reference-text",
        default=os.environ.get("REFERENCE_TEXT", ""),
        help="Exact transcript of the reference audio (env: REFERENCE_TEXT)",
    )
    parser.add_argument(
        "--device",
        default=os.environ.get("DEVICE", "cpu"),
        help="Torch device, CPU only build (env: DEVICE)",
    )
    parser.add_argument(
        "--seed",
        type=seed_arg,
        default=os.environ.get("SEED", "0"),
        help="0/unset = random each request; positive = reproducible audio (env: SEED)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--debug", action="store_true")
    return parser


async def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    _LOGGER.info("Audio8 Wyoming TTS %s", __version__)

    # Pre-load model
    load_model(args.model_id, args.device)
    prepare_reference(args.reference_audio, args.reference_text)

    # Build Wyoming info
    voice = TtsVoice(
        name=args.voice_name,
        description=f"Audio8-TTS-Realistic-Air ({args.language})",
        attribution=Attribution(
            name="Edge0",
            url="https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air",
        ),
        installed=True,
        version=__version__,
        languages=[args.language],
    )

    wyoming_info = Info(
        tts=[
            TtsProgram(
                name="audio8",
                description="Audio8-TTS-Realistic-Air (CPU)",
                attribution=Attribution(
                    name="Edge0",
                    url="https://github.com/Edge0-AI/Audio8_TTS",
                ),
                installed=True,
                version=__version__,
                voices=[voice],
            )
        ]
    )

    server = AsyncServer.from_uri(args.uri)
    _LOGGER.info("Ready on %s", args.uri)

    await server.run(lambda reader, writer: Audio8EventHandler(wyoming_info, args, reader, writer))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
