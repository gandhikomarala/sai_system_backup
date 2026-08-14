FROM ubuntu:24.04

LABEL org.opencontainers.image.title="task_cmake" \
      org.opencontainers.image.description="Terminus 3 benchmark task" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.authors="anonymous" \
      org.opencontainers.image.vendor="security-bench" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.schema-version="1.0"

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    cmake \
    g++ \
    make \
    nlohmann-json3-dev \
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
