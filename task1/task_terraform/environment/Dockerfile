# Justification: Requires Go 1.22 toolchain to build the PaletteOps security auditing worker correctly.
FROM golang:1.22-bookworm@sha256:3d699e4d15d0f8f13c9195c0632a16702b8cbdece2955af1c23b37ae5d55a253

LABEL org.opencontainers.image.title="task_terraform" \
      org.opencontainers.image.description="Terminus 3 benchmark task" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.authors="anonymous" \
      org.opencontainers.image.vendor="security-bench" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.schema-version="1.0"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git \
        python3 \
        python3-pip \
        python3-pytest \
        jq \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir --break-system-packages pytest==8.4.1 pytest-json-ctrf==0.3.5 requests==2.32.3

WORKDIR /app

COPY app /app

RUN cd /app && go build -o paletteops-worker main.go 2>/dev/null || true

CMD ["/app/paletteops-worker"]
