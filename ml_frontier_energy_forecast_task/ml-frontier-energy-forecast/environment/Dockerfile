FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:de572b33eae61a53675a87bbd02b5e365df7b6b2b06c9276124e965cec08c452

LABEL org.opencontainers.image.source="https://github.com/TTejaswar1234/ml-frontier-energy-forecast"
LABEL org.opencontainers.image.revision="main"
LABEL org.opencontainers.image.created="2026-08-06T00:00:00Z"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY setup.sh /setup.sh
RUN bash /setup.sh && rm /setup.sh

WORKDIR /app
