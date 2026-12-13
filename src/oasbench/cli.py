"""Command-line interface: ``oasbench {list,validate,run,check-citations,check-model}``."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from oasbench import model
from oasbench.cases import CaseError, iter_case_dirs, load_case, load_cases
from oasbench.citations import missing_quotes
from oasbench.runner import load_tools, run
from oasbench.scorecard import Scorecard, render_markdown, render_text


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oasbench", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="repository root (default: .)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the cases")
    commands.add_parser("validate", help="check every case.json")
    run_parser = commands.add_parser("run", help="run tools on cases and print a scorecard")
    run_parser.add_argument("--tool", action="append", help="run only this tool (repeatable)")
    run_parser.add_argument("--only", default="", help="run only cases whose id contains this text")
    run_parser.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    run_parser.add_argument("--tools-dir", type=Path, default=Path(os.environ.get("OAC_TOOLS", ".tools")))
    run_parser.add_argument("--tools-file", type=Path, help="tool list to use instead of <root>/tools.json")
    run_parser.add_argument("--json", type=Path, help="write the scorecard as JSON")
    run_parser.add_argument("--markdown", type=Path, help="write the scorecard as Markdown")
    citations = commands.add_parser("check-citations", help="check quotes against the specification")
    citations.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "oasbench")
    model_parser = commands.add_parser(
        "check-model", help="check the changes diff cases name against the OpenAPI Changes Model"
    )
    model_parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "oasbench")
    model_parser.add_argument("--commit", default=model.COMMIT, help="model commit (default: the pinned one)")
    args = parser.parse_args(argv)
    cases_root = args.root / "cases"

    if args.command == "validate":
        return _validate(cases_root)
    try:
        cases = load_cases(cases_root)
    except CaseError as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.command == "check-citations":
        problems = list(missing_quotes(cases, args.cache))
        print("\n".join(problems) or f"all quotes found in {len(cases)} cases")
        return 1 if problems else 0
    if args.command == "check-model":
        loaded = model.load(args.cache, args.commit)
        problems = list(model.problems(cases, loaded))
        named = sum(1 for case in cases if case.changes)
        print("\n".join(problems) or f"{named} diff cases agree with the model ({loaded.generated_from})")
        return 1 if problems else 0
    if args.command == "list":
        for case in cases:
            print(f"{case.id:<56} {case.status:<9} {case.oas}  {case.title}")
        return 0

    tools = load_tools(args.tools_file or args.root / "tools.json", args.tools_dir)
    if args.tool:
        unknown = set(args.tool) - {t.name for t in tools}
        if unknown:
            print(f"unknown tool: {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        tools = [t for t in tools if t.name in args.tool]
    cases = [c for c in cases if args.only in c.id]
    scorecard = Scorecard(datetime.date.today().isoformat(), tools, cases, run(cases, tools, args.jobs))
    print(render_text(scorecard))
    if args.json:
        args.json.write_text(json.dumps(scorecard.to_dict(), indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.write_text(render_markdown(scorecard), encoding="utf-8")
    return 1 if scorecard.failed() else 0


def _validate(cases_root: Path) -> int:
    errors = 0
    directories = list(iter_case_dirs(cases_root))
    for directory in directories:
        try:
            load_case(directory)
        except CaseError as exc:
            errors += 1
            print(exc, file=sys.stderr)
    print(f"{len(directories) - errors} of {len(directories)} cases are valid")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
