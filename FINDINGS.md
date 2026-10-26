# Findings, 2026-10-11 (updated after the corpus studies and the provider study of 2026-10-25)

Private notes. Every finding below was reproduced from the raw tool output, not only from the
judge's verdict, with the versions pinned in `tools.json`. Nothing has been filed.

Before filing anything: search the tracker again by hand (GitHub search was coarse), re-run against
the tool's main branch, and link the case directory as the reproducer.

## openapi-generator 7.26.0 (target: the Python generator's technical committee)

Ordered by what the corpus study ([study/RESULTS.md](study/RESULTS.md)) shows in real descriptions.

**G1. 3.1 parsing drops `type: object`** (`res-011`). In the parsed output (the `openapi` and
`openapi-yaml` generators), 6,059 of 6,079 object component schemas in the 100 sampled 3.1
descriptions lose `type: object`, in every 3.1 description with object schemas from all seven
providers that have one. Other types are kept. Python models are not affected; anyone who
normalizes or bundles a 3.1 description with openapi-generator gets object schemas that accept
any value. Likely upstream in swagger-parser's 3.1 serialization; check there before filing.

**G2. 3.1 type arrays are rewritten as `nullable`** (`res-012`). `type: [string, "null"]` comes out
as `type: string, nullable: true`, which in a 3.1 document no longer allows `null` (vercel.com
0.0.1 rejects its own null example).

**G3. A pattern starting with `/` is read as a JavaScript `/literal/flags`** (`gen-012`). The
Python client checks `/health_question_definition/[0-9]+` as
`re.match(r"health_question_definition")`, anchored and missing half the pattern; 11 valid
examples in twinehealth.com fail. JSON Schema patterns are plain, unanchored regular expressions.

**G4. 7 of 62 generated Python clients do not generate or import.** Generated code refers to
classes or modules it never defines (`NameError: name 'IntegrationType' is not defined`,
`ModuleNotFoundError: oac_client.models.account_balance_amounts`), or fails to evaluate its own
type annotations (`Unable to evaluate type annotation 'Optional[Annotated[List[Problem], ...]]'`,
with both pydantic 2.11 and 2.14). Affected: biapi.pro, codat.io (3 APIs), cpy.re/peertube,
rebilly.com, twitter.com. Each needs its own minimal reproducer before filing.

**G5. Python client cannot load either branch of a oneOf distinguished by const** (`gen-010`).
`const: cat` is typed `Any`, so a payload matches both branches and `from_dict` raises "Multiple
matches found". Real bug, but no description in the corpus uses this pattern, so it is the lowest
priority of the five.

**GitHub corpus** ([study/RESULTS-github.md](study/RESULTS-github.md)): 133 of 3,614 examples
disagree in openapi-generator's output, in 17 of 89 descriptions; 131 are explained by G1, G2 or
the three below, each reduced to a reproduction in `study/evidence/github/`:

**G6. 3.1 numeric `exclusiveMinimum`/`exclusiveMaximum` are written in the 3.0 boolean form** (`res-013`)
(`minimum: 0, exclusiveMinimum: true`) in a document that declares 3.1. JSON Schema 2020-12
requires a number. Seen in the Scalar Galaxy demo description (2 repositories).

**G7. 3.0: a schema without `type` in a referenced file gets `type: object`** (`res-014`). In a single file
it stays typeless. The generated Python model then rejects strings and numbers for that
property. Seen in sailpoint-oss/api-specs (8 examples).

**G8. A `oneOf` whose branches only list `required` becomes `oneOf: []`** (`res-015`) (3.0 and 3.1), which
no instance matches. The Python model still loads, so the effect is on the written document.
Seen in opensandbox-group/OpenSandbox.

Smaller changes in the parsed output, each seen once in the corpus (study notes, measure 3): an
inline `allOf` moved into a component loses the `allOf`; `type: string` with
`additionalProperties: false` becomes `type: object`; an empty `{}` branch is dropped from a
`oneOf`; string enum values on an integer property are coerced to integers.

**Provider study** ([study/RESULTS-providers.md](study/RESULTS-providers.md), every description of
82 named providers in APIs.guru): all 47 example disagreements in openapi-generator's output are
explained, each by one change: G1 (8) and two more, not yet reduced to cases.

**H1. `items` makes the generator write `type: array`.** A schema with `items` and no `type`
(slack.com, 15 examples), or with `type: string` (apisetu.gov.in, 4), comes out as `type: array`.
In 3.0, as in JSON Schema, `items` applies only to arrays, so the input accepted other values.
Structurally in 9 descriptions of 4 providers.

**H2. An empty `{}` `oneOf` branch is dropped** (the smaller change above), with `nullable: true`
added: 20 examples in openbankingproject.ch.

The single-file form of G7 also shows up: `type: object` added to typeless schemas that have
`properties`, `additionalProperties` or `required`, or are empty `{}` (14 descriptions, 5
providers); no example changes outcome because of it.

Python clients that do not import, each a separate cause to reduce: enum member names written with
quotes (`NUMBER_'ghMINUS_pages'`, github.com), an enum class with an empty base
(`class JobTypeID(, Enum)`, gov.bc.ca), a pattern containing a quote that ends its string literal
(amazonaws.com datasync), a schema named `List` that shadows `typing.List` (googleapis.com), a
field annotated `NoneType` (amazonaws.com forecast). Two descriptions stop generation with
"Codegen Property not yet supported in getPydanticType" (brex.io, plaid.com), and 11 larger than
3 MiB stop at SnakeYAML's default code-point limit.

## OpenAPI Initiative (target: the conformance gap)

- **No definition of a breaking change.** The diff cases are `derived` from schema containment
  because the specification has none. The two tools disagree on 4 of 10 cases, and on 31 of 92
  real version pairs; 23 of those differ only on whether a changed server URL is breaking. A short
  informative section, or a registry of change kinds with their direction (request or response),
  would give tools a shared answer key.
- **3.0 to 3.1 equivalence is left to tools.** `nullable: true` and `type: [T, "null"]` mean the
  same thing; oasdiff reports the rewrite as breaking unless `--auto-upgrade` is passed, and
  openapi-changes reports it as breaking (`dif-006`). An appendix of 3.0 to 3.1 equivalences would
  settle it.
- **`$ref` siblings differ by version, and tools mostly use one rule for both.** Of five
  resolvers, one (Redocly) handles both `res-004` and `res-005`. The 3.1.1 text states the
  difference in one sentence under Reference Object; a worked example would help.
- **Embedded `$id` resources.** Three of five resolvers ignore `$id` as a base URI (`res-003`), and
  @readme/openapi-parser fetches the `$id` URL over the network instead of finding the schema in
  the document.

## Other tools

| Tool | Finding | Case |
| --- | --- | --- |
| openapi-schema-validator 0.9.0 | `OAS30Validator` applies keywords next to `$ref`; 3.0 says they SHALL be ignored, and jsonschema's `Draft4Validator` ignores them. The judge works around it. | judge tests |
| @apidevtools/swagger-parser 13.1.0 | Merges `$ref` siblings over the target, replacing its keywords (`required: [name]` replaces `required: [id]`). Documented as "extended $ref" in json-schema-ref-parser, but it matches neither 3.0 (ignore) nor 3.1 (apply both). | `res-004`, `res-005` |
| @readme/openapi-parser 9.1.0 | Same merge as swagger-parser; fetches `$id` URLs over the network. | `res-003`–`res-005` |
| @redocly/openapi-core 2.62.1 | Resolves `$ref: tag` against the entry document instead of the `$id`, and bundles the extensionless decoy file's text as a string into `components/schemas`. | `res-003` |
| prance 26.7.19.0 | Drops `$ref` siblings in 3.1; ignores `$id`; cannot resolve a pointer with `%7B` and `%7D`; raises on a recursive schema with the default recursion limit of 1. On real descriptions it fails on 103 of 367 (28%). P1 (provider study): reads a property named `$ref` as a reference and fails; reproduction in `study/evidence/providers/`. | `res-003`, `res-004`, `res-008`, `res-010` |
| oasdiff 1.33.0 | Cross-version rewrite of `nullable` reported as breaking by default; correct with `--auto-upgrade`. Cannot read YAML with a tab in a block scalar (31 of 123 real version pairs), as openapi-changes. In the provider study, 32 descriptions; with the yaml3 fix branch 31 of them load. oasdiff 1.34.1 still uses yaml3 v0.0.14 and still fails on the same 32. | `dif-006` |
| openapi-changes 0.2.12 | Misses a value added to a response enum and `required` added next to a 3.1 `$ref`; reports a request property becoming nullable, and the 3.0 to 3.1 `nullable` rewrite, as breaking. Misses changes behind a changed `$ref` (`dif-011` to `dif-013`); built with libopenapi's #668 branch it reports them, raising its count in 17 of 119 real version pairs. | `dif-003`, `dif-006`, `dif-009`, `dif-010`, `dif-011`, `dif-012`, `dif-013` |
