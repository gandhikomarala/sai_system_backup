# Base Image Justification: Same pinned Python 3.13 slim Bookworm image as the
# agent environment so the verifier runs identical interpreter and package versions.
FROM python:3.13-slim-bookworm@sha256:9d7f287598e1a5a978c015ee176d8216435aaf335ed69ac3c38dd1bbb10e8d64

RUN python -m pip install --no-cache-dir numpy==2.2.2 pytest==8.4.1 pytest-json-ctrf==0.3.5

RUN mkdir -p /app

WORKDIR /tests

COPY test.sh /tests/test.sh
COPY test_outputs.py /tests/test_outputs.py
RUN chmod +x /tests/test.sh
COPY . /tests/
