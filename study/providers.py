"""Per-provider impact study on the APIs.guru corpus (study/RESULTS-providers.md).

    python -m study.providers run <APIs directory> <work dir> [--jobs N] [--budget SECONDS]
        [--provider NAME ...]
    python -m study.providers pairs <APIs directory> <work dir> [--jobs N]
    python -m study.providers recount <APIs directory> <work dir>
    python -m study.providers export <work dir> <output.jsonl>
    python -m study.providers report <output.jsonl>

``run`` applies measures 1 to 4 to every OAS 3.x description of the providers in SECTORS, plus
whether oasdiff loads it with the released yaml3 and with the yaml3 fix branch. ``pairs`` applies
measure 5 to consecutive versions of each provider's APIs, and counts openapi-changes' breaking
changes with each libopenapi build. Each tool's raw output is kept under ``<work dir>/outputs``.
Both commands resume from their output. ``export`` writes one JSON line per description and per
pair; ``report`` prints the summary tables.

Binaries other than the pinned tools are read from ``<tools dir>/study-builds/bin`` (see BUILDS);
``--released-only`` leaves them out. ``--tools-file`` and ``--tool`` choose the tools, as for
``oasbench run``; scripts/rescore.py uses them to run one new release.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from multiprocessing import Pool, TimeoutError
from pathlib import Path
from typing import Any

from oasbench import pointer
from oasbench.runner import Tool, invoke, load_tools
from oasbench.validation import DocumentValidator
from study.attribute import CAUSES
from study.check import accepts
from study.codegen import TOOL_SECONDS as CODEGEN_SECONDS
from study.codegen import probes
from study.corpus import scan
from study.differential import TOOL_SECONDS, internal, translate
from study.diffs import pairs
from study.document import examples, load, schemas

SECTORS: dict[str, list[str]] = {
    "Government": [
        "va.gov",
        "healthcare.gov",
        "hhs.gov",
        "cdcgov.local",
        "nasa.gov",
        "fec.gov",
        "nrel.gov",
        "api.gov.uk",
        "parliament.uk",
        "tfl.gov.uk",
        "ato.gov.au",
        "gov.bc.ca",
        "bclaws.ca",
        "ptv.vic.gov.au",
        "highwaysengland.co.uk",
        "apisetu.gov.in",
        "ndhm.gov.in",
        "digitallocker.gov.in",
        "cowin.gov.cin",
        "digitalnz.org",
        "openstates.org",
        "nsidc.org",
        "etsi.local",
        "circl.lu",
    ],
    "Healthcare and life sciences": [
        "drchrono.com",
        "patientview.org",
        "orthanc-server.com",
        "twinehealth.com",
        "mcw.edu",
        "monarchinitiative.org",
        "opentargets.io",
        "wikipathways.org",
        "covid19-api.com",
        "c19qrserver.local",
        "ideaconsult.net",
    ],
    "Finance": [
        "stripe.com",
        "adyen.com",
        "plaid.com",
        "squareup.com",
        "klarna.com",
        "brex.io",
        "increase.com",
        "interactivebrokers.com",
        "openfigi.com",
        "nbg.gr",
        "bunq.com",
        "openbanking.org.uk",
        "openbankingproject.ch",
        "nordigen.com",
        "yodlee.com",
        "xero.com",
        "codat.io",
        "zuora.com",
        "velopayments.com",
        "up.com.au",
    ],
    "Security and identity": [
        "1password.com",
        "snyk.io",
        "anchore.io",
        "probely.com",
        "threatjammer.com",
        "okta.local",
        "keycloak.local",
        "conjur.local",
        "authentiq.io",
        "fraudlabspro.com",
        "ipqualityscore.com",
    ],
    "Infrastructure": [
        "mozilla.com",
        "microsoft.com",
        "googleapis.com",
        "github.com",
        "apple.com",
        "docker.com",
        "twilio.com",
        "slack.com",
        "zoom.us",
        "atlassian.com",
        "redhat.com",
        "openai.com",
        "amazonaws.com",
    ],
    "Transport": ["lufthansa.com", "amadeus.com", "deutschebahn.com"],
}
SECTOR = {provider: sector for sector, providers in SECTORS.items() for provider in providers}
LAST = "amazonaws.com"  # run after every other provider

# Builds made for this study (released = same source as the release; fix = a fix branch).
BUILDS = {
    "oasdiff-yaml3-fix": "oasdiff-1.33.0-yaml3-fix",
    "oc-lo-v0.41.6": "openapi-changes-0.2.12-lo-v0.41.6",
    "oc-lo-v0.41.7": "openapi-changes-0.2.12-lo-v0.41.7",
    "oc-lo-fix-668": "openapi-changes-0.2.12-lo-fix-668",
}
GENERATOR = "openapi-generator"
# openapi-generator changes: G1 to G8 are named in FINDINGS.md and undone by study.attribute; H1
# and H2 were found by this study and are undone from the description (see undo_from_input).
CHANGES = {
    "G1": "type: object dropped",
    "G2": "null written as nullable",
    "G6": "numeric exclusive bounds written as booleans",
    "G7": "type: object added",
    "G8": "oneOf emptied",
    "H1": "type: array set because of items",
    "H2": "empty oneOf branch dropped",
}


def descriptions(root: Path, providers: list[str]) -> list[Path]:
    """Every openapi.yaml of the providers, the LAST provider at the end."""
    found = [p for provider in providers for p in sorted((root / provider).rglob("openapi.yaml"))]
    return sorted(found, key=lambda p: (p.relative_to(root).parts[0] == LAST, str(p)))


# Measure 3 and the generator's changes


def save(out: Path, kind: str, name: str, row_id: str, output: dict[str, Any]) -> None:
    path = out / "outputs" / kind / name / f"{row_id.replace('/', '__')}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(output, handle)


def resolve_all(out: Path, tools: list[Tool], path: Path, row: dict[str, Any]) -> dict[str, Any]:
    """Measure 3 for each resolver, with openapi-generator's changes and their attribution."""
    document = load(str(path))
    pairs_ = examples(document)
    reference = DocumentValidator(document, row["oas"])
    expected = [accepts(reference, target, instance) for target, instance in pairs_]

    def original(at: str) -> Any:
        return internal(document, pointer.resolve(document, at))

    results: dict[str, Any] = {}
    for tool in tools:
        output = invoke(tool, {"kind": "resolve", "entry": str(path)}, timeout=TOOL_SECONDS)
        save(out, "resolve", tool.name, row["id"], output)
        if not isinstance(output.get("document"), dict):
            results[tool.name] = {"error": str(output.get("error", "no document"))[:300]}
            if tool.name == GENERATOR and results[tool.name]["error"].startswith("RuntimeError: "):
                results[tool.name]["cause"] = diagnose("openapi", path)
            continue
        resolved = output["document"]
        validator = DocumentValidator(resolved, row["oas"])
        rejects_valid: list[int] = []
        accepts_invalid: list[int] = []
        unevaluated = 0
        for index, ((target, instance), want) in enumerate(zip(pairs_, expected, strict=True)):
            if want is None:
                continue
            got = accepts(validator, translate(original, resolved, target), instance)
            if got is None:
                unevaluated += 1
            elif got != want:
                (rejects_valid if want else accepts_invalid).append(index)
        result: dict[str, Any] = {
            "compared": sum(w is not None for w in expected) - unevaluated,
            "rejects_valid": rejects_valid,
            "accepts_invalid": accepts_invalid,
            "unevaluated": unevaluated,
        }
        if tool.name == GENERATOR:
            result["changes"] = changes(document, resolved, row["oas"], original)
            result["attribution"] = attribute(
                document, resolved, row["oas"], pairs_, original, rejects_valid, accepts_invalid
            )
        results[tool.name] = result
    return results


def changes(document: Any, output: Any, oas: str, original: Any) -> dict[str, dict[str, int]]:
    """For each change in CHANGES: schemas it could apply to, found in the output, and changed.

    Every schema reachable in place in the description is looked up at the same pointer in the
    output, following internal references there (the generator moves inline schemas into
    components). G1, G2 and G6 apply to 3.1 only.
    """
    counts: dict[str, Counter[str]] = {key: Counter() for key in CHANGES}
    is_31 = oas.startswith("3.1")
    for at, schema in schemas(document):
        if "$ref" in schema:
            continue
        try:
            found = internal(output, pointer.resolve(output, translate(original, output, at)))
        except (LookupError, TypeError, ValueError):
            continue
        if not isinstance(found, dict):
            continue
        kind = schema.get("type")
        if is_31 and kind == "object":
            counts["G1"].update(of=1, changed="type" not in found)
        if is_31 and isinstance(kind, list) and "null" in kind:
            counts["G2"].update(
                of=1, changed=found.get("nullable") is True and not isinstance(found.get("type"), list)
            )
        for bound in ("exclusiveMinimum", "exclusiveMaximum"):
            value = schema.get(bound)
            if is_31 and isinstance(value, (int, float)) and not isinstance(value, bool):
                counts["G6"].update(of=1, changed=isinstance(found.get(bound), bool))
        if "type" not in schema and not {"allOf", "anyOf", "oneOf", "not"} & set(schema):
            counts["G7"].update(of=1, changed=found.get("type") == "object")
        branches = schema.get("oneOf")
        if (
            isinstance(branches, list)
            and branches
            and all(isinstance(b, dict) and b and set(b) <= {"required"} for b in branches)
        ):
            counts["G8"].update(of=1, changed=found.get("oneOf") == [])
        if "items" in schema and not _allows_array(kind):
            counts["H1"].update(of=1, changed=found.get("type") == "array")
        if isinstance(branches, list) and {} in branches:
            counts["H2"].update(of=1, changed=_empty_branch_dropped(found))
    return {key: {"of": c["of"], "changed": c["changed"]} for key, c in counts.items()}


def _allows_array(kind: Any) -> bool:
    """``type: array``, or a 3.1 type list with array in it (whose null becomes G2)."""
    return kind == "array" or (isinstance(kind, list) and "array" in kind)


def _empty_branch_dropped(found: dict[str, Any]) -> bool:
    return isinstance(found.get("oneOf"), list) and {} not in found["oneOf"]


def undo_from_input(key: str, document: Any, output: Any, original: Any) -> None:
    """Undo H1 or H2 in ``output``, schema by schema, from what the description says there."""
    for at, schema in schemas(document):
        if "$ref" in schema:
            continue
        try:
            found = internal(output, pointer.resolve(output, translate(original, output, at)))
        except (LookupError, TypeError, ValueError):
            continue
        if not isinstance(found, dict):
            continue
        if (
            key == "H1"
            and "items" in schema
            and not _allows_array(schema.get("type"))
            and found.get("type") == "array"
        ):
            if "type" in schema:
                found["type"] = schema["type"]
            else:
                del found["type"]
        if (
            key == "H2"
            and isinstance(schema.get("oneOf"), list)
            and {} in schema["oneOf"]
            and _empty_branch_dropped(found)
        ):
            found["oneOf"] = [{}, *found["oneOf"]]
            if "nullable" not in schema:
                found.pop("nullable", None)


def attribute(
    document: Any,
    output: Any,
    oas: str,
    pairs_: list[tuple[str, Any]],
    original: Any,
    rejects_valid: list[int],
    accepts_invalid: list[int],
) -> list[dict[str, Any]]:
    """As study.attribute: which single undo makes each disagreement match the reference."""
    import copy

    disagreements = [(i, True) for i in rejects_valid] + [(i, False) for i in accepts_invalid]
    if not disagreements:
        return []
    variants = {}
    for key, name in CHANGES.items():
        changed = copy.deepcopy(output)
        if key in CAUSES_FROM_INPUT:
            undo_from_input(key, document, changed, original)
        else:
            CAUSES[name](changed)
        variants[key] = (changed, DocumentValidator(changed, oas))
    found = []
    for index, want in disagreements:
        target, instance = pairs_[index]
        explained = [
            key
            for key, (changed, validator) in variants.items()
            if accepts(validator, translate(original, changed, target), instance) == want
        ]
        found.append(
            {"example": index, "pointer": target, "reference_accepts": want, "explained_by": explained}
        )
    return found


CAUSES_FROM_INPUT = {"H1", "H2"}


def recount(args: argparse.Namespace) -> None:
    """Recompute the generator's changes and their attribution from the saved outputs.

    No tool is run again; the counts follow the current CHANGES.
    """
    path = args.work / "descriptions.jsonl"
    rows = read(path)
    for row in rows:
        result = row.get("resolve", {}).get(GENERATOR)
        if not result or "error" in result:
            continue
        document = load(str(args.root / row["id"] / "openapi.yaml"))
        saved = args.work / "outputs" / "resolve" / GENERATOR / f"{row['id'].replace('/', '__')}.json.gz"
        with gzip.open(saved, "rt", encoding="utf-8") as handle:
            output = json.load(handle)["document"]

        def original(at: str, document: Any = document) -> Any:
            return internal(document, pointer.resolve(document, at))

        result["changes"] = changes(document, output, row["oas"], original)
        result["attribution"] = attribute(
            document,
            output,
            row["oas"],
            examples(document),
            original,
            result["rejects_valid"],
            result["accepts_invalid"],
        )
    replacement = path.with_suffix(".recount")
    replacement.write_text("".join(json.dumps(r) + "\n" for r in rows))
    replacement.replace(path)


# Measure 4


def codegen(out: Path, tool: Tool, path: Path, row: dict[str, Any]) -> dict[str, Any]:
    """Generate and import the Python client; load each valid component example (measure 4).

    The client is generated for every description; examples are loaded where measure 4 has any.
    """
    requested = probes(load(str(path)), row["oas"])
    output = invoke(
        tool, {"kind": "codegen", "entry": str(path), "probes": requested}, timeout=CODEGEN_SECONDS
    )
    save(out, "codegen", tool.name, row["id"], output)
    result: dict[str, Any] = {"examples": sum(len(p["instances"]) for p in requested)}
    if not isinstance(output.get("results"), list):
        error = str(output.get("error", "no results"))
        # The adapter raises RuntimeError only when the generator exits with an error; any other
        # exception comes from importing the generated package.
        stage: dict[str, Any]
        if error.startswith("timed out"):
            stage = {"generates": None, "imports": None}
        elif error.startswith("RuntimeError: "):
            stage = {"generates": False, "imports": None, "cause": diagnose("python", path)}
        else:
            stage = {"generates": True, "imports": False}
        return {**result, **stage, "error": error[:300]}
    failures = [
        {"model": probe["model"], "instance": index, "error": error}
        for probe, errors in zip(requested, output["results"], strict=True)
        for index, error in enumerate(errors)
        if error is not None
    ]
    no_class = [f for f in failures if f["error"].startswith("no model named")]
    return {
        **result,
        "generates": True,
        "imports": True,
        "no_class": len(no_class),
        "failures": [f for f in failures if f not in no_class],
    }


def diagnose(generator: str, path: Path) -> str | None:
    """The exception that stopped openapi-generator, which the adapter's first ERROR line may hide.

    Runs the generator again as the adapter does and keeps the first exception line.
    """
    import tempfile

    from oasbench.adapters.openapi_generator import JAR, PACKAGE

    options = {
        "openapi": [],
        "python": [
            "--additional-properties",
            f"packageName={PACKAGE}",
            "--global-property",
            "models,supportingFiles,modelDocs=false,modelTests=false",
        ],
    }[generator]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            done = subprocess.run(
                [
                    "java",
                    "-jar",
                    str(JAR),
                    "generate",
                    "-g",
                    generator,
                    "-i",
                    str(path),
                    "-o",
                    tmp,
                    "--skip-validate-spec",
                    *options,
                ],
                capture_output=True,
                text=True,
                timeout=CODEGEN_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return None
    lines = (done.stdout + done.stderr).splitlines()
    found = [line for line in lines if "Exception" in line and not line.startswith("\tat ")]
    return found[0][:300] if found else None


# oasdiff loading (e)


def oasdiff_loads(binary: str, path: Path) -> dict[str, Any]:
    """Whether ``oasdiff breaking`` reads the description (compared with itself)."""
    try:
        done = subprocess.run(
            [binary, "breaking", str(path), str(path), "--format", "json"],
            capture_output=True,
            text=True,
            timeout=TOOL_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"loads": None, "error": f"timed out after {TOOL_SECONDS} s"}
    if done.returncode == 0:
        try:
            json.loads(done.stdout or "[]")
            return {"loads": True}
        except json.JSONDecodeError:
            pass
    lines = (done.stderr or done.stdout).strip().splitlines() or [f"exit status {done.returncode}"]
    return {"loads": False, "error": lines[-1].replace(str(path.parent), "<dir>")[:300]}


# One description


@dataclass(frozen=True)
class Selection:
    """Which tools to run: the tool list, a subset of it, and whether to add the fix-branch builds."""

    tools_file: Path
    tools_dir: Path
    only: frozenset[str] = frozenset()
    released_only: bool = False

    def tools(self) -> list[Tool]:
        return [
            t for t in load_tools(self.tools_file, self.tools_dir) if not self.only or t.name in self.only
        ]

    def binary(self, tool: str) -> str | None:
        """The released binary of a diff tool, as its adapter command names it."""
        found = [t.command[-1] for t in self.tools() if t.name == tool]
        return found[0] if found else None

    def build(self, key: str) -> str | None:
        """A fix-branch or library build from BUILDS, unless only released tools are run."""
        return (
            None
            if self.released_only
            else str(self.tools_dir.resolve() / "study-builds" / "bin" / BUILDS[key])
        )


def measure(root: Path, out: Path, selection: Selection, path: Path) -> dict[str, Any]:
    started = time.monotonic()
    row = scan(root, path)
    row = {"record": "description", "sector": SECTOR.get(row["provider"]), **row}
    try:
        info = load(str(path)).get("info") or {}
        row["title"] = info.get("title")
    except Exception:  # the scan has recorded why it cannot be read
        pass
    tools = selection.tools()
    loads = {}
    if released := selection.binary("oasdiff"):
        loads["released"] = oasdiff_loads(released, path)
    if released and (fixed := selection.build("oasdiff-yaml3-fix")):
        loads["yaml3_fix"] = oasdiff_loads(fixed, path)
    if loads:
        row["oasdiff_load"] = loads
    if "constructs" in row:  # parsed, 3.x or not
        if not row["oas"].startswith("3."):
            return {**row, "skipped": f"OAS {row['oas']}"}
        resolvers = [t for t in tools if "resolve" in t.kinds]
        if resolvers:
            row["resolve"] = resolve_all(out, resolvers, path, row)
        for generator in (t for t in tools if t.name == GENERATOR):
            row["codegen"] = codegen(out, generator, path, row)
    row["seconds"] = round(time.monotonic() - started, 1)
    return row


def read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line] if path.exists() else []


def run(args: argparse.Namespace) -> None:
    out: Path = args.work
    out.mkdir(parents=True, exist_ok=True)
    rows = read(out / "descriptions.jsonl")
    done = {r["id"] for r in rows if r["record"] == "description"}
    providers = args.provider or [p for group in SECTORS.values() for p in group]
    missing = [p for p in providers if not (args.root / p).is_dir()]
    recorded = {r["provider"] for r in rows if r["record"] == "missing"}
    with (out / "descriptions.jsonl").open("a") as handle:
        for provider in missing:  # a provider can leave a newer snapshot; it is recorded, not fatal
            print(f"not in the corpus: {provider}", flush=True)
            if provider not in recorded:
                handle.write(
                    json.dumps(
                        {
                            "record": "missing",
                            "id": provider,
                            "provider": provider,
                            "sector": SECTOR.get(provider),
                        }
                    )
                    + "\n"
                )
    providers = [p for p in providers if p not in missing]
    paths = [
        p
        for p in descriptions(args.root, providers)
        if "/".join(p.parent.relative_to(args.root).parts) not in done
    ]
    print(f"{len(paths)} descriptions left", flush=True)
    selection = selected(args)
    start = time.monotonic()
    with Pool(args.jobs, maxtasksperchild=5) as pool, (out / "descriptions.jsonl").open("a") as handle:
        jobs = [pool.apply_async(measure, (args.root, out, selection, p)) for p in paths]
        for path, job in zip(paths, jobs, strict=True):
            remaining = args.budget - (time.monotonic() - start)
            if remaining <= 0:
                break
            try:
                row = job.get(timeout=None if remaining == float("inf") else remaining)
            except TimeoutError:
                break
            except Exception as exc:  # recorded so it is not retried forever
                parts = path.parent.relative_to(args.root).parts
                row = {
                    "record": "description",
                    "id": "/".join(parts),
                    "provider": parts[0],
                    "sector": SECTOR.get(parts[0]),
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                }
            handle.write(json.dumps(row) + "\n")
            handle.flush()
            print(f"{time.monotonic() - start:7.0f}s {row['id']} {row.get('seconds')}", flush=True)
        pool.terminate()


def selected(args: argparse.Namespace) -> Selection:
    return Selection(args.tools_file, args.tools_dir, frozenset(args.tool or ()), args.released_only)


# Measure 5 and openapi-changes' counts (f)


def breaking_count(binary: str, old: str, new: str) -> dict[str, Any]:
    """openapi-changes' breaking and total change counts for one pair."""
    try:
        done = subprocess.run(
            [binary, "report", "--no-logo", old, new],
            capture_output=True,
            text=True,
            timeout=TOOL_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {TOOL_SECONDS} s"}
    try:
        report = json.loads(done.stdout)
    except json.JSONDecodeError:
        lines = done.stderr.strip().splitlines() or [f"exit status {done.returncode}"]
        return {"error": lines[-1][:300]}
    summary = report.get("reportSummary") or {}
    return {
        "breaking": sum(s.get("breakingChanges", 0) for s in summary.values()),
        "total": sum(s.get("totalChanges", 0) for s in summary.values()),
    }


def compare_pair(root: Path, selection: Selection, older: str, newer: str) -> dict[str, Any]:
    old, new = str(root / older / "openapi.yaml"), str(root / newer / "openapi.yaml")
    body = {"kind": "diff", "old": old, "new": new}
    runs = [(t.name, t) for t in selection.tools() if "diff" in t.kinds]
    if (oasdiff := dict(runs).get("oasdiff")) and (fixed := selection.build("oasdiff-yaml3-fix")):
        runs.append(
            (
                "oasdiff-yaml3-fix",
                Tool(
                    "oasdiff",
                    "oasdiff",
                    "1.33.0+yaml3-fix",
                    frozenset({"diff"}),
                    (*oasdiff.command[:-1], fixed),
                ),
            )
        )
    verdicts = {}
    for name, tool in runs:
        output = invoke(tool, body, timeout=TOOL_SECONDS)
        verdicts[name] = output["breaking"] if isinstance(output.get("breaking"), bool) else None
        if verdicts[name] is None:
            verdicts[f"{name}-error"] = str(output.get("error"))[:300]
    counts = {}
    if released := selection.binary("openapi-changes"):
        counts["released"] = breaking_count(released, old, new)
        for key in ("oc-lo-v0.41.6", "oc-lo-v0.41.7", "oc-lo-fix-668"):
            if build := selection.build(key):
                counts[key.removeprefix("oc-")] = breaking_count(build, old, new)
    provider = older.split("/")[0]
    return {
        "record": "pair",
        "provider": provider,
        "sector": SECTOR.get(provider),
        "api": older.rsplit("/", 1)[0],
        "old": older,
        "new": newer,
        "breaking": verdicts,
        "openapi_changes_breaking": counts,
    }


def run_pairs(args: argparse.Namespace) -> None:
    rows = [r for r in read(args.work / "descriptions.jsonl") if r["record"] == "description"]
    todo = pairs(rows)
    done = {(r["old"], r["new"]) for r in read(args.work / "pairs.jsonl")}
    todo = [p for p in todo if p not in done]
    print(f"{len(todo)} pairs left", flush=True)
    selection = selected(args)
    with ThreadPoolExecutor(args.jobs) as pool, (args.work / "pairs.jsonl").open("a") as handle:
        for result in pool.map(lambda pair: compare_pair(args.root, selection, *pair), todo):
            handle.write(json.dumps(result) + "\n")
            handle.flush()
            print(result["old"], "->", result["new"], flush=True)


# A path to the corpus, absolute or relative, up to its APIs directory; it starts after a space,
# a quote (escaped as \" in JSON) or the start of the string.
_LOCAL_PATH = re.compile(r"(?:file://)?[^\s\"'\\]*/APIs/")


def export(args: argparse.Namespace) -> None:
    """Rows sorted by id, with local paths to the corpus written as ``<APIs>/``."""
    rows = sorted(read(args.work / "descriptions.jsonl"), key=lambda r: r["id"])
    rows += sorted(read(args.work / "pairs.jsonl"), key=lambda r: (r["old"], r["new"]))
    lines = (_LOCAL_PATH.sub("<APIs>/", json.dumps(r, sort_keys=True)) + "\n" for r in rows)
    args.output.write_text("".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "pairs"):
        command = commands.add_parser(name)
        command.add_argument("root", type=Path)
        command.add_argument("work", type=Path)
        command.add_argument("--jobs", type=int, default=max((os.cpu_count() or 2) // 2, 1))
        command.add_argument("--tools-dir", type=Path, default=Path(os.environ.get("OAC_TOOLS", ".tools")))
        command.add_argument("--tools-file", type=Path, default=Path("tools.json"))
        command.add_argument("--tool", action="append", help="run only this tool (repeatable)")
        command.add_argument("--released-only", action="store_true", help="skip the fix-branch builds")
        if name == "run":
            command.add_argument("--budget", type=float, default=float("inf"))
            command.add_argument("--provider", action="append")
    command = commands.add_parser("recount")
    command.add_argument("root", type=Path)
    command.add_argument("work", type=Path)
    command = commands.add_parser("export")
    command.add_argument("work", type=Path)
    command.add_argument("output", type=Path)
    command = commands.add_parser("report")
    command.add_argument("data", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        run(args)
    elif args.command == "pairs":
        run_pairs(args)
    elif args.command == "recount":
        recount(args)
    elif args.command == "export":
        export(args)
    else:
        from study.providers_report import report

        print(report(args.data))


if __name__ == "__main__":
    main()
