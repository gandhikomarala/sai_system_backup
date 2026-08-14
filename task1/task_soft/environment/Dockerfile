# Justification: Ubuntu 22.04 provides the necessary glibc version for the required C compiler toolchain.
FROM ubuntu:22.04@sha256:77906da86b60585ce12215807090eb327e7386c8fafb5402369e421f44eff17e

LABEL org.opencontainers.image.title="task_soft" \
      org.opencontainers.image.description="Terminus 3 benchmark task" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.authors="anonymous" \
      org.opencontainers.image.vendor="security-bench" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.schema-version="1.0"

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    make \
    sqlite3 \
    libsqlite3-dev \
    git \
    python3 \
    python3-pip \
    tmux \
    asciinema \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir pytest requests jsonschema

WORKDIR /app
COPY app/ /app/

RUN make -C /app

CMD ["/bin/bash"]
