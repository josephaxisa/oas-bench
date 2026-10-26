"""Score each newly released tool version, next to the pinned ones (see docs/rescoring.md).

    python scripts/rescore.py [--check-only] [--skip-study] [--tool NAME ...]
    python scripts/rescore.py --seed results/<date>.json

For each tool in tools.json, the latest release is looked up (npm, PyPI or GitHub releases). If it
is newer than the last version scored (results/history.jsonl, else tools.json), it is installed into
.tools/track/<tool>-<version>, every case is run with it, and the provider study is run with it on
the pinned APIs.guru snapshot. One line per tool and version is appended to results/history.jsonl.
Earlier results are never overwritten and tools.json is never changed.

``--seed`` records the pinned versions' scores from a scorecard as the first history lines.
"""

from __future__ import annotations

import argparse
import datetime
import fcntl
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from packaging.version import InvalidVersion, Version

ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(os.environ.get("OAC_TOOLS", ROOT / ".tools")).resolve()
TRACK = TOOLS / "track"
RESULTS = ROOT / "results"
HISTORY = RESULTS / "history.jsonl"
CORPUS = TOOLS / "apis-guru" / "APIs"
CORPUS_COMMIT = "f04b8d0bcd39c52e1cf3ad7a5fe744709832ae49"
SECONDS = 60

# Where each tool is released, and the packages installed next to it (as scripts/setup-tools.sh).
REGISTRY = {
    "swagger-parser": ("npm", "@apidevtools/swagger-parser"),
    "readme-openapi-parser": ("npm", "@readme/openapi-parser"),
    "redocly": ("npm", "@redocly/openapi-core"),
    "prance": ("pypi", "prance"),
    "openapi-generator": ("pypi", "openapi-generator-cli"),
    "oasdiff": ("github", "oasdiff/oasdiff"),
    "openapi-changes": ("github", "pb33f/openapi-changes"),
}
PYTHON_PINS = [
    "openapi-spec-validator==0.9.0",
    "pydantic==2.14.0",
    "python-dateutil==2.9.0.post0",
    "urllib3==2.8.0",
    "typing-extensions==4.16.0",
    "ruamel.yaml>=0.18",
]
# Packages a tool uses without requiring them: prance's validation backend (an extra), and the
# pydantic that generated Python clients are loaded with.
ALSO_RECORDED = {"prance": ("openapi-spec-validator",), "openapi-generator": ("pydantic",)}
# Go modules whose version is recorded for each binary.
GO_DEPENDENCIES = ("github.com/pb33f/libopenapi", "github.com/oasdiff/yaml3", "github.com/getkin/kin-openapi")


def get_json(url: str) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "rescore"})
    with urllib.request.urlopen(request, timeout=SECONDS) as response:
        return json.load(response)


def latest(tool: str) -> str:
    where, name = REGISTRY[tool]
    if where == "npm":
        return str(
            get_json(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}/latest")["version"]
        )
    if where == "pypi":
        return str(get_json(f"https://pypi.org/pypi/{name}/json")["info"]["version"])
    return str(get_json(f"https://api.github.com/repos/{name}/releases/latest")["tag_name"]).removeprefix("v")


def newer(candidate: str, than: str) -> bool:
    try:
        return Version(candidate) > Version(than)
    except InvalidVersion:
        return candidate != than


def read_history() -> list[dict[str, Any]]:
    if not HISTORY.exists():
        return []
    return [json.loads(line) for line in HISTORY.read_text().splitlines() if line]


def pinned() -> dict[str, Any]:
    return {t["name"]: t for t in json.loads((ROOT / "tools.json").read_text())["tools"]}


def last_scored(tool: str, history: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [r for r in history if r["tool"] == tool]
    if rows:
        return rows[-1]
    return {"version": pinned()[tool]["version"], "result": "results/latest.json"}


# Installing a version next to the pinned one


def run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(command), flush=True)
    return subprocess.run(command, check=True, text=True, **options)


def install(tool: str, version: str) -> tuple[list[str], dict[str, str]]:
    """Install ``version`` into .tools/track/<tool>-<version>; its adapter command and dependencies."""
    where, name = REGISTRY[tool]
    home = TRACK / f"{tool}-{version}"
    if home.exists():  # installed by an earlier run
        return command(tool, home), dependencies(tool, home)
    partial = home.with_name(home.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    if where == "npm":
        run(
            [
                "npm",
                "install",
                "--silent",
                "--no-audit",
                "--no-fund",
                "--no-save",
                "--prefix",
                str(partial / "node"),
                f"{name}@{version}",
            ]
        )
    elif where == "pypi":
        run([sys.executable, "-m", "venv", str(partial / "venv")])
        run(
            [
                str(partial / "venv" / "bin" / "python"),
                "-m",
                "pip",
                "install",
                "--quiet",
                "-e",
                str(ROOT),
                *PYTHON_PINS,
                f"{name}=={version}",
            ]
        )
    else:
        binary = name.split("/")[1]
        asset, url, checksums = release_asset(name, binary, version)
        (partial / "bin").mkdir()
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / asset
            urllib.request.urlretrieve(url, archive)
            if checksums:
                expected = dict(reversed(line.split()) for line in checksums.splitlines() if line.strip())
                actual = hashlib.sha256(archive.read_bytes()).hexdigest()
                if expected.get(asset) != actual:
                    raise RuntimeError(f"{asset}: SHA-256 {actual} is not the one in checksums.txt")
            with tarfile.open(archive) as tar:
                tar.extract(binary, partial / "bin", filter="data")
    partial.rename(home)
    return command(tool, home), dependencies(tool, home)


def release_asset(repository: str, binary: str, version: str) -> tuple[str, str, str | None]:
    """The release archive for this machine: its name, URL, and the release's checksums.txt.

    Projects name architectures differently (arm64, x86_64, amd64, or one ``all`` archive for macOS).
    """
    release = get_json(f"https://api.github.com/repos/{repository}/releases/tags/v{version}")
    assets = {a["name"]: a["browser_download_url"] for a in release["assets"]}
    system = platform.system().lower()
    machine = platform.machine().lower()
    arches = {
        "arm64": ("arm64", "aarch64"),
        "aarch64": ("arm64", "aarch64"),
        "x86_64": ("x86_64", "amd64"),
        "amd64": ("x86_64", "amd64"),
    }.get(machine, (machine,))
    for arch in (*arches, "all"):
        asset = f"{binary}_{version}_{system}_{arch}.tar.gz"
        if asset in assets:
            checksums = None
            if "checksums.txt" in assets:
                with urllib.request.urlopen(assets["checksums.txt"], timeout=SECONDS) as response:
                    checksums = response.read().decode()
            return asset, assets[asset], checksums
    raise RuntimeError(f"no {system} archive for {machine} among {sorted(assets)}")


def command(tool: str, home: Path) -> list[str]:
    """The pinned adapter command with this version's paths filled in."""
    where, name = REGISTRY[tool]
    if where == "npm":
        return ["node", str(ROOT / "adapters" / "js" / "resolve.mjs"), str(home / "node"), name]
    python = str(home / "venv" / "bin" / "python") if where == "pypi" else sys.executable
    values = {"python": python, "tools": str(TOOLS), "root": str(ROOT)}
    parts = [part.format(**values) for part in pinned()[tool]["command"]]
    if where == "github":
        parts[-1] = str(home / "bin" / name.split("/")[1])
    return parts


def dependencies(tool: str, home: Path | None) -> dict[str, str]:
    """Versions of what the tool is built with: Go modules, npm dependencies or Python requirements.

    ``home`` None means the pinned install.
    """
    where, name = REGISTRY[tool]
    found: dict[str, str] = {}
    if where == "github":
        binary = (home / "bin" if home else TOOLS / "bin") / name.split("/")[1]
        go = shutil.which("go") or str(TOOLS / "go" / "bin" / "go")
        try:
            info = subprocess.run(
                [go, "version", "-m", str(binary)], capture_output=True, text=True, check=True
            ).stdout
        except (OSError, subprocess.CalledProcessError):
            return found
        for line in info.splitlines():
            fields = line.split()
            if len(fields) >= 3 and fields[0] == "dep" and fields[1] in GO_DEPENDENCIES:
                found[fields[1]] = fields[2]
    elif where == "npm":
        modules = (home / "node" if home else TOOLS / "node") / "node_modules"
        manifest = json.loads((modules / name / "package.json").read_text())
        for dependency in sorted(manifest.get("dependencies", {})):
            path = modules / dependency / "package.json"
            if path.exists():
                found[dependency] = json.loads(path.read_text())["version"]
    else:
        python = str(home / "venv" / "bin" / "python") if home else sys.executable
        script = (
            "import importlib.metadata as m, json, re, sys\n"
            "required = [r for r in m.requires(sys.argv[1]) or [] if 'extra ==' not in r]\n"
            "names = [re.split(r'[ ;<>=!~\\[]', r)[0] for r in required]\n"
            "print(json.dumps({n: m.version(n) for n in sorted(names)}))\n"
        )
        done = subprocess.run([python, "-c", script, name], capture_output=True, text=True, check=False)
        if done.returncode == 0:
            found.update(json.loads(done.stdout))
        for package in ALSO_RECORDED.get(tool, ()):
            script = f"import importlib.metadata as m; print(m.version({package!r}))"
            done = subprocess.run([python, "-c", script], capture_output=True, text=True, check=False)
            found[package] = done.stdout.strip() or "not installed"
        if tool == "openapi-generator":
            java = subprocess.run(["java", "-version"], capture_output=True, text=True, check=False)
            found["java"] = (java.stderr.splitlines() or ["unknown"])[0]
    return found


# Scoring


def scores(result: dict[str, Any], tool: str) -> dict[str, list[int]]:
    """[passed, applicable] per kind, for ``tool``."""
    tally: dict[str, list[int]] = {}
    for row in result["results"]:
        outcome = row["verdicts"].get(tool, {}).get("outcome", "n/a")
        if outcome == "n/a":
            continue
        counts = tally.setdefault(row["kind"], [0, 0])
        counts[0] += outcome == "pass"
        counts[1] += 1
    return tally


def changed(before: dict[str, Any] | None, after: dict[str, Any], tool: str) -> list[dict[str, str]]:
    """Cases whose outcome for ``tool`` differs; a case new since ``before`` counts from "absent"."""
    old = {
        r["case"]: r["verdicts"].get(tool, {}).get("outcome") for r in (before or {"results": []})["results"]
    }
    found = []
    for row in after["results"]:
        outcome = row["verdicts"].get(tool, {}).get("outcome")
        if old.get(row["case"]) != outcome:
            found.append({"case": row["case"], "from": old.get(row["case"]) or "absent", "to": outcome})
    return found


def tools_file(tool: str, version: str, adapter: list[str], directory: Path) -> Path:
    """tools.json with ``tool`` replaced by this version; placeholders are filled for every tool."""
    values = {"python": sys.executable, "tools": str(TOOLS), "root": str(ROOT)}
    entries = []
    for entry in pinned().values():
        entry = dict(entry, command=[part.format(**values) for part in entry["command"]])
        if entry["name"] == tool:
            entry.update(version=version, command=adapter)
        entries.append(entry)
    path = directory / "tools.json"
    path.write_text(json.dumps({"tools": entries}, indent=2))
    return path


def corpus_is_pinned() -> bool:
    done = subprocess.run(
        ["git", "-C", str(CORPUS.parent), "rev-parse", "HEAD"], capture_output=True, text=True
    )
    return done.returncode == 0 and done.stdout.strip() == CORPUS_COMMIT


def study(tool: str, version: str, tools: Path, date: str) -> str | None:
    """The provider study with this version (released tools only); the path of its data, or None."""
    output = ROOT / "study" / "data" / f"providers-{date}-{tool}-{version}.jsonl"
    if output.exists():
        return str(output.relative_to(ROOT))
    if not corpus_is_pinned():
        print(f"provider study skipped: {CORPUS.parent} is not at {CORPUS_COMMIT}", flush=True)
        return None
    work = TOOLS / "study-runs" / f"providers-{date}-{tool}-{version}"
    common = ["--tools-file", str(tools), "--tools-dir", str(TOOLS), "--tool", tool, "--released-only"]
    run([sys.executable, "-m", "study.providers", "run", str(CORPUS), str(work), *common], cwd=ROOT)
    if REGISTRY[tool][0] == "github":  # the diff tools: measure 5
        run([sys.executable, "-m", "study.providers", "pairs", str(CORPUS), str(work), *common], cwd=ROOT)
    run([sys.executable, "-m", "study.providers", "export", str(work), str(output)], cwd=ROOT)
    return str(output.relative_to(ROOT))


def rescore(
    tool: str, version: str, history: list[dict[str, Any]], with_study: bool
) -> dict[str, Any] | None:
    date = datetime.date.today().isoformat()
    # Not Path.with_suffix: a version such as 1.34.1 would lose its last part.
    scored, markdown = (RESULTS / f"{date}-{tool}-{version}{suffix}" for suffix in (".json", ".md"))
    if scored.exists() or markdown.exists():
        print(f"{scored.name}: already scored, left as is", flush=True)
        return None
    adapter, deps = install(tool, version)
    previous = last_scored(tool, history)
    with tempfile.TemporaryDirectory() as tmp:
        tools = tools_file(tool, version, adapter, Path(tmp))
        subprocess.run(
            [
                sys.executable,
                "-m",
                "oasbench",
                "run",
                "--tool",
                tool,
                "--tools-file",
                str(tools),
                "--json",
                str(scored),
                "--markdown",
                str(markdown),
            ],
            cwd=ROOT,
            check=False,  # exits 1 when any case fails, which is a result
        )
        if not scored.exists():
            raise RuntimeError(f"no scorecard written for {tool} {version}")
        data = study(tool, version, tools, date) if with_study else None
    result = json.loads(scored.read_text())
    before_path = ROOT / previous["result"]
    before = json.loads(before_path.read_text()) if before_path.exists() else None
    return {
        "date": date,
        "tool": tool,
        "version": version,
        "pinned": False,
        "previous_version": previous["version"],
        "dependencies": deps,
        "scores": scores(result, tool),
        "changed_cases": changed(before, result, tool),
        "result": str(scored.relative_to(ROOT)),
        "study": data,
    }


def seed(scorecard: Path) -> None:
    """History lines for the pinned versions, from a scorecard of all cases."""
    if read_history():
        raise SystemExit(f"{HISTORY} is not empty; the seed would not be the first entry")
    result = json.loads(scorecard.read_text())
    lines = []
    for tool in result["tools"]:
        lines.append(
            {
                "date": result["date"],
                "tool": tool["name"],
                "version": tool["version"],
                "pinned": True,
                "previous_version": None,
                "dependencies": dependencies(tool["name"], None),
                "scores": scores(result, tool["name"]),
                "changed_cases": [],
                "result": str(scorecard.resolve().relative_to(ROOT)),
                "study": None,
            }
        )
    with HISTORY.open("a") as handle:
        handle.writelines(json.dumps(line) + "\n" for line in lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--check-only", action="store_true", help="report new versions; install nothing")
    parser.add_argument("--skip-study", action="store_true", help="run the cases only")
    parser.add_argument("--tool", action="append", choices=sorted(REGISTRY))
    parser.add_argument("--seed", type=Path, help="record the pinned versions from this scorecard")
    args = parser.parse_args()
    if args.seed:
        seed(args.seed)
        return
    TRACK.mkdir(parents=True, exist_ok=True)
    with (TRACK / ".lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("another rescore is running") from None
        print(f"rescore {datetime.datetime.now().isoformat(timespec='seconds')}", flush=True)
        for tool in args.tool or list(REGISTRY):
            history = read_history()
            scored = last_scored(tool, history)["version"]
            try:
                available = latest(tool)
            except Exception as exc:  # one registry being down must not stop the others
                print(f"{tool}: cannot check the latest release: {exc}", flush=True)
                continue
            if not newer(available, scored):
                print(f"{tool}: {available} is the latest release; last scored {scored}", flush=True)
                continue
            print(f"{tool}: {available} is newer than {scored}", flush=True)
            if args.check_only:
                continue
            try:
                line = rescore(tool, available, history, with_study=not args.skip_study)
            except Exception as exc:  # recorded in the log; the next run tries again
                print(f"{tool} {available}: failed: {type(exc).__name__}: {exc}", flush=True)
                continue
            if line:
                with HISTORY.open("a") as handle:
                    handle.write(json.dumps(line) + "\n")
                print(f"{tool} {available}: {line['scores']}, changed: {line['changed_cases']}", flush=True)


if __name__ == "__main__":
    main()
