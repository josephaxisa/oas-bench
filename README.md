# oas-bench

A test bench for tools that read OpenAPI descriptions: resolvers, code generators and
breaking-change detectors. It measures whether they read a description correctly, not how fast.

Most tools parse a single OpenAPI file correctly. What differs is what they make of the whole
description: how `$ref` is resolved across files and base URIs, how a Schema Object with `$ref` and
sibling keywords is read in 3.0 versus 3.1, which instances a generated model can load, and which
changes count as breaking. This suite checks those behaviors against the text of the OpenAPI
Specification.

The command-line tool and Python package are named `oasbench`.

The [roadmap](ROADMAP.md) says what comes next, release 0.1.0 is archived on Zenodo
([doi:10.5281/zenodo.25343952](https://doi.org/10.5281/zenodo.25343952)), and the paper
describing the suite and its corpus studies is [arXiv:2612.36008](https://arxiv.org/abs/2612.36008).

## Results

The suite now has 45 cases: `dif-011` through `dif-013` were added on 2026-10-18 and `dif-014`
through `dif-018` on 2026-12-13, bringing the diff kind to 18 cases. The table below is the
initial 37-case baseline, scored on 2026-10-11 ([full scorecard](results/latest.md),
[findings](FINDINGS.md)), so its diff column is out of 10:

| Tool | Version | resolve | codegen | diff |
| --- | --- | ---: | ---: | ---: |
| @apidevtools/swagger-parser | 13.1.0 | 13 / 15 | | |
| @readme/openapi-parser | 9.1.0 | 12 / 15 | | |
| @redocly/openapi-core | 2.62.1 | 14 / 15 | | |
| prance | 26.7.19.0 | 11 / 15 | | |
| openapi-generator (Python) | 7.26.0 | 8 / 15 | 10 / 12 | |
| oasdiff | 1.33.0 | | | 9 / 10 |
| openapi-changes | 0.2.12 | | | 6 / 10 |

FastMCP 4.2.6 (`from_openapi`), added later, passes 5 / 15 resolve cases
([scorecard of 2026-11-28](results/2026-11-28-fastmcp-4.2.6.md)).

Rescores of 2026-12-09 (all 13 diff cases then): oasdiff 1.42.0 passes 13 / 13
([scorecard](results/2026-12-09-oasdiff-1.42.0.md)). Cross-version 3.0-to-3.1 pairs
(`dif-006`) are now run with `--auto-upgrade`, as oasdiff's
[docs/OPENAPI-31.md](https://github.com/oasdiff/oasdiff/blob/main/docs/OPENAPI-31.md) requires;
same-version pairs keep the default flags. openapi-changes 0.4.4 passes 9 / 13
([scorecard](results/2026-12-09-openapi-changes-0.4.4.md)).

Rescores of 2026-12-13 ([kin-openapi](results/2026-12-13-kin-openapi-0.153.0.md),
[diff](results/2026-12-13-diff.md)):

- kin-openapi 0.153.0, the parser under oasdiff and several other Go tools, passes 14 / 15 resolve
  cases. It fails `res-003`: a relative `$ref` inside a schema with `$id` is resolved against the
  file, not the `$id`.
- The diff cases now name the change each demonstrates, by its id in the
  [OpenAPI Changes Model](https://github.com/oasdiff/openapi-changes-model), and five OpenAPI 3.2
  cases were added: `dif-014` and `dif-015` for `additionalOperations`, `dif-016` to `dif-018`
  for changes inside an `itemSchema`. oasdiff 1.42.0 passes 15 / 18. It reports no change for
  either `additionalOperations` case, and on `dif-010` it gives the right verdict for the wrong
  change: it reports `request-body-all-of-added` where 1.34.1 reported
  `request-property-became-required`. openapi-changes 0.4.4, which does not use the model's ids
  and is scored on its verdicts, passes 12 / 18.

A corpus study checks the same behaviors on 1,953 real descriptions from the APIs.guru
directory ([protocol](study/README.md), [results](study/RESULTS.md)). Three of the cases came
from it. A second corpus of 2,258 descriptions from GitHub, chosen for 3.1 and for descriptions
split across files, is in [study/RESULTS-github.md](study/RESULTS-github.md); three more cases
came from it. A per-provider impact study of 82 named providers, by sector, is in
[study/RESULTS-providers.md](study/RESULTS-providers.md). New tool releases are scored next to the
pinned ones by `scripts/rescore.sh` ([docs/rescoring.md](docs/rescoring.md)).

## Cases

A case is a directory under `cases/<kind>/<id>/` with a `case.json` and the OpenAPI documents it
tests. Every case quotes the specification text its expectation follows from. See
[docs/case-format.md](docs/case-format.md).

| Kind | Question | Observable |
| --- | --- | --- |
| `resolve` | Does the resolved document mean what the source documents mean? | Instances the schema at a JSON pointer must accept and reject, checked by the judge with a reference validator |
| `codegen` | Can a generated model load every instance its schema accepts? | Instances passed to the generated model |
| `diff` | Is a change between two descriptions breaking? | The tool's verdict |

## Usage

```bash
pip install -e .
scripts/setup-tools.sh            # installs the pinned tools into $OAC_TOOLS (default .tools)
oasbench validate          # check every case.json
oasbench check-citations   # check every quote against the specification text
oasbench check-model       # check the changes diff cases name against the OpenAPI Changes Model
oasbench run               # run every tool on every case it supports
oasbench run --tool oasdiff --only diff-00
```

## Running the cases on your tool in CI

The repository is also a GitHub Action. Point it at a `tools.json` that lists your tool's adapter
(the protocol is in [src/oasbench/runner.py](src/oasbench/runner.py)); it adds the scorecard to the
job summary and, by default, fails the step when a case fails. Its inputs are in [action.yml](action.yml).

```yaml
- uses: josephaxisa/oas-bench@v0.1.0     # a release fixes the cases, so its scores are reproducible
  with:
    tools-file: oas-bench/tools.json
```

## Contributing

New cases, adapters and disputes of a result are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md),
and [GOVERNANCE.md](GOVERNANCE.md) for how cases and results are decided. To cite oas-bench, use
[CITATION.cff](CITATION.cff).

## License

Apache License 2.0. See [LICENSE](LICENSE).
