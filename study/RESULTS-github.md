# Results: the GitHub corpus

The protocol is in `README.md` (section "Second corpus"), committed before any repository metadata
was fetched and before any tool ran on this corpus. Every number below comes from
`data/github-summary.json`, written by `python -m study.github_report`. Each pool description is
pinned in `data/github-manifest.jsonl` (repository, commit, root, and the blob SHA-1 of every file).
Run on 2026-10-11 with the tools in `tools.json` (openapi-generator 7.26.0, the latest release),
Node 22.23.2, OpenJDK 11.0.32.1 and Python 3.10.12, with jsonschema 4.26.0,
openapi-schema-validator 0.9.0 and referencing 0.37.0 as the reference.

## Short answer

- **Four of the five resolvers agree with the reference on every example compared.**
  swagger-parser, @readme/openapi-parser, redocly and prance compared 2,940, 3,142, 3,933 and
  1,876 examples respectively, with no disagreement. The sample includes descriptions split across
  as many as 465 files.
- **openapi-generator's OpenAPI output disagrees on 133 of 3,614 examples, in 17 of 89
  descriptions.** Undoing one specific change in its output removes the disagreement for 131 of the
  133. Two of those changes were already known from the APIs.guru study; three are new and were
  reduced to small reproductions (F3, F4 and F5 below).
- **One in five 3.1 descriptions uses `nullable`**, a 3.0 keyword that OpenAPI 3.1 does not define
  (384 of 1,855).

## Funnel

| Step | Count |
| --- | --- |
| Code search hits in the snapshot | 100,030 |
| Dropped: same repository and path | 6,788 |
| Dropped: test, example, vendored or build directory | 7,966 |
| Dropped: owner of a measured tool or of spec examples | 240 |
| Candidate files | 85,036, in 46,275 repositories |
| Dropped: fewer than 10 stars | 43,656 repositories |
| Dropped: not pushed since 2024-10-11 | 170 |
| Dropped: archived | 18 |
| Dropped: repository not found | 3 |
| Repositories kept (no forks or mirrors were among the hits) | 2,428 |
| Repositories with a root description | 2,316 |
| Dropped: root identical to one in a repository with more stars | 58 |
| **Pool** | **2,258 descriptions** |

Metadata was fetched between 10:53:06 and 11:15:02 UTC. In the 2,428 repositories, 8,578
candidate files were examined:

| Outcome | Files |
| --- | --- |
| Chosen (one per repository) | 2,316 |
| Valid, but another description in the repository was chosen | 5,722 |
| `openapi` missing or not a string | 119 |
| OpenAPI 3.2.0 | 23 |
| Other version strings | 2 |
| No operations | 165 |
| Does not parse | 76 |
| Remote reference | 49 |
| Broken external reference: file not at the pinned commit | 56 |
| Broken external reference: file does not parse | 3 |
| Part of another description in the same repository | 47 |

No candidate file was missing at its repository's pinned commit. For 8 of the 2,316 chosen roots,
the version at the pinned commit differs from the one code search indexed; the pinned version was
analyzed. Each fetched file's git blob SHA-1 matched the commit's tree. Separately, `study/verify_manifest.py` fetched every file of the 90
sampled descriptions (2,513 files) and 88 files of 60 other descriptions, chosen at random with
seed 20261011, from raw.githubusercontent.com at their commits: all matched the manifest.

| Pool | Single-file | Multi-file |
| --- | --- | --- |
| 3.1 | 1,730 | 125 |
| 3.0 | 393 | 10 |

## Measure 1: constructs (pool)

| Descriptions using | 3.1 (1,855) | 3.0 (403) |
| --- | --- | --- |
| `nullable: true` | 384 (20.7%) | 70 (17.4%) |
| `type` as an array | 596 (32.1%) | 3 (0.7%) |
| `type` array including `"null"` | 577 (31.1%) | 3 (0.7%) |
| `const` | 484 (26.1%) | 0 |
| `oneOf` | 773 (41.7%) | 35 (8.7%) |
| `discriminator` | 179 (9.6%) | 7 (1.7%) |
| `$ref` with constraint keywords beside it | 128 (6.9%) | 6 (1.5%) |
| `prefixItems` | 28 (1.5%) | 0 |
| `$id` | 26 (1.4%) | 0 |

The APIs.guru corpus had no `$id` at all. Here, 26 3.1 descriptions use it, and 484 use `const`.

`nullable` has no meaning in 3.1: OpenAPI 3.1.1 does not define it, and JSON Schema 2020-12 treats
unknown keywords as annotations. Its 10,539 occurrences in 384 3.1 descriptions say "this may be
null" to a reader, while a conforming validator rejects null. Three 3.0 descriptions use type
arrays, which 3.0 does not allow.

## Measure 2: examples against their own schemas (pool)

| | 3.1 | 3.0 |
| --- | --- | --- |
| Descriptions with examples | 1,134 of 1,855 | 181 of 403 |
| Examples evaluated | 46,860 | 1,917 |
| Rejected by their own schema | 2,179 (4.7%) | 85 (4.4%) |
| Not evaluated | 62 | 5 |

In the APIs.guru corpus the rates were 13.1% (3.1) and 7.8% (3.0). Some rejections come from
`nullable` in 3.1 descriptions: six rejected examples checked by hand were rejected correctly, one
of them because of `nullable: true` in a 3.1 description.

## Measure 3: resolvers (sample)

Sample: the 40 3.1 single-file and 40 3.1 multi-file descriptions with the most stars, and all 10
3.0 multi-file descriptions (the stratum has only 10). The list is in `data/github-sample.json`.

| Tool | Resolved | Examples compared | Disagreements | Not evaluated |
| --- | --- | --- | --- | --- |
| swagger-parser 13.1.0 | 78 of 90 | 2,940 | 0 | 320 |
| @readme/openapi-parser 9.1.0 | 81 of 90 | 3,142 | 0 | 320 |
| @redocly/openapi-core 2.62.1 | 88 of 90 | 3,933 | 0 | 29 |
| prance 26.7.19.0 | 55 of 90 | 1,876 | 0 | 0 |
| openapi-generator 7.26.0 (`-g openapi`) | 89 of 90 | 3,614 | 133 (17 descriptions) | 442 |

Every tool's output declared the same OpenAPI version as its input, so the output was validated
under that version.

All of swagger-parser's and @readme/openapi-parser's "not evaluated" examples are in the 7
descriptions whose output still contains references to other files, which cannot be followed in a
single output document. The adapter asks these tools to leave circular references in place
(`dereference.circular: "ignore"`). Whether every remaining reference is circular was not checked.

### openapi-generator: what explains each disagreement

`study/attribute.py` undoes one candidate change at a time in a copy of the tool's output and
validates again. A disagreement is attributed to a change when undoing that change alone makes the
verdict match the reference.

| Change in the output | Disagreements | Descriptions |
| --- | --- | --- |
| `type: object` dropped (3.1) | 79 | 7 |
| null written as `nullable: true` (3.1) | 36 | 7 |
| `type: object` added (3.0, schema in another file) | 8 | 1 |
| numeric exclusive bounds written as booleans (3.1) | 6 | 2 |
| `oneOf` emptied | 2 | 1 |
| Not explained: the output contains references that do not resolve | 2 | 2 |

The two descriptions with numeric bounds (fuma-nama/fumadocs and scalar/scalar) both contain the
"Scalar Galaxy" demo description, so they count as one source. The descriptions behind each row
are in `data/github-attribution.jsonl`.

## Measure 4: generated clients (sample)

Only 5 of the 90 descriptions have an example attached directly to a root component schema, which
is what this measure loads. In 3 of them, all 8 instances loaded. For the other two, generation
failed:

- hatchet-dev/hatchet: the Python generator stops with "Codegen Property not yet supported in
  getPydanticType". Open issue #25176 reports getPydanticType failing on a different 3.1 construct.
  Whether the cause is the same was not checked.
- mcowger/plexus: a reference to a file whose name contains `{` and `}` is not resolved. Those
  characters are not allowed unencoded in a URI reference, so this is not counted against the tool.

This measure finds little on this corpus. The client-side effect of F4 is shown by its reproduction
instead.

## Findings

Each is reproduced by a description written for this study (`evidence/github/`, with
`reproduce.sh`), is backed by quoted specification text, and was checked against the latest
release.

| | Behavior of openapi-generator 7.26.0 | New? | Real descriptions affected (sample) |
| --- | --- | --- | --- |
| F1 | 3.1: null in `type` arrays and `oneOf` is written as `nullable: true` | Known from APIs.guru (type arrays); `oneOf` form new | 7 |
| F2 | 3.1: `type: object` is dropped | Known from APIs.guru | 7 |
| F3 | 3.1: `exclusiveMinimum: 0` becomes `minimum: 0, exclusiveMinimum: true` | New | 1 source (2 repositories) |
| F4 | 3.0: a schema with no `type`, in a referenced file, gets `type: object`; the generated Python model then rejects strings and numbers | New | 1 (sailpoint-oss/api-specs) |
| F5 | `oneOf` of branches listing only `required` becomes an empty `oneOf` | New | 1 (opensandbox-group/OpenSandbox) |

F1 to F3 and F5 concern the OpenAPI document the tool writes. Whether a given client generator
inherits them was not measured, except for F4, whose Python client is shown to be affected, and F5,
whose Python client is shown not to be.

F3, F4 and F5 are now suite cases `res-013`, `res-014` and `res-015`. openapi-generator fails all
three, and the other four resolvers pass them.

No existing issue describing these behaviors was found by the searches listed in
`evidence/github/README.md`. Those searches are not exhaustive. The default branch was not built.

## Unconfirmed

These were observed but not reduced to a reproduction:

- openapi-generator's output contains references that do not resolve within it for 23 of 89
  descriptions (left-over relative file references or pointers to missing components). Some may
  come from the descriptions themselves.
- swagger-parser fails with "Missing $ref pointer" on 5 descriptions, and @readme/openapi-parser
  on 3, that redocly resolves.
- swagger-parser, @readme/openapi-parser and redocly reject 2 descriptions with a YAML
  "deficient indentation" error that PyYAML accepts. Which parser follows YAML here was not
  checked.
- prance fails on 35 of 90: 16 at its default recursion limit, and most of the rest because its
  validation rejects the description.

## Checks of the pipeline

- 15 agreements chosen at random (seed 20261011), each an example accepted by both the reference and
  a tool, were checked by hand against the tool's schema: all correct.
- 6 agreements where both rejected the example were checked by hand: all were rejected correctly.
  This includes `nullable: true` in a 3.1 description and a missing `required` property.
- After the change to how pointers are translated, 12 APIs.guru descriptions were run again with
  redocly. The 2,400 verdicts were identical to the first study's.

## Deviations from the protocol

1. **Step 7 resolves references against the file's path, not against `$id`.** In 3 sampled
   descriptions (Universal-Commerce-Protocol/ucp, lyming99/autoplan, sk2andy/candy-browser), a
   relative reference resolves to a remote URI through an enclosing `$id`, so the step meant to
   drop them did not. The resolvers' network errors on them are not tool failures. The reference
   validator follows such a reference only when the target file is in the closure and declares
   that `$id`; otherwise the example behind it counts as not evaluated.
2. **References inside `x-` extensions are left out of the closure.** swagger-parser and
   @readme/openapi-parser follow them, and 2 descriptions (Normation/rudder, ahx/openapi_first)
   fail because the files are not in the store.
3. **Malformed schemas count as not evaluated.** A schema such as `type: double` makes the validator
   raise an error, so its examples count as not evaluated. This change was made before measures 1
   and 2 were counted.
4. **Tree lookups fall back to REST.** When GraphQL refused them for rate limits, lookups used the
   REST tree API, which records the same blobs.

## Limits

- **Code search coverage.** Code search indexes only default branches and files under 384 KB, and
  its counts past 1,000 results are estimates.
- **Incomplete file-name queries.** The file-name queries were incomplete at the snapshot, and JSON
  files were found by name only. That is why 3.0 multi-file descriptions are scarce (10).
- **Popular repositories only.** The pool favors repositories with at least 10 stars. The sample is
  the most-starred in each stratum, not a random draw.
- **Selection rules.** One description is kept per repository, and copies count once only when
  they are byte-identical.
- **Untracked references.** The walker could not follow 960 references in 62 3.1 descriptions
  (for example ones relative to `$id`), and examples behind them are not counted.
