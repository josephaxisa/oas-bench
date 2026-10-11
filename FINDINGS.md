# Findings, 2026-10-11

Private notes. Every finding below was reproduced from the raw tool output, not only from the
judge's verdict, with the versions pinned in `tools.json`. Nothing has been filed.

Before filing anything: search the tracker again by hand (GitHub search was coarse), re-run against
the tool's main branch, and link the case directory as the reproducer.

## openapi-generator 7.26.0 (target: the Python generator's technical committee)

**G1. Python client cannot load either branch of a oneOf distinguished by const** (`gen-010`).
The generator types `const: cat` as `Optional[Any]`, so a `{"kind": "cat", ...}` payload matches
both `Cat` and `Dog`, and `Pet.from_dict` raises `ValueError: Multiple matches found when
deserializing the JSON string into Pet with oneOf schemas: Cat, Dog`. The payload is valid: it
matches exactly one branch under JSON Schema 2020-12. This is the usual shape of tagged unions in
3.1 descriptions generated from Pydantic or TypeScript. Fix direction: generate `Literal["cat"]`
for `const`, which also fixes the type erasure.

**G2. The parser drops keywords next to `$ref` in 3.1** (`res-004`). `Item: {$ref: Base,
required: [name]}` comes out as `{$ref: Base}`, so a model generated from it does not require
`name`. Probably upstream in swagger-parser (Java); check there before filing.

**G3. `$id` is not used as a base URI** (`res-003`). `$ref: tag` inside a schema with
`$id: https://example.com/schemas/pet` is looked up as a file next to the entry document.

Observations, not failures: `prefixItems` becomes `List[Any]` and `const` becomes `Any`. Neither
rejects valid data on its own; G1 is where it does.

## OpenAPI Initiative (target: the conformance gap)

- **No definition of a breaking change.** The diff cases are `derived` from schema containment
  because the specification has none, and the two tools disagree on 4 of 10 cases. A short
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
| prance 26.7.19.0 | Drops `$ref` siblings in 3.1; ignores `$id`; raises on a recursive schema with the default recursion limit of 1. | `res-003`, `res-004`, `res-008` |
| oasdiff 1.33.0 | Cross-version rewrite of `nullable` reported as breaking by default; correct with `--auto-upgrade`. | `dif-006` |
| openapi-changes 0.2.12 | Misses a value added to a response enum and `required` added next to a 3.1 `$ref`; reports a request property becoming nullable, and the 3.0 to 3.1 `nullable` rewrite, as breaking. | `dif-003`, `dif-006`, `dif-009`, `dif-010` |
