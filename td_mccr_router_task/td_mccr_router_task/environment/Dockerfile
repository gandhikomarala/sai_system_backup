# Base Image Justification: Official Python 3.13 slim Bookworm image is required
# for a pure-Python time-dependent routing implementation. Pinning the digest
# guarantees reproducible builds. tmux and asciinema support Terminal-Bench capture.
FROM python:3.13-slim-bookworm@sha256:9d7f287598e1a5a978c015ee176d8216435aaf335ed69ac3c38dd1bbb10e8d64

LABEL org.opencontainers.image.source="https://example.com/terminus3/task" \
      org.opencontainers.image.revision="0000000" \
      org.opencontainers.image.created="2026-01-01T00:00:00Z"

RUN apt-get update \
    && apt-get install -y --no-install-recommends tmux asciinema \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir numpy==2.2.2 pytest==8.4.1 pytest-json-ctrf==0.3.5

RUN mkdir -p /app && touch /app/td_mccr.py
WORKDIR /app
