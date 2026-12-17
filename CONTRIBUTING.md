# Contributing

oas-bench measures whether tools read OpenAPI descriptions the way the specification says. A
contribution is useful when it makes that measurement more accurate: a case for a behavior the
suite does not yet check, an adapter for a tool it does not yet run, a correction to a case or an
adapter, or a dispute of a result. [GOVERNANCE.md](GOVERNANCE.md) says how these are decided.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest ruff mypy
scripts/setup-tools.sh        # the pinned tools, into .tools
```

The setup script needs Node and npm, Go to build the kin-openapi adapter and Python 3.11 or later
for FastMCP; it skips the last two when they are missing. Running openapi-generator needs Java 11
or later.

Before opening a pull request, run:

```bash
ruff check . && ruff format --check . && mypy && pytest
oasbench validate             # every case.json is well formed
oasbench check-citations      # every quote is in the specification text
oasbench check-model          # diff cases agree with the OpenAPI Changes Model
```

## Adding a case

A case is a directory `cases/<kind>/<id>/`, described in [docs/case-format.md](docs/case-format.md).

- **One rule per case.** If a tool fails, the case should say why without further reduction.
  Keep the documents as small as the rule allows.
- **Quote the specification.** `citations` holds the exact text the expectation follows from,
  for the OAS version the documents declare. A case the quoted text settles is `normative`; a case
  that depends on a definition the specification leaves to tools (every diff case) is `derived`,
  and its `rationale` says how the expectation follows from that definition.
- **Check the expectation, not a tool.** The expectation comes from the specification, never from
  what a tool happens to do. Include instances on both sides of the rule: for a resolve probe,
  instances the schema must `accept` and must `reject`.
- **Name the change.** A diff case names the change it demonstrates by its id in the
  [OpenAPI Changes Model](https://github.com/oasdiff/openapi-changes-model), or gives only its
  `claim` when the model has no change for it yet.
- **Take the next free number** for the kind (`res-`, `gen-`, `dif-`) and a kebab-case summary.

Say in the pull request where the case came from (a specification reading, a corpus finding, a
tool's issue tracker) and what the pinned tools do on it. A case does not have to fail on any tool:
a behavior every tool gets right is still worth keeping correct.

## Adding a tool

A tool runs through an adapter: a command that reads one JSON request on stdin and prints one JSON
response on stdout. The protocol is in the docstring of
[src/oasbench/runner.py](src/oasbench/runner.py); the existing adapters under `adapters/` and
`src/oasbench/adapters/` are examples.

1. Write the adapter. Use the tool the way its documentation tells users to: its public API or
   command line, with default options unless its documentation requires an option for the input
   (as oasdiff does with `--auto-upgrade` for 3.0-to-3.1 pairs). Record any such option and its
   source in the adapter.
2. Add the tool to `tools.json` with an exact version, and its install to `scripts/setup-tools.sh`
   with the same version.
3. Run it on every case it supports (`oasbench run --tool <name>`), and check each failure against
   the tool's raw output: a failure caused by the adapter is not a finding.
4. Include the dated scorecard (`--json results/<date>-<tool>-<version>.json --markdown …`) in the
   pull request.

To run the cases on your tool in your own CI without adding it here, use the GitHub Action
(see [Running the cases on your tool in CI](README.md#running-the-cases-on-your-tool-in-ci)).

## Disputing a result

If you think a case is wrong, or a tool was scored unfairly, open an issue with the case id, the
tool and version, and the specification text you read differently. When a case is wrong it is
corrected and the affected tools are rescored. Published results are not edited: the correction
shows up as a new dated scorecard, and the old one stays as it was.

## Pull requests

- Keep each pull request to one change: a case, an adapter, a rescore or a fix.
- Write commit messages as a short imperative summary of what changed and why, as in the history
  (`Score kin-openapi on the resolve cases`).
- Leave `results/latest.*` and `results/history.jsonl` to the maintainer, and do not change an
  existing dated result.

## License

Contributions are accepted under the [Apache License 2.0](LICENSE), the license of the project.
By opening a pull request you agree that your contribution is licensed under it.
