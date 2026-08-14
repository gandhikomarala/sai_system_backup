# Justification: Requires Go 1.22 toolchain to build the ML telemetry adapter correctly.
FROM golang:1.22-bookworm@sha256:3d699e4d15d0f8f13c9195c0632a16702b8cbdece2955af1c23b37ae5d55a253

LABEL org.opencontainers.image.title="task_ml" \
      org.opencontainers.image.description="Terminus 3 benchmark task" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.authors="anonymous" \
      org.opencontainers.image.vendor="security-bench" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.schema-version="1.0"

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    jq \
    tmux \
    curl \
    asciinema \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app /app

# Ensure modules are tidy and built
RUN cd /app && go mod tidy && go build -o eval-harness .

CMD ["sleep", "infinity"]
