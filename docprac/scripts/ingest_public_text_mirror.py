import os
import json
import re
import time
from typing import List, Dict, Iterable, Optional

import requests

# NOTE: This ingestion is intentionally simple and uses only requests.
# It assumes your environment can access the chosen mirror.


def download_text_stream(url: str, chunk_bytes: int = 1024 * 1024) -> Iterable[str]:
    """Download a URL and yield decoded text chunks."""
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        buffer = b""
        for chunk in r.iter_content(chunk_size=chunk_bytes):
            if not chunk:
                continue
            buffer += chunk
            try:
                text = buffer.decode("utf-8")
                buffer = b""
                yield text
            except UnicodeDecodeError:
                # Keep buffering until we have valid utf-8
                continue


def clean_ws(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s


def make_records_from_corpus(corpus_text: str, num_records: int, prompt_chars: int = 800, response_chars: int = 800):
    """Convert a plain text corpus into {prompt, response} records.

    - prompt: first prompt_chars characters
    - response: next response_chars characters

    Uses a sliding window over the corpus.
    """
    corpus_text = clean_ws(corpus_text)
    if not corpus_text:
        return []

    stride = max(prompt_chars // 2, 200)
    records: List[Dict[str, str]] = []

    for start in range(0, len(corpus_text), stride):
        if len(records) >= num_records:
            break
        prompt = corpus_text[start : start + prompt_chars]
        resp_start = start + prompt_chars
        response = corpus_text[resp_start : resp_start + response_chars]

        prompt = clean_ws(prompt)
        response = clean_ws(response)
        if len(prompt) < 50 or len(response) < 50:
            continue

        records.append({"prompt": prompt, "response": response})

    return records


def ingest(
    out_raw_json: str = "data/raw.json",
    num_records: int = 2000,
    prompt_chars: int = 800,
    response_chars: int = 800,
    # Default corpus source: Project Gutenberg (plaintext ebook)
    # If blocked, change this URL to any accessible plain text.
    corpus_url: str = "https://www.gutenberg.org/cache/epub/1342/pg1342.txt",
):
    os.makedirs(os.path.dirname(out_raw_json), exist_ok=True)

    print(f"[ingest] Downloading corpus from: {corpus_url}")
    parts: List[str] = []

    total_read = 0
    for chunk_text in download_text_stream(corpus_url):
        chunk_text = chunk_text
        parts.append(chunk_text)
        total_read += len(chunk_text)
        # Safety cap to avoid huge downloads locally
        if total_read > 25_000_000:  # ~25MB
            print("[ingest] Reached download cap (~25MB). Stopping download early.")
            break

    corpus = "".join(parts)

    # Strip Gutenberg boilerplate a bit
    corpus = re.sub(r"\*\*\*\s*START OF.*?\*\*\*", "", corpus, flags=re.DOTALL | re.IGNORECASE)
    corpus = re.sub(r"\*\*\*\s*END OF.*", "", corpus, flags=re.DOTALL | re.IGNORECASE)

    print("[ingest] Converting corpus into prompt/response records...")
    records = make_records_from_corpus(
        corpus_text=corpus,
        num_records=num_records,
        prompt_chars=prompt_chars,
        response_chars=response_chars,
    )

    print(f"[ingest] Writing {len(records)} records to: {out_raw_json}")
    with open(out_raw_json, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    print("[ingest] Done.")


if __name__ == "__main__":
    ingest(out_raw_json="data/raw.json", num_records=2000, prompt_chars=800, response_chars=800)

