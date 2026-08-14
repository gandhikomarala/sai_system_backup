import os
import json
import re
import random
import time
from typing import List, Dict

import requests


WIKI_API = "https://en.wikipedia.org/w/api.php"


def fetch_random_pages(count: int, sleep_s: float = 0.2) -> List[Dict[str, str]]:
    """Fetch random Wikipedia page extracts via MediaWiki API.

    Returns list of {title, extract}.
    """
    pages: List[Dict[str, str]] = []

    # MediaWiki: action=query&list=random&rnlimit=...&rnnamespace=0
    # then action=query&prop=extracts ... for extracts

    titles: List[str] = []
    while len(titles) < count:
        rnlimit = min(50, count - len(titles))
        params = {
            "action": "query",
            "format": "json",
            "list": "random",
            "rnlimit": rnlimit,
            "rnnamespace": 0,
        }
        r = requests.get(WIKI_API, params=params, timeout=60)
        r.raise_for_status()
        data = r.json()
        for item in data.get("query", {}).get("random", []):
            t = item.get("title")
            if t:
                titles.append(t)
        time.sleep(sleep_s)

    titles = titles[:count]

    # Fetch extracts in batches
    batch_size = 10
    for i in range(0, len(titles), batch_size):
        batch = titles[i : i + batch_size]
        params = {
            "action": "query",
            "format": "json",
            "prop": "extracts",
            "explaintext": 1,
            "exintro": 1,
            "titles": "|".join(batch),
        }
        r = requests.get(WIKI_API, params=params, timeout=60)
        r.raise_for_status()
        data = r.json()

        pages_dict = data.get("query", {}).get("pages", {})
        for _, page in pages_dict.items():
            title = page.get("title")
            extract = page.get("extract")
            if not title or not extract:
                continue
            # Clean up whitespace
            extract = re.sub(r"\s+", " ", extract).strip()
            if len(extract) < 80:
                continue
            pages.append({"title": title, "extract": extract})

        time.sleep(sleep_s)

    # De-dup by title
    seen = set()
    uniq = []
    for p in pages:
        if p["title"] in seen:
            continue
        seen.add(p["title"])
        uniq.append(p)
    return uniq


def make_prompt_response(extract: str, prompt_tokens: int = 64, response_tokens: int = 64) -> Dict[str, str]:
    """Convert an extract into {prompt, response} by splitting on token-like units.

    This repo uses a custom tokenizer that splits on whitespace.
    We approximate by splitting on whitespace here.
    """
    words = extract.split()
    if len(words) < (prompt_tokens + response_tokens):
        # Fallback: use whole extract as prompt+response if too short
        mid = max(1, len(words) // 2)
        prompt_words = words[:mid]
        response_words = words[mid:]
    else:
        prompt_words = words[:prompt_tokens]
        response_words = words[prompt_tokens : prompt_tokens + response_tokens]

    prompt = " ".join(prompt_words).strip()
    response = " ".join(response_words).strip()

    return {
        "prompt": prompt,
        "response": response,
    }


def ingest(
    out_raw_json: str = "data/raw.json",
    num_pages: int = 500,
    prompt_tokens: int = 64,
    response_tokens: int = 64,
    seed: int = 42,
):
    os.makedirs(os.path.dirname(out_raw_json), exist_ok=True)

    random.seed(seed)

    print(f"[ingest] Fetching {num_pages} random Wikipedia page extracts...")
    pages = fetch_random_pages(num_pages)
    if not pages:
        raise RuntimeError("No pages fetched from Wikipedia API")

    # Shuffle so train/val get variety
    random.shuffle(pages)

    records: List[Dict[str, str]] = []
    for p in pages:
        extract = p["extract"]
        rec = make_prompt_response(extract, prompt_tokens=prompt_tokens, response_tokens=response_tokens)
        if not rec["prompt"] or not rec["response"]:
            continue
        # Basic filter: minimum length
        if len(rec["prompt"]) < 20 or len(rec["response"]) < 20:
            continue
        records.append(rec)

    # If more than requested due to filtering, trim
    records = records[:num_pages]

    print(f"[ingest] Writing raw dataset: {out_raw_json} with {len(records)} records")
    with open(out_raw_json, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    print("[ingest] Done.")


if __name__ == "__main__":
    # Keep defaults small enough to run locally; scale up later.
    ingest(out_raw_json="data/raw.json", num_pages=500, prompt_tokens=64, response_tokens=64)

