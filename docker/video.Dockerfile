# Image pour `npm run video` : Playwright (Chromium) + ffmpeg (montage image + voix en mp4).
# Construite automatiquement par bin/rdj quand RDJ_IMAGE=video ; PW_VERSION = version du paquet npm "playwright".
ARG PW_VERSION
FROM mcr.microsoft.com/playwright:v${PW_VERSION}-noble
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*
