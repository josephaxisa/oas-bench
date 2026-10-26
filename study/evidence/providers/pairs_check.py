"""Check the provider study's version-pair results against the tools' raw reports.

    python study/evidence/providers/pairs_check.py <APIs directory> <work dir>

For every pair where oasdiff and openapi-changes disagree, or where an openapi-changes build counts
a different number of breaking changes from the release, the reports are produced again and kept
under <work dir>/outputs/pairs/. Prints, as JSON lines:

- for each disagreement: openapi-changes' breaking changes by report section, and oasdiff's
  changes by level (3 is ERR);
- for each pair whose count differs: each build's count, run twice to check it is stable, and the
  breaking changes added or removed against the release, by change text and property.
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

TOOLS = Path(".tools")
BUILDS = {
    "released": TOOLS / "bin" / "openapi-changes",
    "lo-v0.41.6": TOOLS / "study-builds" / "bin" / "openapi-changes-0.2.12-lo-v0.41.6",
    "lo-v0.41.7": TOOLS / "study-builds" / "bin" / "openapi-changes-0.2.12-lo-v0.41.7",
    "lo-fix-668": TOOLS / "study-builds" / "bin" / "openapi-changes-0.2.12-lo-fix-668",
}


def keep(work: Path, kind: str, name: str, pair: dict[str, Any], data: Any) -> None:
    path = (
        work
        / "outputs"
        / "pairs"
        / kind
        / name
        / f"{pair['old'].replace('/', '__')}--{pair['new'].split('/')[-1]}.json.gz"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(data, handle)


def report(binary: Path, old: Path, new: Path) -> dict[str, Any]:
    done = subprocess.run(
        [str(binary), "report", "--no-logo", str(old), str(new)],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    data: dict[str, Any] = json.loads(done.stdout)
    return data


def breaking(data: dict[str, Any]) -> list[dict[str, Any]]:
    found = []
    stack: list[Any] = [data.get("changes")]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get("breaking") is True and "changeText" in node:
                found.append(node)
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def kind(change: dict[str, Any]) -> str:
    return f"{change['changeText']} {change.get('property')} ({change.get('type')})"


def main() -> None:
    root, work = Path(sys.argv[1]), Path(sys.argv[2])
    pairs = [json.loads(line) for line in (work / "pairs.jsonl").read_text().splitlines() if line]
    for pair in pairs:
        old, new = root / pair["old"] / "openapi.yaml", root / pair["new"] / "openapi.yaml"
        verdicts = pair["breaking"]
        counts = pair["openapi_changes_breaking"]
        if (
            None not in (verdicts["oasdiff"], verdicts["openapi-changes"])
            and verdicts["oasdiff"] != verdicts["openapi-changes"]
        ):
            changes = report(BUILDS["released"], old, new)
            keep(work, "openapi-changes", "released", pair, changes)
            done = subprocess.run(
                [str(TOOLS / "bin" / "oasdiff"), "breaking", str(old), str(new), "--format", "json"],
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
            levels = json.loads(done.stdout or "[]")
            keep(work, "oasdiff", "released", pair, levels)
            sections = {
                k: v["breakingChanges"]
                for k, v in changes["reportSummary"].items()
                if v.get("breakingChanges")
            }
            print(
                json.dumps(
                    {
                        "check": "disagreement",
                        "old": pair["old"],
                        "new": pair["new"],
                        "openapi_changes_breaking_by_section": sections,
                        "oasdiff_levels": dict(Counter(c.get("level") for c in levels)),
                    }
                ),
                flush=True,
            )
        released = counts["released"].get("breaking")
        differing = [
            b
            for b in ("lo-v0.41.6", "lo-v0.41.7", "lo-fix-668")
            if "breaking" in counts.get(b, {}) and counts[b]["breaking"] != released
        ]
        if differing:
            base = report(BUILDS["released"], old, new)
            keep(work, "openapi-changes", "released", pair, base)
            before = Counter(kind(c) for c in breaking(base))
            result: dict[str, Any] = {
                "check": "count",
                "old": pair["old"],
                "new": pair["new"],
                "released": released,
            }
            for build in differing:
                runs = [report(BUILDS[build], old, new) for _ in range(2)]
                keep(work, "openapi-changes", build, pair, runs[0])
                totals = [sum(s.get("breakingChanges", 0) for s in r["reportSummary"].values()) for r in runs]
                after = Counter(kind(c) for c in breaking(runs[0]))
                result[build] = {
                    "counts": totals,
                    "stable": totals[0] == totals[1],
                    "added": dict((after - before).most_common(5)),
                    "removed": dict((before - after).most_common(5)),
                }
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
