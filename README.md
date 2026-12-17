# wyoming-audio8-tts

[![GitHub](https://img.shields.io/badge/GitHub-Wereling1992%2Fwyoming--audio8--tts-blue?logo=github)](https://github.com/Wereling1992/wyoming-audio8-tts)
[![Docker Pulls](https://img.shields.io/docker/pulls/wereling1992/wyoming-audio8-tts)](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

Wyoming Protocol server for **[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)** — a compact 0.6B zero-shot TTS model.

Designed for easy integration with **Home Assistant**.

**Docker Hub:** [wereling1992/wyoming-audio8-tts](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)

Documentation is also available in [繁體中文](README.zh-HK.md).

## Features

- Zero-shot voice cloning (put a clean reference `.wav` and set `REFERENCE_TEXT` to its exact transcript)
- Optimized for **Cantonese (yue)**
- **CPU-only** — no GPU required
- Wyoming Protocol compatible (works with Home Assistant out of the box)
- Simple single-voice design
- Automatic model download on first run
- Reproducible output with SEED (a positive integer fixes the random seed)
- Slim, non-root image with a built-in HEALTHCHECK (~200 MB compressed on arm64, ~236 MB on amd64)

## Quick Start

### Docker (recommended)

```bash
docker run -d \
  --name wyoming-audio8 \
  -p 10200:10200 \
  -v ./voices:/voices \
  -v a8-hf:/home/app/.cache/huggingface \
  -e REFERENCE_TEXT="<exact transcript of voices/reference.wav>" \
  wereling1992/wyoming-audio8-tts:latest
```

First start downloads the model (~2.5 GB) into the cache volume at `/home/app/.cache/huggingface`. Later starts reuse it; keep the volume mounted, otherwise a recreated container downloads it again.

Put a clean Cantonese reference audio as `voices/reference.wav` (recommended 5–15 seconds) and set `REFERENCE_TEXT` to its exact transcript. The reference is encoded once at startup; if you replace the file or change `REFERENCE_TEXT`, restart the container.

### Docker Compose

```bash
git clone https://github.com/Wereling1992/wyoming-audio8-tts.git
cd wyoming-audio8-tts
docker compose up -d --build
```

The compose file builds the image locally, mounts `./voices` and a named `huggingface_cache` volume at `/home/app/.cache/huggingface`, and sets `SEED=0`. Edit `REFERENCE_TEXT` in `docker-compose.yml` before starting to enable cloning.

### Add to Home Assistant

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Wyoming Protocol**
3. Enter:
   - Host: IP of the machine running the container
   - Port: `10200`
4. In **Settings → Voice assistants**, select the audio8 / cantonese voice

## Environment Variables

| Variable        | Default                       | Description                                          |
|-----------------|-------------------------------|------------------------------------------------------|
| MODEL_ID        | Edge0/Audio8-TTS-Realistic-Air | Hugging Face model id                               |
| LANGUAGE        | yue                           | Language code (`yue` = Cantonese)                    |
| VOICE_NAME      | cantonese                     | Voice name shown in HA                               |
| REFERENCE_AUDIO | /voices/reference.wav         | Path to reference audio                              |
| REFERENCE_TEXT  | *(empty)*                     | Exact transcript of the reference audio. Required for cloning; if empty, the server logs a warning and runs without cloning |
| DEVICE          | cpu                           | Fixed to CPU                                         |
| URI             | tcp://0.0.0.0:10200           | Wyoming server listen address                        |
| SEED            | 0                             | 0, empty or negative = random each request; positive integer = fixed seed (same machine and torch version) |

The same settings are available as CLI flags (`--uri`, `--model-id`, `--language`, `--voice-name`, `--reference-audio`, `--reference-text`, `--device`, `--seed`). `--version` prints the current version (`0.1.2`) and exits; `--debug` enables verbose logging. `--seed` follows the same rules as `SEED`; a non-integer value is rejected at startup.

## Notes

- **CPU-only and slow:** measured on an Apple M1 with Cantonese sentences, mean RTF is about 4.9 natively (4.65–4.95 across 1–8 threads; 4.93 on an independent re-run) and about 19 inside Docker (18.6 on 0.1.1; 18.93 on the 0.1.2 rebuild; 19.6 on an independent re-run). RTF means compute seconds per second of audio. A ~3-second utterance takes about 14 s natively and about 60–80 s in the container. First-audio latency is about 14–22 s natively and about 60–80 s in the container, depending on warm-up. Adding CPU threads does not help; the bottleneck is sequence length and memory bandwidth. The container is ~4× slower than native, typical of Docker Desktop's Linux VM, not a pipeline bug.
- **Memory:** peak RSS is about 5.2–5.4 GB across runs (5379 MB measured on the 0.1.2 rebuild; 4.7 GB on an independent re-run). Use a machine with at least 8 GB RAM; a 4 GB machine is likely to run out of memory.
- **Cloning needs both:** provide a clean reference audio **and** its exact transcript via `REFERENCE_TEXT`. If `REFERENCE_TEXT` is empty (or `REFERENCE_AUDIO` is missing), the server logs a warning and runs without cloning.
- Use a clean 5–15 second recording, single speaker, no background music/noise.
- **Reference cache:** the reference audio is encoded once at server startup. After replacing `voices/reference.wav` or changing `REFERENCE_TEXT`, restart the container.
- **Seed:** `SEED=0` (default; empty or negative behaves the same) gives random audio each request; a positive integer fixes the seed (`SEED=1234` / `--seed 1234`), giving the same audio for the same text on the same machine and torch version. Cross-machine or cross-version byte-identical output is not guaranteed. Non-integer values are rejected at startup.
- **Version:** `0.1.2`, reported by `--version` and in the Wyoming `Info` response.
- **Container:** runtime runs as non-root user `app` (uid 1000); model cache is `/home/app/.cache/huggingface`. Built-in `HEALTHCHECK` connects to TCP port 10200 every 30 s (5 s timeout, 3 retries) after a 600 s start period; it only checks that the port accepts connections, not that synthesis succeeds. Compressed image is ~200 MB (linux/arm64) / ~236 MB (linux/amd64), measured with `docker save | gzip -6`. The image is runtime-only: pip and setuptools are removed, so installing extra packages or compiling extensions inside the container is not supported.

## License

- This project: Apache-2.0
- Underlying model: Apache-2.0

## Credits

- Model: [Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air) by Edge0
- Wyoming Protocol: [OHF-Voice/wyoming](https://github.com/OHF-Voice/wyoming)
