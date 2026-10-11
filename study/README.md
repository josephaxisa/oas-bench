# Corpus study: do the case-level failures show up in real API descriptions?

The cases in `cases/` are hand-written to isolate one rule each. This study asks whether the same
behaviors matter on real descriptions, and how often. The protocol below was written before any
tool was run on the corpus.

## Corpus

The [APIs.guru openapi-directory](https://github.com/APIs-guru/openapi-directory) at commit
`f04b8d0bcd39c52e1cf3ad7a5fe744709832ae49` (2026-04-20): 1,970 OAS 3.x descriptions (1,863 in
3.0, 107 in 3.1) and 2,168 Swagger 2.0 descriptions from public APIs. The study uses the OAS 3.x
descriptions. Each directory `APIs/<provider>[/<service>]/<version>/` is one description; APIs.guru
stores each as a single file, so references across files are out of scope here.

## Measures

1. **Prevalence** (all 3.x descriptions): how many use each construct the cases test, such as
   `$ref` with sibling keywords, `$id`, `const`, `oneOf` branches told apart by `const`,
   `nullable`, type arrays, `prefixItems` and recursive schemas.
2. **Examples against their own schemas** (all 3.x descriptions): authors attach examples to
   schemas, media types and parameters. Each example is validated against its schema in the
   original document by the suite's reference validator. Examples the reference rejects are
   counted separately; measure 3 uses them only for the reverse direction (a tool's output that
   accepts one has lost a constraint), and measure 4 does not use them.
3. **Resolver agreement** (a sample, below): each resolver resolves the description; every valid
   example is validated against the schema at the same pointer in the tool's output. A
   disagreement is an example the reference accepts and the tool's output rejects, or the
   reverse. Tool errors are counted per description.
4. **Generated clients** (a sample): openapi-generator's Python client is generated, and every
   valid example attached to a schema under `components/schemas` is loaded with that model's
   `from_dict`. A failure is a valid example the generated model cannot load.
5. **Breaking-change agreement** (consecutive versions of the same API in the directory): oasdiff
   and openapi-changes each give a breaking verdict for every pair. Disagreements are counted, and
   a sample is adjudicated by hand against the containment definition in `docs/case-format.md`.

## Sample for measures 3 and 4

All 3.1 descriptions, and one 3.0 description per provider (the alphabetically last version
directory), limited to files under 1 MB so the tools run within memory on a 4-core, 3 GB machine.
Descriptions with no valid example are dropped from measures 3 and 4 because they give no
instance to compare.

## Reporting

Every number is reported with its denominator. Every disagreement used as an example in writing is
checked by hand against the raw tool output first, as for the cases.

# Second corpus: OpenAPI descriptions on GitHub

The APIs.guru corpus has few 3.1 descriptions (107, 91 of them from one provider) and stores every
description as one file. This second corpus adds descriptions from public GitHub repositories,
chosen for 3.1 and for descriptions split across files. This section was committed before any
tool was run on it, and before repository metadata was fetched. Anything changed later is listed
under "Deviations" in `RESULTS-github.md`.

## Snapshot

`study.harvest` collects code search hits (queries in that file, run in that order). The hits
were frozen at 2026-10-11T10:51:18Z while the harvest was still running: 100,030 hits, file
SHA-256 `3bcbbffdaa317673a0a8c44de382bc3d1660d40702bece697aef502c7e942dd1`. At that point both
3.1 queries were complete and the file-name queries were partial; only the frozen file is used.

## Selection, in order

Every exclusion is counted with its reason.

1. One hit per (repository, path).
2. Paths with any directory named (ignoring case) `test`, `tests`, `__tests__`, `testdata`,
   `test-data`, `test_data`, `e2e`, `fixture`, `fixtures`, `__fixtures__`, `mock`, `mocks`,
   `__mocks__`, `example`, `examples`, `sample`, `samples`, `demo`, `demos`, `snapshots`,
   `__snapshots__`, `bench`, `benchmark`, `benchmarks`, `node_modules`, `vendor`, `third_party`,
   `third-party`, `dist`, `build`, `target`, `venv`, `.venv` or `site-packages` are dropped: they
   hold test inputs and copies, not descriptions of APIs in use.
3. Repositories owned by the projects of measured tools or by sources of spec examples are
   dropped, because their files are test inputs: `OpenAPITools`, `APIDevTools`, `readmeio`,
   `Redocly`, `RonnyPfannschmidt`, `Tufin`, `oasdiff`, `pb33f`, `OAI`, `swagger-api`,
   `APIs-guru`.
4. Repository metadata comes from the GitHub GraphQL API at a recorded time. Kept: not archived,
   not a fork, not a mirror, at least 10 stars, pushed on or after 2024-10-11 (24 months before
   the snapshot), with a default branch.
5. Each repository is pinned to the commit its default branch pointed to when the metadata was
   fetched. A hit's path must exist at that commit; the version analyzed is the blob at that
   commit, which may differ from the blob code search indexed (the number that differ is
   reported). Every file is fetched at the commit and its git blob SHA-1 is checked against the
   tree; a mismatch drops the file.
6. A root description is a file that parses (`study.document.load`), whose `openapi` field is a
   string starting with `3.0.` or `3.1.`, and that has at least one operation under `paths`,
   following a Path Item `$ref` if there is one. Other versions are counted and dropped.
7. External references are the `$ref` string values whose part before `#` is not empty, outside
   `example` values, schema `examples` arrays and `x-` extensions. A reference to `http:` or
   `https:` drops the description (results would depend on the network). A relative reference
   is resolved against the referring file's path; it must name a file in the repository at the
   pinned commit, which is fetched, checked and parsed in turn, until the closure is complete. A
   missing or unparseable file drops the description. A description whose closure has more than
   one file is multi-file; otherwise single-file.
8. A candidate inside the closure of another root description in the same repository is not a
   root. One description is kept per repository: the most operations, then the shorter path, then
   the path in byte order.
9. Descriptions whose root blob SHA-1 equals that of a description in a repository with more
   stars (ties by name) are dropped as copies.

This is the pool. Measures 1 and 2 run on the whole pool.

## Sample for measures 3 and 4

Three strata: 3.1 single-file, 3.1 multi-file and 3.0 multi-file (3.0 single-file is what the
APIs.guru corpus already covers). In each stratum, the 40 repositories with the most stars (ties
by name) are taken. Descriptions over 1 MB in total are skipped before ranking, as before.

## Measures

Measures 1 to 4 as above, with one change for files: examples are collected by walking the root
document and following every `$ref`, internal or external. Each example is identified by its
path from the root as if every reference were replaced by its target (a logical pointer), and
each Schema Object is entered once, so cycles end. The reference validates the example against
the schema it is attached to, by URI, with references resolved only within the closure files
(3.0 Reference Object siblings dropped in every file). A tool's output is a single document; the
example is validated at the same logical pointer in it, following internal `$ref`s on the way.
At most 200 examples per description. Measure 5 is not run: the corpus has no version pairs.

Tools are those in `tools.json`, at the versions in the main study. Their versions and the date
are recorded with each run.

## What counts as a finding

A disagreement is reported as a finding only if all of these hold:

1. It reproduces from the raw tool output.
2. It reduces to a small standalone description written for the purpose.
3. A sentence of the OpenAPI or JSON Schema specification, quoted verbatim, makes the tool's
   behavior wrong. If the specification is silent, it is reported as derived, never as a
   violation.
4. It is not an artifact of this study: pointer mapping, parameter matching, YAML loading,
   timeouts, regular expression dialect and the reference validator are each ruled out, and what
   the reference validator says is shown.
5. Whether the tool's latest release and default branch still behave this way, and whether an
   issue already exists, is checked and stated. If it cannot be checked, that is said.

Anything else is reported as unconfirmed. A random sample of agreements (seed 20261011) is also
checked by hand, so that agreement is not assumed to be correct.

## Records and licensing

The manifest records, for every file analyzed: repository, commit, path, blob SHA-1, stars,
push date and license. Anyone can fetch the same bytes and check them. Third-party descriptions
are not committed to this repository; evidence refers to them by repository, commit and path,
and the reproductions are written for this study.

## Limits known in advance

GitHub code search indexes only default branches and files under 384 KB, and returns estimates
past 1,000 results per query; the file-name queries are incomplete at the snapshot; JSON files
are found by name only. The sample favors popular repositories and is not random. Results describe
these descriptions, not OpenAPI descriptions in general.
