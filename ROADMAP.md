# Roadmap

oas-bench is a vendor-neutral conformance benchmark for the shared open-source tools that read
OpenAPI descriptions and the AI tool-calling schemas built from them, with answer keys taken from
the published specification text. This file says what comes next. The project is led by Joseph
Axisa ([@josephaxisa](https://github.com/josephaxisa)), and [GOVERNANCE.md](GOVERNANCE.md) sets
out how cases and results are decided.

The work has no fixed end date. OpenAPI, the Model Context Protocol and the tools themselves keep
releasing, so the cases, the scorecards and the regression gates keep following them.

## Where it stands (December 2026)

Release [0.1.0](https://github.com/josephaxisa/oas-bench/releases/tag/v0.1.0) (2026-12-17) has 45
cases, 40 for OpenAPI 3.0 and 3.1 and the first five for 3.2, scored on seven tools plus FastMCP
and kin-openapi, and corpus studies of 4,211 real descriptions (1,953 from APIs.guru, 2,258 from
GitHub). It is archived on Zenodo
([doi:10.5281/zenodo.25343952](https://doi.org/10.5281/zenodo.25343952)) and described in
[arXiv:2612.36008](https://arxiv.org/abs/2612.36008). See the [README](README.md#results) and
[FINDINGS.md](FINDINGS.md).

## OpenAPI 3.2 and AI tool-calling schemas (next)

- **OpenAPI 3.2 and Overlay 1.x.** Extend the suite to OpenAPI 3.2, building on the five 3.2 diff
  cases (`dif-014` to `dif-018`), and to OpenAPI Overlay 1.x.
- **AI/MCP tool-calling schema track.** Score OpenAPI-to-MCP and LLM schema translators, such as
  FastMCP, on the reference, inheritance and nullability failures that produce malformed tool
  calls. This builds on the December 2026 proposal to the official Model Context Protocol
  conformance suite
  ([modelcontextprotocol/conformance#624](https://github.com/modelcontextprotocol/conformance/issues/624)).
- **Upstream fixes.** Drive the remaining OpenAPI 3.1 contract-preservation fixes in
  openapi-generator, @readme/openapi-parser and pb33f/libopenapi, and see the open upstream
  proposals through maintainer review.

## Regression gates upstream and OpenAPI Initiative standards (ongoing)

- **Regression gates in upstream CI.** Work with maintainers to embed parametrized regression
  suites from oas-bench in the GitHub Actions pipelines of libopenapi, oasdiff and Redocly, so a
  specification regression fails the build before it is released. The
  [GitHub Action](README.md#running-the-cases-on-your-tool-in-ci) in this repository is the
  starting point.
- **Specification clarifications.** Submit clarifications, migration profiles and a
  Schema-Containment Breaking-Change Profile to the OpenAPI Initiative
  (`OAI/OpenAPI-Specification`, `OAI/learn.openapis.org`). This builds on the 3.1 `nullable: true`
  migration guide pull request of December 2026
  ([OAI/learn.openapis.org#230](https://github.com/OAI/learn.openapis.org/pull/230)) and the
  cross-tool diff model discussion
  ([oasdiff/openapi-changes-model#16](https://github.com/oasdiff/openapi-changes-model/issues/16)).
  It addresses the four gaps the audits measured, listed below and in
  [FINDINGS.md](FINDINGS.md#openapi-specification).

| Gap | Evidence |
| --- | --- |
| `nullable: true` in 3.1, where it is an unknown keyword | 384 of 1,855 GitHub 3.1 descriptions ([study](study/RESULTS-github.md)) |
| No shared definition of a breaking change | oasdiff and openapi-changes disagree on 31 of 92 real version pairs both tools read ([study](study/RESULTS.md)) |
| `$ref` siblings, ignored in 3.0 and applied in 3.1 | `res-004`, `res-005` |
| `$id` as the base URI for a relative `$ref` | `res-003` |

## Taking part

Cases, adapters and disputes are welcome, and [CONTRIBUTING.md](CONTRIBUTING.md) explains how to
send them. Maintainers can already run the cases in their own CI with the GitHub Action.
