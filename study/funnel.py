"""The first steps of the GitHub corpus selection (study/README, steps 1 to 4).

    python -m study.funnel candidates <hits.jsonl> <out dir>
    python -m study.funnel metadata <out dir> --token-file <path> [--budget SECONDS]

``candidates`` writes candidates.jsonl (one row per kept hit) and counts.json. ``metadata``
fetches repository metadata in batches into repos.jsonl and resumes from it.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from study.github import GitHub

EXCLUDED_DIRECTORIES = frozenset(
    [
        "test",
        "tests",
        "__tests__",
        "testdata",
        "test-data",
        "test_data",
        "e2e",
        "fixture",
        "fixtures",
        "__fixtures__",
        "mock",
        "mocks",
        "__mocks__",
        "example",
        "examples",
        "sample",
        "samples",
        "demo",
        "demos",
        "snapshots",
        "__snapshots__",
        "bench",
        "benchmark",
        "benchmarks",
        "node_modules",
        "vendor",
        "third_party",
        "third-party",
        "dist",
        "build",
        "target",
        "venv",
        ".venv",
        "site-packages",
    ]
)
EXCLUDED_OWNERS = frozenset(
    owner.lower()
    for owner in [
        "OpenAPITools",
        "APIDevTools",
        "readmeio",
        "Redocly",
        "RonnyPfannschmidt",
        "Tufin",
        "oasdiff",
        "pb33f",
        "OAI",
        "swagger-api",
        "APIs-guru",
    ]
)
BATCH = 40
THREADS = 8
_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
FIELDS = (
    "nameWithOwner stargazerCount pushedAt isArchived isFork isMirror licenseInfo { spdxId }"
    " defaultBranchRef { name target { oid } }"
)


def exclusion(repo: str, path: str) -> str | None:
    """Why a hit is dropped in steps 2 and 3, or None if it is kept."""
    if repo.split("/")[0].lower() in EXCLUDED_OWNERS:
        return "owner of a measured tool or of spec examples"
    directories = path.split("/")[:-1]
    if any(part.lower() in EXCLUDED_DIRECTORIES for part in directories):
        return "test, example, vendored or build directory"
    return None


def candidates(hits: Path, out: Path) -> None:
    seen: set[tuple[str, str]] = set()
    counts: Counter[str] = Counter()
    kept = []
    for line in hits.read_text().splitlines():
        row = json.loads(line)
        if "done" in row:
            continue
        counts["hits"] += 1
        key = (row["repo"], row["path"])
        if key in seen:
            counts["dropped: duplicate (repository, path)"] += 1
            continue
        seen.add(key)
        reason = exclusion(*key)
        if reason:
            counts[f"dropped: {reason}"] += 1
            continue
        kept.append({"repo": row["repo"], "path": row["path"], "indexed_sha": row["sha"]})
    counts["kept"] = len(kept)
    counts["repositories"] = len({row["repo"] for row in kept})
    out.mkdir(parents=True, exist_ok=True)
    with (out / "candidates.jsonl").open("w") as handle:
        for row in kept:
            handle.write(json.dumps(row) + "\n")
    (out / "candidates.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(json.dumps(counts, indent=2))


def _query(repos: list[str]) -> str:
    parts = []
    for index, repo in enumerate(repos):
        owner, name = repo.split("/", 1)
        if not (_NAME.match(owner) and _NAME.match(name)):
            raise ValueError(f"unexpected repository name {repo!r}")
        parts.append(f'r{index}: repository(owner: "{owner}", name: "{name}") {{ {FIELDS} }}')
    return "{ " + " ".join(parts) + " }"


def _fetch(client: GitHub, batch: list[str]) -> list[dict[str, Any]]:
    fetched_at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    data = client.graphql(_query(batch)).get("data") or {}
    rows = []
    for index, repo in enumerate(batch):
        node: dict[str, Any] | None = data.get(f"r{index}")
        row: dict[str, Any] = {"repo": repo, "fetched_at": fetched_at}
        row.update({"missing": True} if node is None else {"metadata": node})
        rows.append(row)
    return rows


def metadata(out: Path, client: GitHub, budget: float) -> None:
    lines = (out / "candidates.jsonl").read_text().splitlines()
    repos = sorted({json.loads(line)["repo"] for line in lines})
    target = out / "repos.jsonl"
    done = set()
    if target.exists():
        done = {json.loads(line)["repo"] for line in target.read_text().splitlines()}
    todo = [repo for repo in repos if repo not in done]
    batches = [todo[at : at + BATCH] for at in range(0, len(todo), BATCH)]
    start = time.monotonic()
    with target.open("a") as handle, ThreadPoolExecutor(THREADS) as pool:
        for at in range(0, len(batches), THREADS):
            if time.monotonic() - start > budget:
                break
            for rows in pool.map(lambda batch: _fetch(client, batch), batches[at : at + THREADS]):
                handle.writelines(json.dumps(row) + "\n" for row in rows)
            handle.flush()
    finished = len({json.loads(line)["repo"] for line in target.read_text().splitlines()})
    print(f"{finished} of {len(repos)} repositories fetched")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("candidates")
    first.add_argument("hits", type=Path)
    first.add_argument("out", type=Path)
    second = commands.add_parser("metadata")
    second.add_argument("out", type=Path)
    second.add_argument("--token-file", type=Path, required=True)
    second.add_argument("--budget", type=float, default=float("inf"))
    args = parser.parse_args()
    if args.command == "candidates":
        candidates(args.hits, args.out)
    else:
        metadata(args.out, GitHub(args.token_file), args.budget)


if __name__ == "__main__":
    main()
