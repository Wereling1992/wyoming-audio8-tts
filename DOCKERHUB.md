# wyoming-audio8-tts

Local text to speech for Home Assistant, powered by the compact 0.6B **[Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air)** model with zero-shot voice cloning and tuned for Cantonese. It speaks the Wyoming protocol on CPU only, so Home Assistant treats it as a local TTS provider.

Source, issues, and documentation: [github.com/Wereling1992/wyoming-audio8-tts](https://github.com/Wereling1992/wyoming-audio8-tts)

- **Data source:** model weights from [Edge0/Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air) on Hugging Face, downloaded on first start (~2.5 GB) into the cache volume
- **Runs with:** Home Assistant's built-in [Wyoming Protocol](https://www.home-assistant.io/integrations/wyoming/) integration, no HACS needed

## Features

- **Voice cloning:** zero-shot voice cloning from a clean reference `.wav` plus its exact transcript in `REFERENCE_TEXT`.
- **Cantonese:** optimized for Cantonese (`yue`).
- **CPU only:** no GPU required; uses CPU-only PyTorch wheels.
- **Home Assistant ready:** speaks the Wyoming Protocol, so Home Assistant's built-in integration finds it out of the box.
- **One voice:** simple single-voice design; the name shown in Home Assistant is set by `VOICE_NAME` (default `cantonese`).
- **Automatic model download:** first start downloads the model (~2.5 GB) into the cache volume; later starts reuse it.
- **Reproducible output:** a positive `SEED` fixes the random seed, so the same text gives the same audio on the same machine and torch version.
- **Cached reference voice:** the reference recording is encoded once at startup, saving about 0.9 s of compute per sentence.
- **Small, hardened image:** about 200 MB compressed (linux/arm64) / 236 MB (linux/amd64); runs as non-root `app` (uid 1000), ships a `HEALTHCHECK`, and is runtime-only (no `pip` or `setuptools` inside).

## Installation

### Docker (Recommended)

1. Make sure Docker is installed and running on the machine that will host the TTS server.
2. Put a clean Cantonese reference recording at `voices/reference.wav` (recommended 5–15 seconds, single speaker, no background music or noise) and start the container with its exact transcript:

   ```bash
   docker run -d \
     --name wyoming-audio8 \
     -p 10200:10200 \
     --restart unless-stopped \
     -v ./voices:/voices \
     -v a8-hf:/home/app/.cache/huggingface \
     -e REFERENCE_TEXT="<exact transcript of voices/reference.wav>" \
     wereling1992/wyoming-audio8-tts:latest
   ```

3. Open Home Assistant and go to **Settings → Devices & Services**.
4. Click **Add Integration** and search for **Wyoming Protocol**.
5. Enter the LAN IP address of the Docker machine and port `10200`.
6. Go to **Settings → Voice Assistants → Text-to-Speech** and pick program `audio8` with voice `cantonese`.

First start downloads the model (~2.5 GB) into the cache volume at `/home/app/.cache/huggingface`. Later starts reuse it; keep the volume mounted, otherwise a recreated container downloads the model again.

The reference recording is encoded once at startup. If you replace `voices/reference.wav` or change `REFERENCE_TEXT`, restart the container. Without both files the server logs a warning and runs without cloning.

The container runs as non-root user `app` (uid 1000). Its built-in `HEALTHCHECK` connects to TCP port 10200 every 30 s (5 s timeout, 3 retries) after a 600 s start period; it only checks that the port accepts connections, not that synthesis succeeds. The image is runtime-only: `pip` and `setuptools` are removed, so installing extra packages or compiling extensions inside the container is not supported.

### Docker Compose

`docker-compose.yml` in the repository is a ready-to-use example that builds the image locally (`docker compose up -d --build`). The example below uses the published image:

```yaml
services:
  wyoming-audio8:
    image: wereling1992/wyoming-audio8-tts:latest
    container_name: wyoming-audio8
    restart: unless-stopped
    ports:
      - "10200:10200"
    volumes:
      - ./voices:/voices
      - huggingface_cache:/home/app/.cache/huggingface
    environment:
      - MODEL_ID=Edge0/Audio8-TTS-Realistic-Air
      - LANGUAGE=yue
      - VOICE_NAME=cantonese
      - REFERENCE_AUDIO=/voices/reference.wav
      # Exact transcript of voices/reference.wav; required for cloning
      - REFERENCE_TEXT=
      - DEVICE=cpu
      - URI=tcp://0.0.0.0:10200
      # 0 = random each request; positive = fixed seed
      - SEED=0

volumes:
  huggingface_cache:
```

Run it with `docker compose up -d`, edit `REFERENCE_TEXT` in the compose file before starting to enable cloning, then follow steps 3–6 above to add it to Home Assistant.

### Tags

| Tag | Meaning |
|---|---|
| `latest` | Current stable; today points at `0.1.2` |
| `0.1.2` | Current release |
| `0.1.1` | Previous release |

Images are published for `linux/amd64` and `linux/arm64`.

## Configuration

All settings are environment variables, so no configuration file is needed.

| Variable | Default | Description |
|---|---|---|
| `MODEL_ID` | `Edge0/Audio8-TTS-Realistic-Air` | Hugging Face model id |
| `LANGUAGE` | `yue` | Language code (`yue` = Cantonese) |
| `VOICE_NAME` | `cantonese` | Voice name shown in Home Assistant |
| `REFERENCE_AUDIO` | `/voices/reference.wav` | Path to the reference recording |
| `REFERENCE_TEXT` | (empty) | Exact transcript of the reference recording. Required for cloning; if empty (or `REFERENCE_AUDIO` is missing), the server logs a warning and runs without cloning. |
| `DEVICE` | `cpu` | Torch device; CPU-only build, leave as-is |
| `URI` | `tcp://0.0.0.0:10200` | Wyoming server listen address (`tcp://` or `unix://`) |
| `SEED` | `0` | `0`, empty or negative = random each request; positive integer = fixed seed for reproducible audio on the same machine and torch version |

The same settings are available as CLI flags (`--uri`, `--model-id`, `--language`, `--voice-name`, `--reference-audio`, `--reference-text`, `--device`, `--seed`). `--version` prints the current version (`0.1.2`) and exits; `--debug` enables verbose logging. A non-integer `--seed` or `SEED` is rejected at startup.

## Voices and Audio

- **Single voice:** the server exposes one voice, shown as `cantonese` by default (`VOICE_NAME`) under program `audio8`, with language `yue` (`LANGUAGE`).
- **Voice cloning:** zero-shot cloning needs a clean 5–15 second recording at `voices/reference.wav` (single speaker, no background music or noise) and its exact transcript in `REFERENCE_TEXT`. Without both, the server logs a warning and runs without cloning.
- **Reference cache:** the reference recording is encoded once at server startup and cached; changing `voices/reference.wav` or `REFERENCE_TEXT` requires a container restart. On an M1 this saves about 0.85–0.98 s per sentence (8–9%).
- **Audio format:** 44.1 kHz (from the model configuration), mono, 16-bit PCM in chunks of about 250 ms. The full sentence is synthesized before audio starts, so first-audio latency equals synthesis time.
- **Speed:** measured on an Apple M1 with Cantonese sentences, mean RTF is about 4.9 natively (4.65–4.95 across 1–8 threads; 4.93 on an independent re-run) and about 19 in Docker (18.6 on 0.1.1; 18.93 on the 0.1.2 rebuild; 19.6 on an independent re-run). RTF means compute seconds per second of audio. A ~3-second utterance takes about 14 s natively and about 60–80 s in the container; first-audio latency is about 14–22 s natively and about 60–80 s in the container, depending on warm-up. Adding CPU threads does not help; the bottleneck is sequence length and memory bandwidth. The container is ~4× slower than native, typical of Docker Desktop's Linux VM, not a pipeline bug.
- **Memory:** peak RSS is about 5.2–5.4 GB across runs (5379 MB measured on the 0.1.2 rebuild; 4.7 GB on an independent re-run). Use a machine with at least 8 GB RAM; a 4 GB machine is likely to run out of memory.
- **Seed:** `SEED=0` (the default; empty or negative behaves the same) gives random audio on each request; a positive integer fixes the seed (`SEED=1234` / `--seed 1234`), giving the same audio for the same text on the same machine and torch version. Cross-machine or cross-version byte-identical output is not guaranteed. Non-integer values are rejected at startup.

## Automation Example

Announce the time every morning at 8:00 (replace the entity IDs with your own):

```yaml
automation:
  - alias: "Morning announcement"
    trigger:
      - platform: time
        at: "08:00:00"
    action:
      - service: tts.speak
        target:
          entity_id: tts.audio8
        data:
          media_player_entity_id: media_player.living_room
          message: "早晨，而家係八點鐘。"
```

## Troubleshooting

- **Home Assistant cannot reach the server:** use the Docker host's LAN IP, not `localhost`. Inside Home Assistant, `localhost` means Home Assistant itself, not the container host.
- **No `audio8` program in Text-to-Speech:** wait for the first ~2.5 GB model download to finish (`docker logs -f wyoming-audio8`), then reload the Wyoming integration and voice assistants; a Home Assistant restart also works.
- **Cloning is not applied:** check the logs for `Reference audio not found` or `REFERENCE_TEXT is empty`. Both `voices/reference.wav` and `REFERENCE_TEXT` are required; without them the server logs a warning and runs without cloning.
- **Replaced the reference recording but the voice is unchanged:** the reference is encoded once at startup; restart the container after changing `voices/reference.wav` or `REFERENCE_TEXT`.
- **Model downloads again on every container recreate:** mount a volume at `/home/app/.cache/huggingface`, as in the Docker command above.
- **First reply is very slow:** this is a CPU-only 0.6B model. Measured RTF is about 4.9 natively and about 19 in Docker; adding CPU threads does not help. A ~3-second sentence takes about 14 s natively and 60–80 s in the container.
- **Container is killed or runs out of memory:** peak RSS is about 5.2–5.4 GB; use a machine with at least 8 GB RAM.
- **Container stays `starting` on first launch:** the first start downloads ~2.5 GB and the health check allows a 600 s start period; watch progress with `docker logs -f wyoming-audio8`.
- **Container becomes unhealthy:** the health check only tests that TCP port 10200 accepts connections; check the logs and the port mapping (`-p 10200:10200`).
- **Cannot `pip install` or compile extensions inside the container:** the image is runtime-only (`pip` and `setuptools` removed); install extra tools on the host or build a derived image.
- **Same seed gives different audio:** `SEED` only guarantees the same output on the same machine and torch version; cross-machine or cross-version output can differ.
- **Poor cloning quality:** use a clean 5–15 second recording of a single speaker with no background music or noise, and provide its exact transcript.
- **Check the logs and health:** `docker logs -f wyoming-audio8`; `docker inspect --format '{{.State.Health.Status}}' wyoming-audio8`.

## Building from Source

Python 3.11 is required. The model (~2.5 GB) is downloaded from Hugging Face on first start into the Hugging Face cache (`HF_HOME`; `/home/app/.cache/huggingface` in Docker).

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m wyoming_audio8 \
  --uri tcp://0.0.0.0:10200 \
  --reference-audio /path/to/reference.wav \
  --reference-text "逐字稿"
```

On Linux, install the CPU-only PyTorch wheels first so pip does not pull CUDA libraries:

```bash
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.0
```

Build the Docker image yourself:

```bash
docker build -t wereling1992/wyoming-audio8-tts:latest .
```

Multi-architecture build:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t wereling1992/wyoming-audio8-tts:latest --push .
```

## Development

The same checks run in CI on every push and pull request:

```bash
pip install -e ".[dev]" -r requirements.txt
ruff format --check .
ruff check .
pytest -q -m "not slow"
```

The repository has 24 tests: 21 fast tests run without the model, and 3 slow integration tests need the real model and a reference recording:

```bash
REFERENCE_AUDIO=/path/to/reference.wav REFERENCE_TEXT="逐字稿" pytest -q -m slow
```

Images are published for `linux/amd64` and `linux/arm64`. The repository also ships `DOCKERHUB.md`, the copy used on Docker Hub.

## License

- This project: Apache-2.0. See [LICENSE](https://github.com/Wereling1992/wyoming-audio8-tts/blob/main/LICENSE).
- Underlying model: Apache-2.0.

## Credits

- Model: [Audio8-TTS-Realistic-Air](https://huggingface.co/Edge0/Audio8-TTS-Realistic-Air) by Edge0
- Wyoming Protocol: [OHF-Voice/wyoming](https://github.com/OHF-Voice/wyoming)

This page mirrors the GitHub README: [Wereling1992/wyoming-audio8-tts](https://github.com/Wereling1992/wyoming-audio8-tts#readme).
