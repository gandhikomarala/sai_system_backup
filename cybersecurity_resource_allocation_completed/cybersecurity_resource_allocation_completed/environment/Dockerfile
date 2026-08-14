FROM python:3.11-slim-bookworm@sha256:d29f48a31a8b408ed19272ca1e7b10ebae13b240a27e862d3d4217c528e2e0c3

LABEL org.opencontainers.image.source="https://example.com/terminus3/task" \
      org.opencontainers.image.revision="0000000" \
      org.opencontainers.image.created="2026-01-01T00:00:00Z"
# justification: pinned digest base for dependency compatibility with ML/runtime wheels

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir numpy==1.26.4 pandas==2.2.1 scipy==1.12.0 scikit-learn==1.4.1.post1 lightgbm==4.3.0 pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app

COPY data /app/data
