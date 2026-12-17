# syntax=docker/dockerfile:1
# Multi-stage so build-only files never reach the runtime layer.
FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
# torch/torchaudio come from the CPU-only wheel index: the default PyPI wheels
# drag in ~2 GB of CUDA libraries this CPU-only server never touches.
# Pinned: torch 2.16 dropped torch.jit.script, which the model codec imports.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchaudio==2.11.0 \
 && pip install -r requirements.txt \
 && SP=/opt/venv/lib/python3.11/site-packages \
 && rm -rf "$SP"/torch/test "$SP"/torch/include "$SP"/torch/share/cmake \
           "$SP"/torch/lib/libjitbackend_test.so "$SP"/torch/lib/libtorchbind_test.so \
           "$SP"/torch/lib/libshm_windows \
 && find "$SP"/torch/bin -mindepth 1 ! -name torch_shm_manager -exec rm -rf {} + \
 && find "$SP" -type d \( -name tests -o -name test \) -prune -exec rm -rf {} + \
 && rm -rf "$SP"/pip "$SP"/pip-*.dist-info "$SP"/setuptools "$SP"/setuptools-*.dist-info \
           "$SP"/pkg_resources "$SP"/_distutils_hack "$SP"/distutils-precedence.pth \
 && find /opt/venv -name '__pycache__' -type d -prune -exec rm -rf {} + \
 && find /opt/venv -name '*.pyc' -delete

FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    HOME=/home/app \
    HF_HOME=/home/app/.cache/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1

# libsndfile is required to read the reference wav. ffmpeg is NOT used anywhere
# in the code path (reference audio is read with soundfile), so it is gone.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libsndfile1 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 1000 --create-home --shell /usr/sbin/nologin app \
 && mkdir -p /home/app/.cache/huggingface \
 && chown -R app:app /home/app

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=app:app wyoming_audio8/ ./wyoming_audio8/
COPY --chown=app:app run.sh .
RUN chmod 0755 run.sh

USER app
EXPOSE 10200
VOLUME ["/voices", "/home/app/.cache/huggingface"]

ENV MODEL_ID=Edge0/Audio8-TTS-Realistic-Air \
    URI=tcp://0.0.0.0:10200 \
    LANGUAGE=yue \
    VOICE_NAME=cantonese \
    REFERENCE_AUDIO=/voices/reference.wav \
    REFERENCE_TEXT="" \
    DEVICE=cpu \
    SEED=0

# The server downloads ~2.5 GB of weights on first start, so give it a long
# start period; afterwards a TCP connect to the Wyoming port is enough.
HEALTHCHECK --interval=30s --timeout=5s --start-period=600s --retries=3 \
    CMD python -c "import socket; socket.create_connection(('127.0.0.1', 10200), 3).close()" || exit 1

ENTRYPOINT ["./run.sh"]
