"""A small GitHub client for the second corpus: GraphQL, trees and file bytes at a commit."""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"


def blob_sha(data: bytes) -> str:
    """The git blob SHA-1 of ``data``: what a tree records for a file with these bytes."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class GitHub:
    def __init__(self, token_file: Path) -> None:
        self._token = token_file.read_text().strip()

    def _open(self, request: urllib.request.Request) -> bytes:
        request.add_header("Authorization", f"Bearer {self._token}")
        for attempt in range(6):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return bytes(response.read())
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    raise
                if exc.code not in {403, 429, 500, 502, 503, 504} or attempt == 5:
                    raise
                reset = exc.headers.get("Retry-After") or exc.headers.get("X-RateLimit-Reset")
                wait = 2.0**attempt
                if reset and reset.isdigit():
                    value = int(reset)
                    wait = max(wait, value - time.time() if value > 10**9 else value)
                print(f"HTTP {exc.code}; waiting {wait:.0f}s", file=sys.stderr, flush=True)
                time.sleep(min(wait + 1, 900))
            except (urllib.error.URLError, TimeoutError):
                if attempt == 5:
                    raise
                time.sleep(2.0**attempt)
        raise AssertionError("unreachable")

    def graphql(self, query: str) -> dict[str, Any]:
        """The full response, ``errors`` included: a missing repository is an error, not a failure."""
        body = json.dumps({"query": query}).encode()
        request = urllib.request.Request(f"{API}/graphql", data=body, method="POST")
        request.add_header("Content-Type", "application/json")
        return json.loads(self._open(request))  # type: ignore[no-any-return]

    def rest(self, path: str) -> Any:
        request = urllib.request.Request(f"{API}/{path}")
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        return json.loads(self._open(request))

    def tree(self, repo: str, commit: str) -> tuple[dict[str, str], bool]:
        """Blob SHA-1 by path at ``commit``, and whether GitHub truncated the listing."""
        listing = self.rest(f"repos/{repo}/git/trees/{commit}?recursive=1")
        blobs = {item["path"]: item["sha"] for item in listing["tree"] if item["type"] == "blob"}
        return blobs, bool(listing.get("truncated"))

    def blob_at(self, repo: str, commit: str, path: str) -> str | None:
        """The blob SHA-1 of one path at ``commit``, for trees too large to list; None if absent."""
        quoted = urllib.parse.quote(path)
        try:
            entry = self.rest(f"repos/{repo}/contents/{quoted}?ref={commit}")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        return entry["sha"] if isinstance(entry, dict) and entry.get("type") == "file" else None

    def file(self, repo: str, commit: str, path: str) -> bytes:
        quoted = urllib.parse.quote(path)
        return self._open(urllib.request.Request(f"{RAW}/{repo}/{commit}/{quoted}"))
