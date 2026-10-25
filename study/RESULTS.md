# Corpus study results, 2026-10-11

Protocol: [README.md](README.md). Corpus: APIs.guru openapi-directory at `f04b8d0`. Every table
below is printed by `python -m study.report <output directory>` from the raw outputs; every
finding named in the text was checked by hand against the raw tool output.

## Answer

Partly yes. On real descriptions the problems are concentrated in a few tools and constructs,
not spread evenly:

- **Resolution of single-file 3.0 descriptions is mostly a solved problem.** The three JavaScript
  resolvers agree with the reference on every one of 25,358 example checks across 367
  descriptions. The `$ref`-sibling and `$id` failures the cases show do not change any real
  example's outcome in this corpus, because real descriptions rarely use those constructs in a way
  an example exercises (`$id`: 0 descriptions; `$ref` with constraint siblings: 3.1% of 3.0).
- **3.1 support is where real descriptions break.** openapi-generator 7.26.0's parsed output drops
  `type: object` from 6,059 of 6,079 object schemas in the 100 sampled 3.1 descriptions (most are
  Adyen's, but it happens in every 3.1 description with object schemas from all seven providers
  that have one), and
  rewrites `type: [string, "null"]` as the 3.0 `nullable: true`, which loses `null` in 3.1. Both
  were found by the study, not by the hand-written cases, and are now cases (`res-011`,
  `res-012`).
- **Generated clients fail on real data.** Of 62 descriptions with component examples, the Python
  client for 7 (11%) does not generate or import: generated code refers to classes or modules it
  never defines, or fails to evaluate its own type annotations (for the one checked, with both the
  oldest and the newest pydantic its package allows).
  Among clients that load, 13 of 681 valid examples fail because of generator bugs, 11 of them
  from one: a pattern starting with `/` is read as a JavaScript `/literal/flags` (`gen-012`).
- **Breaking-change detectors disagree on a third of real version pairs** (31 of 92 they both
  read), and in 23 of the 31 the only difference is whether a removed or changed server URL is
  breaking. That is a missing definition, not a bug in either tool, which supports the case for
  the OpenAPI Initiative to define breaking changes.
- **Example quality is poor.** 7.8% of 3.0 examples and 13.1% of 3.1 examples fail their own
  schema; 413 of 675 3.0 descriptions with examples have at least one. Nothing in the toolchain
  checks this by default.

What the study does not show: references across files (APIs.guru stores single files), and 3.1
at scale (107 descriptions from 11 providers, 91 of them Adyen's). A second corpus of multi-file and 3.1 descriptions from GitHub would close both gaps;
it needs an authenticated GitHub code search.

### 1. Prevalence

1953 of 1970 descriptions scanned (10 larger than 8 MB, 7 cannot parse). OAS 3.0: 1846 from 468 providers; OAS 3.1: 107 from 11 providers.

| Construct | OAS 3.0 descriptions | OAS 3.1 descriptions |
| --- | --- | --- |
| $ref with constraint keywords beside it | 57 (3.1%) | 8 (7.5%) |
| nullable: true | 277 (15.0%) | 7 (6.5%) |
| type array including null | 0 (0.0%) | 9 (8.4%) |
| recursive component schema | 168 (9.1%) | 8 (7.5%) |
| discriminator | 33 (1.8%) | 0 (0.0%) |
| const | 0 (0.0%) | 1 (0.9%) |
| oneOf told apart by const | 0 (0.0%) | 0 (0.0%) |
| $id | 0 (0.0%) | 0 (0.0%) |
| prefixItems | 0 (0.0%) | 0 (0.0%) |

### 2. Examples against their own schemas

| OAS | Examples | Rejected by their own schema | Not evaluated | Descriptions with a rejected example |
| --- | --- | --- | --- | --- |
| 3.0 | 55830 | 4366 (7.8%) | 29 | 413 of 675 |
| 3.1 | 6929 | 908 (13.1%) | 0 | 51 of 101 |

### 3. Resolver agreement

367 descriptions sampled.

| Resolver | Descriptions it failed on | Examples compared | Valid rejected | Invalid accepted | Descriptions with a disagreement |
| --- | --- | --- | --- | --- | --- |
| openapi-generator | 0 (0.0%) | 25044 | 6 | 29 | 7 |
| prance | 103 (28.1%) | 15005 | 0 | 0 | 0 |
| readme-openapi-parser | 0 (0.0%) | 25358 | 0 | 0 | 0 |
| redocly | 0 (0.0%) | 25358 | 0 | 0 | 0 |
| swagger-parser | 0 (0.0%) | 25358 | 0 | 0 | 0 |

### 4. Generated Python clients (openapi-generator)

| Descriptions with component examples | Client failed to generate or import | Examples tried | Examples that failed to load | Descriptions with a failed load |
| --- | --- | --- | --- | --- |
| 62 | 7 | 681 | 19 (2.8%) | 6 |

18 examples were skipped because the generator made no class for their schema.

### 5. Breaking-change verdicts

123 version pairs from 56 APIs.

| oasdiff | openapi-changes | Pairs |
| --- | --- | --- |
| breaking | breaking | 60 |
| not breaking | breaking | 31 |
| error | error | 28 |
| error | breaking | 3 |
| not breaking | not breaking | 1 |


## Notes on the measures

**1.** 17 descriptions were not scanned: 10 are larger than 8 MB and 7 do not parse as YAML 1.1
or 1.2 (an unknown `=` tag or control characters). 32 that PyYAML rejects were read with
ruamel.yaml.

**2.** A hand check of 15 rejected examples from 15 providers found real authoring errors: 11
wrong types (`'DL01AB1234'` for an integer), 3 enum mismatches including the schema's own typo
(`viber_sevice_msg`), 1 missing required property. Some query-parameter examples are written in
serialized form (`'continent,country'` for an array), common practice that the specification's
SHOULD does not allow.

**3.** Every openapi-generator disagreement was traced to its cause:

| Description | Cause |
| --- | --- |
| adyen.com GrantService v3, codat.io assess (3.1) | `type: object` dropped, so arrays are accepted where objects are required |
| vercel.com 0.0.1 (3.1) | `type: [string, "null"]` rewritten as `type: string, nullable: true`; the null example is rejected |
| personio.de personnel (3.0) | An inline `allOf: [$ref: Employee]` with `type: object`, moved into a component, loses the `allOf` |
| linqr.app (3.0) | `type: string` with `additionalProperties: false` rewritten as `type: object` |
| openbankingproject.ch (3.0) | An empty `{}` branch dropped from a `oneOf`, which changes which payloads match exactly one branch |
| whatsapp.local (3.0) | Enum values written as strings on an integer property coerced to integers |

prance failed on 103 of 367 descriptions: 33 rejected by its own validation step, 29 YAML parse
errors (duplicate mapping keys in amazonaws.com descriptions), 29 at its default recursion limit of 1, 9 on
references that percent-encode `{` and `}` (now case `res-010`), 3 others.

Two measurement errors were found and fixed before these numbers: parameters were first matched by
position (openapi-generator reorders them), and validation of moved inline schemas started from
their old location. Both are in the commit history.

**4.** The 19 failed loads: 11 the `/literal/` pattern bug (twinehealth.com), 2 generated code
using an undefined class name (codat.io, twinehealth.com), and 6 where the description is at
fault or the case is a gray area: 2 `date-time` examples that are not RFC 3339 (the reference
does not assert `format`), 2 examples without the discriminator property, 2 JSON strings given
for a schema with `properties` but no `type`.

**5.** 31 pairs could not be read by either tool or by oasdiff: Go's YAML parser rejects the same
tab-in-block-scalar files. In the 31 disagreements openapi-changes always says breaking and
oasdiff not; 23 differ only on removed or changed server URLs, and the other 8 all involve
removed properties or schemas (oasdiff warns on 3 of them).
