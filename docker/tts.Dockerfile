# Image pour `npm run tts` avec Piper (synthèse vocale locale), faster-whisper (repérage des mots dans un
# audio d'un seul tenant, scripts/align.py) et ffmpeg (encodage mp3).
# Construite automatiquement par bin/rdj quand RDJ_IMAGE=tts.
FROM node:22-bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip python3-venv ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/piper \
 && /opt/piper/bin/pip install --no-cache-dir piper-tts faster-whisper num2words
ENV PATH="/opt/piper/bin:${PATH}"
