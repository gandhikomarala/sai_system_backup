FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    make \
    git \
    cjson \
    libcjson-dev \
    python3 \
    python3-pip \
    python3-pytest \
    python3-jsonschema \
    tmux \
    asciinema \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app /app

RUN cd /app && make clean || true && make || true
