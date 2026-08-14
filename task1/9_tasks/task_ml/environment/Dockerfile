FROM golang:1.22-bookworm@sha256:3d699e4d15d0f8f13c9195c0632a16702b8cbdece2955af1c23b37ae5d55a253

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
