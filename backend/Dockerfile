FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --root-user-action=ignore -r requirements.txt

# The speech model is downloaded once, here, at a fixed revision. The app runs with
# HF_HUB_OFFLINE=1, so it never goes online for a model (DECISIONS.md, entry 28).
ARG WHISPER_MODEL=Systran/faster-whisper-base
ARG WHISPER_REVISION=ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66
RUN python -c "import sys; from huggingface_hub import snapshot_download; snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3])" \
        "$WHISPER_MODEL" "$WHISPER_REVISION" /opt/whisper/base \
    && rm -rf /opt/whisper/base/.cache /root/.cache
ENV HF_HUB_OFFLINE=1

COPY . .

RUN useradd --create-home --uid 10001 moments
USER moments

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
