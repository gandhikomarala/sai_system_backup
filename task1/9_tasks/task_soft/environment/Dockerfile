FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    make \
    sqlite3 \
    libsqlite3-dev \
    git \
    curl \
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
