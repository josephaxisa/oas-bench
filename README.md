# openapi-conformance

Conformance cases for tools that read OpenAPI descriptions: resolvers, code generators and
breaking-change detectors.

Most tools parse a single OpenAPI file correctly. What differs is what they make of the whole
description: how `$ref` is resolved across files and base URIs, how a Schema Object with `$ref` and
sibling keywords is read in 3.0 versus 3.1, which instances a generated model can load, and which
changes count as breaking. This suite checks those behaviors against the text of the OpenAPI
Specification.

Status: private work in progress. No license yet.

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
oas-conformance validate          # check every case.json
oas-conformance run               # run every tool on every case it supports
oas-conformance run --tool oasdiff --only diff-00
```
