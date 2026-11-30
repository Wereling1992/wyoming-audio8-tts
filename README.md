# wyoming-audio8-tts

[![GitHub](https://img.shields.io/badge/GitHub-Wereling1992%2Fwyoming--audio8--tts-blue?logo=github)](https://github.com/Wereling1992/wyoming-audio8-tts)
[![Docker Pulls](https://img.shields.io/docker/pulls/wereling1992/wyoming-audio8-tts)](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

Wyoming Protocol server for **[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)** — a compact 0.6B zero-shot TTS model.

Designed for easy integration with **Home Assistant**.

**Docker Hub:** [wereling1992/wyoming-audio8-tts](https://hub.docker.com/r/wereling1992/wyoming-audio8-tts)

## Features

- Zero-shot voice cloning (just put a reference `.wav`)
- Optimized for **Cantonese (yue)**
- **CPU-only** — no GPU required
- Wyoming Protocol compatible (works with Home Assistant out of the box)
- Simple single-voice design
- Automatic model download on first run

## Quick Start

### Docker (recommended)

```bash
docker run -d \
  --name wyoming-audio8 \
  -p 10200:10200 \
  -v ./voices:/voices \
  wereling1992/wyoming-audio8-tts:latest
```

First start downloads the model (~2.5 GB) into the volume. Later starts reuse it.

Put a clean Cantonese reference audio as `voices/reference.wav` (recommended 5–15 seconds).

### Docker Compose

```bash
git clone https://github.com/Wereling1992/wyoming-audio8-tts.git
cd wyoming-audio8-tts
docker compose up -d --build
```

### Add to Home Assistant

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Wyoming Protocol**
3. Enter:
   - Host: IP of the machine running the container
   - Port: `10200`
4. In **Settings → Voice assistants**, select the audio8 / cantonese voice

## Environment Variables

| Variable        | Default               | Description                                          |
|-----------------|-----------------------|------------------------------------------------------|
| LANGUAGE        | yue                   | Language code                                        |
| VOICE_NAME      | cantonese             | Voice name shown in HA                               |
| REFERENCE_AUDIO | /voices/reference.wav | Path to reference audio                              |
| REFERENCE_TEXT  | *(empty)*             | Exact transcript of the reference (improves quality) |
| DEVICE          | cpu                   | Fixed to CPU                                         |
| URI             | tcp://0.0.0.0:10200   | Wyoming server listen address                        |

## Notes

- This is a **CPU-only** build. Inference is relatively slow (several seconds per sentence depending on your CPU).
- For better cloning quality, provide both a clean reference audio **and** its exact transcript via `REFERENCE_TEXT`.
- Use a clean 5–15 second recording, single speaker, no background music/noise.

## License

- This project: Apache-2.0
- Underlying model: Apache-2.0

## Credits

- Model: [Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air) by Edge0
- Wyoming Protocol: [OHF-Voice/wyoming](https://github.com/OHF-Voice/wyoming)
