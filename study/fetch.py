"""Pin, fetch and check the GitHub candidates, and choose one description per repository.

    python -m study.fetch <out dir> --token-file <path> [--budget SECONDS] [--threads N]

Applies steps 4 to 8 of the protocol in study/README: reads candidates.jsonl and repos.jsonl,
writes one row per kept repository to pool.jsonl (resuming from it) and stores every fetched file
under files/<owner>/<repo>/<commit>/<path>.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from study.closure import Description, closure
from study.document import load
from study.github import GitHub, blob_sha

MIN_STARS = 10
PUSHED_SINCE = "2024-10-11"
VERSIONS = ("3.0.", "3.1.")
METHODS = frozenset({"get", "put", "post", "delete", "options", "head", "patch", "trace"})
BATCH = 40
FILE_THREADS = 8
GRACE = 20  # seconds to let started repositories finish after the budget


class Unusable(Exception):
    """A file that cannot be part of a description; the message is the reason recorded."""


def repository_exclusion(row: dict[str, Any]) -> str | None:
    """Step 4: why a repository is dropped, or None."""
    meta = row.get("metadata")
    if meta is None:
        return "repository not found"
    if meta["isArchived"]:
        return "archived"
    if meta["isFork"]:
        return "fork"
    if meta["isMirror"]:
        return "mirror"
    if meta["stargazerCount"] < MIN_STARS:
        return f"fewer than {MIN_STARS} stars"
    if not meta["pushedAt"] or meta["pushedAt"] < PUSHED_SINCE:
        return f"not pushed since {PUSHED_SINCE}"
    if not meta["defaultBranchRef"] or not meta["defaultBranchRef"]["target"]:
        return "no default branch"
    return None


def operations(description: Description) -> int:
    root = description.files[description.root]
    count = 0
    for item in (root.get("paths") or {}).values() if isinstance(root.get("paths"), dict) else ():
        file = description.root
        if isinstance(item, dict) and isinstance(item.get("$ref"), str):
            followed = description.follow(file, item["$ref"])
            item = description.node(*followed) if followed else None
        if isinstance(item, dict):
            count += sum(1 for method in item if method in METHODS)
    return count


class Repository:
    """Fetches the files of one repository at its pinned commit, checking every blob."""

    def __init__(self, client: GitHub, store: Path, repo: str, commit: str) -> None:
        self.client, self.repo, self.commit = client, repo, commit
        self.directory = store / repo / commit
        # A commit's tree never changes, so lookups are kept between runs.
        self._cache = store.parent / "blobs" / f"{repo.replace('/', '__')}__{commit}.json"
        self.blobs: dict[str, str | None] = (
            json.loads(self._cache.read_text()) if self._cache.exists() else {}
        )
        self._tree: tuple[dict[str, str], bool] | None = None

    def lookup(self, paths: list[str]) -> None:
        """The blob SHA-1 the commit's tree records for each path (None if absent), in batches."""
        wanted = [path for path in paths if path not in self.blobs]
        owner, name = self.repo.split("/", 1)
        for at in range(0, len(wanted), BATCH):
            batch = wanted[at : at + BATCH]
            fields = " ".join(
                f"f{i}: object(expression: {json.dumps(f'{self.commit}:{path}')}) {{ ... on Blob {{ oid }} }}"
                for i, path in enumerate(batch)
            )
            query = f"{{ repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) {{ {fields} }} }}"
            response = self.client.graphql(query)
            if not isinstance(response.get("data"), dict) or response["data"].get("repository") is None:
                if "RATE_LIMIT" not in str(response.get("errors")):
                    raise RuntimeError(f"no tree lookup for {self.repo}: {str(response.get('errors'))[:200]}")
                self._lookup_rest(batch)  # GraphQL refused; the REST tree records the same blobs
            else:
                data = response["data"]["repository"]
                for i, path in enumerate(batch):
                    node = data.get(f"f{i}")
                    self.blobs[path] = node.get("oid") if isinstance(node, dict) else None
            self._save()

    def _save(self) -> None:
        self._cache.parent.mkdir(parents=True, exist_ok=True)
        self._cache.write_text(json.dumps(self.blobs))

    def _lookup_rest(self, paths: list[str]) -> None:
        if self._tree is None:
            self._tree = self.client.tree(self.repo, self.commit)
        blobs, truncated = self._tree
        for path in paths:
            self.blobs[path] = (
                self.client.blob_at(self.repo, self.commit, path) if truncated else blobs.get(path)
            )

    def load(self, paths: list[str]) -> dict[str, Any]:
        self.lookup(paths)
        for path in paths:
            if self.blobs[path] is None:
                raise Unusable("file not at the pinned commit")
        missing = [p for p in paths if not self._stored(p)]
        with ThreadPoolExecutor(FILE_THREADS) as pool:
            for path, data in zip(
                missing, pool.map(lambda p: self.client.file(self.repo, self.commit, p), missing), strict=True
            ):
                if blob_sha(data) != self.blobs[path]:
                    raise Unusable("fetched bytes differ from the tree's blob")
                target = self.directory / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        documents = {}
        for path in paths:
            try:
                documents[path] = load(str(self.directory / path))
            except Exception as exc:  # any parser error makes the file unusable
                raise Unusable("does not parse") from exc
        return documents

    def _stored(self, path: str) -> bool:
        """Whether the store already holds this path with the tree's blob."""
        target = self.directory / path
        return target.exists() and blob_sha(target.read_bytes()) == self.blobs[path]


def examine(client: GitHub, store: Path, row: dict[str, Any], paths: list[str]) -> dict[str, Any]:
    """One pool row: every candidate's outcome and the description chosen, if any."""
    meta = row["metadata"]
    commit = meta["defaultBranchRef"]["target"]["oid"]
    repository = Repository(client, store, row["repo"], commit)
    repository.lookup(paths)
    outcomes: dict[str, str] = {}
    roots: dict[str, dict[str, Any]] = {}
    for path in sorted(paths):
        try:
            document = repository.load([path])[path]
        except Unusable as exc:
            outcomes[path] = str(exc)
            continue
        version = document.get("openapi") if isinstance(document, dict) else None
        if not isinstance(version, str) or not version.startswith(VERSIONS):
            outcomes[path] = f"not OpenAPI 3.0 or 3.1 ({str(version)[:20]})"
            continue
        try:
            files, remote = closure(path, repository.load)
        except Unusable as exc:
            outcomes[path] = f"broken external reference ({exc})"
            continue
        if remote:
            outcomes[path] = "remote reference"
            continue
        description = Description(path, files, version)
        count = operations(description)
        if count == 0:
            outcomes[path] = "no operations"
            continue
        roots[path] = {
            "path": path,
            "oas": version,
            "operations": count,
            "files": [{"path": p, "blob": repository.blobs[p]} for p in sorted(files)],
            "bytes": sum((repository.directory / p).stat().st_size for p in files),
        }
    for path in roots:
        if any(path != other and path in {f["path"] for f in o["files"]} for other, o in roots.items()):
            outcomes[path] = "part of another description"
    for path in outcomes.keys() & roots.keys():
        del roots[path]
    chosen = min(roots.values(), key=lambda r: (-r["operations"], len(r["path"]), r["path"]), default=None)
    for path in roots:
        outcomes[path] = "chosen" if chosen and path == chosen["path"] else "another description chosen"
    return {
        "repo": row["repo"],
        "commit": commit,
        "stars": meta["stargazerCount"],
        "pushed_at": meta["pushedAt"],
        "license": (meta.get("licenseInfo") or {}).get("spdxId"),
        "metadata_fetched_at": row["fetched_at"],
        "outcomes": outcomes,
        "description": chosen,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--budget", type=float, default=float("inf"))
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()
    client = GitHub(args.token_file)
    paths: dict[str, list[str]] = defaultdict(list)
    for line in (args.out / "candidates.jsonl").read_text().splitlines():
        candidate = json.loads(line)
        paths[candidate["repo"]].append(candidate["path"])
    repos = [json.loads(line) for line in (args.out / "repos.jsonl").read_text().splitlines()]
    kept = [row for row in repos if repository_exclusion(row) is None]
    target = args.out / "pool.jsonl"
    done = (
        {json.loads(line)["repo"] for line in target.read_text().splitlines()} if target.exists() else set()
    )
    todo = [row for row in kept if row["repo"] not in done]
    print(f"{len(kept)} repositories kept by step 4; {len(todo)} left to examine", flush=True)
    start = time.monotonic()
    pool = ThreadPoolExecutor(args.threads)
    pending: set[Future[dict[str, Any]]] = set()
    queue = iter(todo)
    with target.open("a") as out:
        while True:
            while len(pending) < args.threads * 2 and time.monotonic() - start < args.budget:
                row = next(queue, None)
                if row is None:
                    break
                pending.add(pool.submit(examine, client, args.out / "files", row, paths[row["repo"]]))
            left = args.budget + GRACE - (time.monotonic() - start)
            if not pending or left <= 0:
                break
            finished, pending = wait(pending, timeout=left, return_when=FIRST_COMPLETED)
            for future in finished:
                try:
                    out.write(json.dumps(future.result()) + "\n")
                except Exception as exc:  # network failures: the repository is examined again next run
                    print(f"failed: {type(exc).__name__}: {exc}"[:300], flush=True)
            out.flush()
    print(f"{len(pending)} repositories unfinished", flush=True)
    # Exit without waiting for threads still fetching; their repositories are examined next run.
    os._exit(0)


if __name__ == "__main__":
    main()
