"""Fetch files listed in the GitHub manifest again and check their git blob SHA-1.

    python -m study.verify_manifest <manifest.jsonl> [--sample N] [--seed S] [--token-file PATH]

Each file is fetched from raw.githubusercontent.com at the pinned commit, independently of the run
that built the manifest. Prints the number checked and every mismatch; exits 1 if there is one.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from study.github import RAW, blob_sha


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--sample", type=int, default=0, help="check this many descriptions (default: all)")
    parser.add_argument("--seed", type=int, default=20261011)
    parser.add_argument("--max-files", type=int, default=5, help="files checked per description")
    parser.add_argument("--token-file", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.manifest.read_text().splitlines()]
    if args.sample:
        rows = random.Random(args.seed).sample(rows, args.sample)
    headers = {"Authorization": f"Bearer {args.token_file.read_text().strip()}"} if args.token_file else {}
    files = [
        (row["repo"], row["commit"], path, blob)
        for row in rows
        for path, blob in row["files"][: args.max_files]
    ]

    def matches(item: tuple[str, str, str, str]) -> bool:
        repo, commit, path, blob = item
        url = f"{RAW}/{repo}/{commit}/{urllib.parse.quote(path)}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
            return blob_sha(response.read()) == blob

    mismatches = 0
    with ThreadPoolExecutor(8) as pool:
        for item, ok in zip(files, pool.map(matches, files), strict=True):
            if not ok:
                mismatches += 1
                print(f"mismatch: {item[0]}@{item[1]}:{item[2]}")
    checked = len(files)
    print(f"{checked} files in {len(rows)} descriptions checked, {mismatches} mismatches")
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
