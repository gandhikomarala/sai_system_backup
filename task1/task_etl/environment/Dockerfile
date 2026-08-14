FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:01f42367a0a94ad4bc17111776fd66e3500c1d87c15bbd6055b7371d39c124fb

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tmux \
        asciinema \
        sqlite3 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5

WORKDIR /app

COPY setup.sh /app/setup.sh
RUN chmod +x /app/setup.sh

COPY legacy /app/legacy
COPY atlas_etl /app/atlas_etl
COPY setup.py /app/setup.py
COPY generate_fixtures.py /tmp/generate_fixtures.py

RUN python -m pip install -e /app
RUN python /tmp/generate_fixtures.py && rm /tmp/generate_fixtures.py

CMD ["/bin/bash"]
