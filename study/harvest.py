"""Find candidate OpenAPI 3.x root documents on GitHub with code search.

    python -m study.harvest <output.jsonl> --token-file <path>

Code search returns at most 1,000 results per query, so each query is split by file size until
every range fits. Writes one JSON line per hit; finished (query, size range) pairs are recorded in
the output too, so an interrupted harvest resumes where it stopped. Only files GitHub indexes are
found: default branches, files under 384 KB.
JSON files are found by name only; a phrase query for 3.1 in JSON matches lock files and the
like.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

API = "https://api.github.com/search/code"
LIMIT = 1000
PER_PAGE = 100
# Below 2 KB a file is a stub or a test fixture, not an API description.
MIN_SIZE = 2 * 1024
MAX_SIZE = 384 * 1024
# Code search allows 10 authenticated requests a minute.
INTERVAL = 6.5

# Rarest first: 3.1 is what the APIs.guru corpus lacks, so a harvest stopped early still has it.
QUERIES = [
    '"openapi: 3.1" paths extension:yml',
    '"openapi: 3.1" paths extension:yaml',
    "openapi paths filename:openapi extension:json",
    "openapi paths filename:openapi extension:yaml",
    "openapi paths filename:openapi extension:yml",
]


class Client:
    def __init__(self, token: str) -> None:
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        self._last = 0.0

    def search(self, query: str, page: int) -> dict[str, Any]:
        params = urllib.parse.urlencode({"q": query, "per_page": PER_PAGE, "page": page})
        while True:
            time.sleep(max(0.0, self._last + INTERVAL - time.monotonic()))
            self._last = time.monotonic()
            request = urllib.request.Request(f"{API}?{params}", headers=self._headers)
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return json.load(response)  # type: ignore[no-any-return]
            except urllib.error.HTTPError as exc:
                if exc.code not in {403, 429}:
                    raise
                reset = exc.headers.get("Retry-After") or exc.headers.get("X-RateLimit-Reset")
                wait = 60.0
                if reset and reset.isdigit():
                    value = int(reset)
                    wait = value - time.time() if value > 10**9 else value
                wait = max(5.0, wait + 1)
                print(f"HTTP {exc.code}; waiting {wait:.0f}s", file=sys.stderr, flush=True)
                time.sleep(wait)


def ranges(client: Client, query: str, low: int, high: int) -> Iterator[tuple[int, int, int]]:
    """Size ranges [low, high] small enough for code search to return every hit."""
    total = client.search(f"{query} size:{low}..{high}", 1)["total_count"]
    if total <= LIMIT or low == high:
        yield low, high, total
        return
    middle = (low + high) // 2
    yield from ranges(client, query, low, middle)
    yield from ranges(client, query, middle + 1, high)


def harvest(client: Client, query: str, low: int, high: int) -> Iterator[dict[str, Any]]:
    # Pages can come back short before the last one, so stop on an empty page, not a short one.
    for page in range(1, LIMIT // PER_PAGE + 1):
        items = client.search(f"{query} size:{low}..{high}", page)["items"]
        if not items:
            return
        for item in items:
            yield {
                "repo": item["repository"]["full_name"],
                "fork": item["repository"]["fork"],
                "path": item["path"],
                "sha": item["sha"],
                "query": query,
            }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--token-file", type=Path, required=True)
    args = parser.parse_args()
    client = Client(args.token_file.read_text().strip())

    done: set[tuple[str, int, int]] = set()
    if args.output.exists():
        for line in args.output.read_text().splitlines():
            row = json.loads(line)
            if "done" in row:
                done.add((row["query"], *row["done"]))
    with args.output.open("a") as out:
        for query in QUERIES:
            for low, high, total in ranges(client, query, MIN_SIZE, MAX_SIZE):
                if (query, low, high) in done or total == 0:
                    continue
                for hit in harvest(client, query, low, high):
                    out.write(json.dumps(hit) + "\n")
                out.write(json.dumps({"query": query, "done": [low, high], "total": total}) + "\n")
                out.flush()
                print(f"{query} size:{low}..{high}: {total}", flush=True)


if __name__ == "__main__":
    main()
