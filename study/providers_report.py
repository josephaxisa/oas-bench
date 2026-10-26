"""Summary tables for the provider study, from its exported JSON lines (study.providers export).

    python -m study.providers report <providers.jsonl>

Every number is printed with its denominator. Results from released tools and from fix-branch builds
are kept in separate columns.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from study.diffs import _NUMERIC as NUMERIC
from study.providers import CHANGES, GENERATOR, SECTORS
from study.report import CONSTRUCTS, table

RESOLVERS = ["swagger-parser", "readme-openapi-parser", "redocly", "prance", GENERATOR]
NO_EFFECT = "no effect"
# Codes for what a released tool does wrong on a provider's descriptions (see RESULTS-providers.md).
FINDINGS = {
    "R": "a resolver's output disagrees with the reference on an example",
    "RE": "a resolver fails on the description for a reason of its own",
    **{
        key: f"openapi-generator: {name}" + (" (single file)" if key == "G7" else "")
        for key, name in CHANGES.items()
    },
    "CG": "Python client does not generate",
    "CI": "Python client does not import",
    "CL": "a valid example does not load in the Python client",
    "Y": "oasdiff 1.33.0 cannot load the description",
    "D": "oasdiff and openapi-changes disagree on a version pair",
}


def read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def measured(row: dict[str, Any]) -> bool:
    return "resolve" in row


def frac(part: int, whole: int) -> str:
    return f"{part} of {whole}"


class Provider:
    def __init__(self, name: str, rows: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> None:
        self.name, self.rows, self.pairs = name, rows, pairs
        self.done = [r for r in rows if measured(r)]

    # Released-tool findings, as codes, with the number of descriptions or pairs behind each.
    def findings(self) -> Counter[str]:
        found: Counter[str] = Counter()
        for row in self.done:
            codes = set()
            for tool, result in row["resolve"].items():
                if "error" in result:
                    if failure_cause(tool, result["error"])[1] == "tool":
                        codes.add("RE")
                elif result["rejects_valid"] or result["accepts_invalid"]:
                    codes.add("R")
                if tool == GENERATOR and "changes" in result:
                    codes |= {key for key, c in result["changes"].items() if c["changed"]}
            codegen = row.get("codegen", {})
            if codegen.get("generates") is False:
                codes.add("CG")
            if codegen.get("imports") is False:
                codes.add("CI")
            if any(load_cause(row["id"], f)[1] == "tool" for f in codegen.get("failures", [])):
                codes.add("CL")
            found.update(codes)
        found["Y"] = sum(1 for r in self.rows if load_failure(r) == "yaml")
        found["D"] = sum(1 for p in self.pairs if disagree(p))
        return +found

    def resolver_errors(self, tool: str) -> list[dict[str, Any]]:
        return [r for r in self.done if "error" in r["resolve"].get(tool, {})]


# Why a resolver failed, by a fragment of its error. "description" causes are faults of the
# description, not of the tool: prance's validation step applies OpenAPI's rule that a default
# "MUST conform to the defined type", and the root object's allowed fields.
CAUSES = [
    ("prance", "Recursion reached limit", "recursion limit of 1 (res-008)", "tool"),
    ("prance", "%7B", "percent-encoded { or } in a reference (res-010)", "tool"),
    (
        "prance",
        'Object at "/paths" does not contain key',
        "percent-encoded { or } in a reference (res-010)",
        "tool",
    ),
    ("prance", "has no attribute 'decode'", "a property named $ref read as a reference (P1)", "tool"),
    ("prance", "ValidationError", "validation rejects the description", "description"),
    ("prance", "ScannerError", "YAML parse error", "tool"),
    ("prance", "DuplicateKey", "duplicate YAML mapping key", "description"),
    (
        GENERATOR,
        "exceeds the limit: 3145728 code points",
        "YAML larger than SnakeYAML's 3 MiB code-point limit",
        "tool",
    ),
    (None, "timed out", "timed out", "tool"),
]


def failure_cause(tool: str, error: str) -> tuple[str, str]:
    """(cause, "tool" or "description") for a resolver error."""
    for who, fragment, cause, fault in CAUSES:
        if who in (None, tool) and fragment in error:
            return cause, fault
    return "other: " + error[:100], "tool"


# Why the Python client failed, by a fragment of the generator's exception or the import error.
CLIENT_CAUSES = [
    ("exceeds the limit: 3145728 code points", "YAML larger than SnakeYAML's 3 MiB code-point limit"),
    ("not yet supported in getPydanticType", "Codegen Property not yet supported in getPydanticType"),
    ("ModuleNotFoundError", "imports a model module it did not write"),
    ("NameError", "refers to a class it did not define"),
    ("job_type_id.py", "enum class written with an empty base: class JobTypeID(, Enum)"),
    ("credentials.py", "a pattern containing a quote breaks the string literal it is written in"),
    (
        "repos_update_information_about_pages_site_request_source.py",
        "enum member names written with quotes: NUMBER_'ghMINUS_pages'",
    ),
    ("cannot be parametrized", "a schema named List shadows typing.List"),
    ("PydanticSchemaGenerationError", "a field annotated NoneType"),
]
# Failed loads classified by hand from the regenerated client's full error
# (study/evidence/providers/output/load-failures.txt); the rows keep only its first line.
LOAD_FAULTS = {
    ("amazonaws.com/organizations/2016-11-28", "ListAccountsResponse"): "date-time example not RFC 3339",
    ("amazonaws.com/organizations/2016-11-28", "CancelHandshakeResponse"): "date-time example not RFC 3339",
    ("amazonaws.com/organizations/2016-11-28", "AcceptHandshakeResponse"): "date-time example not RFC 3339",
    ("amazonaws.com/securityhub/2018-10-26", "GetFindingHistoryResponse"): "date-time example not RFC 3339",
    ("amazonaws.com/servicediscovery/2017-03-14", "GetServiceResponse"): "date-time example not RFC 3339",
    ("amazonaws.com/servicediscovery/2017-03-14", "GetNamespaceResponse"): "date-time example not RFC 3339",
    ("amazonaws.com/streams.dynamodb/2012-08-10", "DescribeStreamOutput"): "date-time example not RFC 3339",
}


def client_cause(codegen: dict[str, Any]) -> str:
    error = str(codegen.get("cause") or codegen.get("error", ""))
    for fragment, cause in CLIENT_CAUSES:
        if fragment in error:
            return cause
    return "other: " + error[:100]


def load_cause(row_id: str, failure: dict[str, Any]) -> tuple[str, str]:
    """(cause, "tool" or "description") for a valid example the client did not load."""
    if (row_id, failure["model"]) in LOAD_FAULTS:
        return LOAD_FAULTS[(row_id, failure["model"])], "description"
    if "must validate the regular expression" in failure["error"] or (
        failure["error"].startswith("ValidationError: 1 validation error for")
        and failure["model"].endswith(("Resource", "Response"))
        and row_id.startswith("twinehealth.com")
    ):
        return "pattern starting with / read as /literal/flags (G3)", "tool"
    if failure["error"].startswith("NameError"):
        return "refers to a class it did not define", "tool"
    return "other: " + failure["error"][:100], "tool"


def load_failure(row: dict[str, Any], build: str = "released") -> str | None:
    """Why oasdiff did not load the description, or None if it did.

    "yaml": oasdiff's YAML parser rejects a file the reference's YAML loaders read (a finding).
    "unparseable": the reference cannot read it either. "schema field of the wrong type": a
    description fault, such as a 3.1 schema's ``examples`` written as an object, not an array.
    "duplicate path": paths identical up to template names, which OpenAPI says MUST NOT exist;
    oasdiff refuses them, correctly.
    """
    result = row.get("oasdiff_load", {}).get(build, {"loads": True})  # not run counts as no failure
    if result["loads"]:
        return None
    error = str(result.get("error", ""))
    if "duplicate endpoint" in error:
        return "duplicate path"
    if "cannot parse" in row.get("skipped", ""):
        return "unparseable"
    if "yaml: line" in error:
        return "yaml"
    if "cannot unmarshal" in error:
        return "schema field of the wrong type"
    return "other: " + error[:80]


def disagree(pair: dict[str, Any]) -> bool:
    verdicts = pair["breaking"]
    return None not in (verdicts["oasdiff"], verdicts["openapi-changes"]) and (
        verdicts["oasdiff"] != verdicts["openapi-changes"]
    )


def providers(rows: list[dict[str, Any]]) -> dict[str, Provider]:
    descriptions = defaultdict(list)
    pairs = defaultdict(list)
    for row in rows:
        if row["record"] == "description":
            descriptions[row["provider"]].append(row)
        elif row["record"] == "pair":
            pairs[row["provider"]].append(row)
    names = [name for group in SECTORS.values() for name in group]
    return {name: Provider(name, descriptions[name], pairs[name]) for name in names}


def why(provider: Provider) -> str:
    reasons = Counter(r.get("skipped") or r.get("error") or "no description" for r in provider.rows)
    return ", ".join(f"{n} {reason}" for reason, n in reasons.items()) or "no description in the corpus"


def coverage(found: dict[str, Provider]) -> str:
    rows = [r for p in found.values() for r in p.rows]
    skipped = Counter(r.get("skipped", "").split(":")[0] for r in rows if not measured(r))
    versions = Counter(r["oas"][:3] for r in rows if measured(r))
    return (
        f"{len(found)} providers, {len(rows)} description files. Measured: "
        f"{sum(versions.values())} ({', '.join(f'{n} OAS {v}' for v, n in sorted(versions.items()))}). "
        f"Not measured: {', '.join(f'{n} {reason}' for reason, n in skipped.most_common()) or 'none'}."
    )


def sectors(found: dict[str, Provider]) -> str:
    out = []
    for sector, names in SECTORS.items():
        group = [found[n] for n in names]
        affected = [p for p in group if p.findings()]
        codes: Counter[str] = Counter()
        for p in affected:
            codes.update(p.findings().keys())
        unaffected = [p.name for p in group if p.done and not p.findings()]
        out.append(
            f"#### {sector}\n\n"
            + table(
                [
                    "Providers checked",
                    "Affected by at least one finding (released tools)",
                    "Findings (providers)",
                ],
                [
                    [
                        len(group),
                        frac(len(affected), len(group)),
                        ", ".join(
                            f"{c} ({n})"
                            for c, n in sorted(codes.items(), key=lambda kv: list(FINDINGS).index(kv[0]))
                        )
                        or NO_EFFECT,
                    ]
                ],
            )
            + "\n\n"
            + table(
                ["Provider", "Descriptions measured", "Findings (descriptions or pairs)"],
                [
                    [
                        p.name,
                        frac(len(p.done), len(p.rows)),
                        ", ".join(
                            f"{c} {n}"
                            for c, n in sorted(
                                p.findings().items(), key=lambda kv: list(FINDINGS).index(kv[0])
                            )
                        )
                        or (NO_EFFECT if p.done else "not measured"),
                    ]
                    for p in group
                ],
            )
            + f"\n\nUnaffected: {', '.join(unaffected) or 'none'}."
            + "".join(f" Not measured: {p.name} ({why(p)})." for p in group if not p.done)
        )
    return "\n\n".join(out)


def totals(found: dict[str, Provider]) -> str:
    """Per finding: providers and descriptions (or pairs) affected, over all sectors."""
    measured = [p for p in found.values() if p.done]
    rows = []
    for code, meaning in FINDINGS.items():
        hit = [(p, p.findings().get(code, 0)) for p in measured if p.findings().get(code)]
        unit = "pairs" if code == "D" else "descriptions"
        # oasdiff loading ran on every file; the other measures on the measured descriptions
        whole = {"D": sum(len(p.pairs) for p in measured), "Y": sum(len(p.rows) for p in measured)}.get(
            code, sum(len(p.done) for p in measured)
        )
        rows.append(
            [
                code,
                meaning,
                frac(len(hit), len(measured)),
                f"{frac(sum(n for _, n in hit), whole)} {unit}",
                ", ".join(p.name for p, _ in hit) or NO_EFFECT,
            ]
        )
    affected = [p for p in measured if p.findings()]
    return (
        f"Providers with at least one finding from a released tool: {frac(len(affected), len(measured))} "
        f"providers with a measured description.\n\n"
        + table(["Code", "Finding (released tools)", "Providers", "Affected", "Which"], rows)
    )


def constructs(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        used = [
            f"{label} {frac(sum(1 for r in p.done if r['constructs'].get(key)), len(p.done))}"
            for key, label in CONSTRUCTS.items()
            if any(r["constructs"].get(key) for r in p.done)
        ]
        rows.append([p.name, "; ".join(used) or "none of them"])
    return table(["Provider", "Constructs used (descriptions using it, of descriptions measured)"], rows)


def examples(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        counts: Counter[str] = Counter()
        for r in p.done:
            counts.update(r["examples"])
        total = sum(counts.values())
        with_examples = [r for r in p.done if sum(r["examples"].values())]
        with_rejected = sum(1 for r in with_examples if r["examples"]["invalid"])
        rows.append(
            [
                p.name,
                frac(counts["invalid"], total)
                if counts["invalid"]
                else (NO_EFFECT if total else "no examples"),
                counts["uncheckable"],
                frac(with_rejected, len(with_examples)) if with_examples else "-",
            ]
        )
    return table(
        [
            "Provider",
            "Examples rejected by their own schema",
            "Not evaluated",
            "Descriptions with a rejected example",
        ],
        rows,
    )


def resolvers(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        cells = [p.name]
        for tool in RESOLVERS:
            ran = [
                r["resolve"][tool]
                for r in p.done
                if tool in r["resolve"] and "error" not in r["resolve"][tool]
            ]
            errors = len(p.resolver_errors(tool))
            compared = sum(x["compared"] for x in ran)
            wrong = sum(len(x["rejects_valid"]) + len(x["accepts_invalid"]) for x in ran)
            parts = []
            if wrong:
                parts.append(f"{frac(wrong, compared)} examples disagree")
            if errors:
                parts.append(f"fails on {frac(errors, len(p.done))}")
            cells.append("; ".join(parts) or (NO_EFFECT if p.done else "-"))
        rows.append(cells)
    return table(["Provider", *RESOLVERS], rows)


def resolver_failures(found: dict[str, Provider]) -> str:
    causes: Counter[tuple[str, str, str]] = Counter()
    where: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for p in found.values():
        for row in p.done:
            for tool, result in row["resolve"].items():
                if "error" in result:
                    key = (tool, *failure_cause(tool, result["error"]))
                    causes[key] += 1
                    where[key].add(p.name)
    rows = [
        [tool, cause, fault, n, ", ".join(sorted(where[(tool, cause, fault)]))]
        for (tool, cause, fault), n in sorted(causes.items(), key=lambda kv: (kv[0][0], -kv[1]))
    ]
    return table(["Tool", "Cause", "Fault of", "Descriptions", "Providers"], rows)


def generator(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        results = [r["resolve"][GENERATOR] for r in p.done if "changes" in r["resolve"].get(GENERATOR, {})]
        cells = [p.name]
        for key in CHANGES:
            changed = sum(x["changes"][key]["changed"] for x in results)
            of = sum(x["changes"][key]["of"] for x in results)
            descriptions = sum(1 for x in results if x["changes"][key]["changed"])
            cells.append(
                f"{frac(changed, of)} schemas in {descriptions} descriptions"
                if changed
                else (NO_EFFECT if of else "-")
            )
        explained: Counter[str] = Counter()
        for x in results:
            for item in x.get("attribution", []):
                explained.update(item["explained_by"] or ["unexplained"])
        total = sum(len(x["rejects_valid"]) + len(x["accepts_invalid"]) for x in results)
        cells.append(", ".join(f"{k} {n}" for k, n in explained.items()) + f" (of {total})" if total else "-")
        rows.append(cells)
    return table(["Provider", *(f"{k}: {v}" for k, v in CHANGES.items()), "Disagreements explained by"], rows)


def clients(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        cg = [r["codegen"] for r in p.done]
        tried = sum(c.get("examples", 0) - c.get("no_class", 0) for c in cg if c.get("imports"))
        failed = sum(len(c.get("failures", [])) for c in cg)
        rows.append(
            [
                p.name,
                frac(sum(1 for c in cg if c.get("generates") is True), len(cg)),
                frac(
                    sum(1 for c in cg if c.get("imports") is True),
                    sum(1 for c in cg if c.get("generates") is True),
                ),
                sum(1 for c in cg if c.get("generates") is None),
                frac(failed, tried) if tried else "-",
            ]
        )
    return table(
        [
            "Provider",
            "Client generates",
            "Generated client imports",
            "Timed out",
            "Valid component examples that fail to load",
        ],
        rows,
    )


def client_failures(found: dict[str, Provider]) -> str:
    causes: Counter[tuple[str, str, str]] = Counter()
    where: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for p in found.values():
        for row in p.done:
            codegen = row["codegen"]
            keys = []
            if codegen.get("generates") is False:
                keys.append(("does not generate", client_cause(codegen), "tool"))
            elif codegen.get("imports") is False:
                keys.append(("does not import", client_cause(codegen), "tool"))
            keys += [
                ("example does not load", *load_cause(row["id"], f)) for f in codegen.get("failures", [])
            ]
            for key in keys:
                causes[key] += 1
                where[key].add(p.name)
    rows = [[*key, n, ", ".join(sorted(where[key]))] for key, n in causes.most_common()]
    return table(["Outcome", "Cause", "Fault of", "Count", "Providers"], rows)


def oasdiff(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        cells = [p.name, len(p.rows)]
        for build in ("released", "yaml3_fix"):
            reasons = Counter(load_failure(r, build) for r in p.rows)
            loads = reasons.pop(None, 0)
            cells.append(frac(loads, len(p.rows)) + "".join(f"; {why} {n}" for why, n in reasons.items()))
        cells.append(NO_EFFECT if all(load_failure(r) is None for r in p.rows) and p.rows else "")
        rows.append(cells)
    return table(
        ["Provider", "Descriptions", "Loads: yaml3 v0.0.14 (released)", "Loads: yaml3 fix branch", ""], rows
    )


def pairs(found: dict[str, Provider]) -> str:
    rows = []
    for p in found.values():
        if not p.pairs:
            continue
        verdicts = Counter(
            (label(x["breaking"]["oasdiff"]), label(x["breaking"]["openapi-changes"])) for x in p.pairs
        )
        fixed = Counter(label(x["breaking"].get("oasdiff-yaml3-fix")) for x in p.pairs)
        counts = []
        for build in ("released", "lo-v0.41.6", "lo-v0.41.7", "lo-fix-668"):
            values = [x["openapi_changes_breaking"][build] for x in p.pairs]
            ok = [v["breaking"] for v in values if "breaking" in v]
            cell = f"{sum(ok)} in {frac(len(ok), len(values))} pairs read"
            if build != "released":
                differ = sum(
                    1
                    for x in p.pairs
                    if "breaking" in x["openapi_changes_breaking"][build]
                    and x["openapi_changes_breaking"][build]["breaking"]
                    != x["openapi_changes_breaking"]["released"].get("breaking")
                )
                cell += f"; {differ} pairs differ from the release"
            counts.append(cell)
        rows.append(
            [
                p.name,
                len(p.pairs),
                "; ".join(f"{a} / {b}: {n}" for (a, b), n in verdicts.most_common()),
                "; ".join(f"{v}: {n}" for v, n in fixed.most_common()),
                *counts,
            ]
        )
    return table(
        [
            "Provider",
            "Pairs",
            "oasdiff 1.33.0 / openapi-changes 0.2.12 (released)",
            "oasdiff 1.33.0 + yaml3 fix branch",
            "openapi-changes 0.2.12 release (libopenapi v0.41.6)",
            "0.2.12 built with libopenapi v0.41.6",
            "with v0.41.7",
            "with the #668 branch (fix)",
        ],
        rows,
    )


def versions(found: dict[str, Provider]) -> str:
    """Providers with an API in two or more versions, and how many of those measure 5 pairs."""
    rows = []
    for p in found.values():
        by_api: dict[str, list[str]] = defaultdict(list)
        for row in p.done:
            by_api[row["api"]].append(row["version"])
        multi = {api: v for api, v in by_api.items() if len(v) > 1}
        if not multi:
            continue
        numeric = {api: [x for x in v if NUMERIC.match(x)] for api, v in multi.items()}
        paired = sum(1 for v in numeric.values() if len(v) > 1)
        left_out = sum(len(v) - len(numeric[api]) for api, v in multi.items())
        rows.append([p.name, len(multi), sum(len(v) for v in multi.values()), paired, len(p.pairs), left_out])
    return table(
        [
            "Provider",
            "APIs with two or more versions",
            "Their descriptions",
            "APIs paired",
            "Consecutive pairs",
            "Versions left out (not plain numbers, such as dates or v1beta1)",
        ],
        rows,
    )


def label(verdict: bool | None) -> str:
    return "error" if verdict is None else ("breaking" if verdict else "not breaking")


def report(path: Path) -> str:
    found = providers(read(path))
    sections = [
        ("Coverage", coverage(found)),
        ("Findings over all providers", totals(found)),
        ("By sector", sectors(found)),
        ("a. Constructs (measure 1)", constructs(found)),
        ("b. Examples against their own schemas (measure 2)", examples(found)),
        ("c. Resolver agreement (measure 3), released tools", resolvers(found)),
        ("c. Resolver failures by cause", resolver_failures(found)),
        ("c. openapi-generator 7.26.0: changes in its parsed output", generator(found)),
        ("d. openapi-generator 7.26.0 Python client (measure 4)", clients(found)),
        ("d. Python client failures by cause", client_failures(found)),
        ("e. oasdiff 1.33.0 loading", oasdiff(found)),
        ("f. Providers with two or more versions", versions(found)),
        ("f. Version pairs (measure 5) and openapi-changes breaking-change counts", pairs(found)),
    ]
    return "\n\n".join(f"### {title}\n\n{body}" for title, body in sections)
