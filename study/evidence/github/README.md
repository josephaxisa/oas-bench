# Evidence for the GitHub corpus findings

Every reproduction here was written for this study. `reproduce.sh` runs openapi-generator 7.26.0
(the latest release on 2026-10-11, published 2026-10-06) on each one through the suite's adapter,
which uses the OpenAPI document generator (`-g openapi`), and writes the resulting components to
`output/`. Running it twice gave identical output.

Specification text was checked against these copies:

- OpenAPI 3.1.1 and 3.0.4: the Markdown the suite's citation checker caches from the
  OAI/OpenAPI-Specification repository.
- JSON Schema 2020-12: `jsonschema-core.xml` and `jsonschema-validation.xml` at
  json-schema-org/json-schema-spec commit `0e08f03573753bebe2841023dd6fcc822490ea07` (tag
  `draft-bhutton-json-schema-validation-00`).
- JSON Schema Wright draft 00, the base of OpenAPI 3.0: `jsonschema-validation.xml` at commit
  `88d3cff344e32611e23cfdd44117b28723a8393d` (tag `draft-wright-json-schema-validation-00`).

Third-party descriptions are referenced by repository, commit and path in
`study/data/github-manifest.jsonl`; they are not copied here.

## F1. In 3.1 output, null is written as `nullable`

`r1-null-31.yaml`: `type: [string, "null"]` becomes `{type: string, nullable: true}`, and
`oneOf: [{type: "null"}, {$ref: Cursor}]` becomes `{allOf: [{$ref: Cursor}], nullable: true}`,
in a document that still declares `openapi: 3.1.0` (`output/r1-null-31.json`).

- OpenAPI 3.1.1, Schema Object: "This object is a superset of the JSON Schema Specification Draft
  2020-12." OpenAPI 3.1.1 does not define `nullable`.
- JSON Schema 2020-12 Core: "Unknown keywords SHOULD be treated as annotations, where the value of
  the keyword is the value of the annotation."
- JSON Schema 2020-12 Validation, `type`: "An instance validates if and only if the instance is in
  any of the sets listed for this keyword."

So the output schema rejects `null`, which the input accepts. Already reported by the APIs.guru
study (type arrays); this corpus shows it in descriptions split across files and for
`oneOf` with a null branch.

## F2. In 3.1 output, `type: object` is dropped

`r2-object-31.yaml`: `Book` and the object branch of `Status.oneOf` lose `type: object`
(`output/r2-object-31.json`). The same input declared as 3.0.3 keeps it
(`output/r2-object-30.json`). Without the keyword the schema accepts strings, numbers and arrays,
and a `oneOf` whose other branch is a string now matches a string twice and rejects it. Cited
text: the `type` sentence above. Already reported by the APIs.guru study.

## F3. In 3.1 output, numeric exclusive bounds are written as booleans

`r3-exclusive-31.yaml`: `exclusiveMinimum: 0, exclusiveMaximum: 100` becomes
`minimum: 0, exclusiveMinimum: true, maximum: 100, exclusiveMaximum: true`, the OpenAPI 3.0 form,
in a document that declares `openapi: 3.1.0` (`output/r3-exclusive-31.json`).

- JSON Schema 2020-12 Validation: 'The value of "exclusiveMinimum" MUST be a number, representing
  an exclusive lower limit for a numeric instance.' The same sentence holds for
  `exclusiveMaximum`.

## F4. In 3.0, a schema without `type` in a referenced file gets `type: object`

`r5b-typeless-30-files/`: two property schemas with no `type` (one with `nullable: true`) in
`variable.yaml`, referenced from `openapi.yaml`, are written with `type: object`
(`output/r5b-typeless-30-files.json`). The same schema in a single file keeps no type
(`r5-typeless-30.yaml`, `output/r5-typeless-30.json`), and so does the 3.1 version
(`r5b-typeless-31-files/`).

The generated Python client is affected too: its `Variable` model rejects
`{"example": "John Doe", "anything": 3}` ("2 validation errors for Variable") and accepts
`{"example": {"k": 1}, "anything": {"k": 1}}` (`output/r5b-typeless-30-files.codegen.json`).
Built from the single-file version, it accepts `{"example": "John Doe", "anything": 3}`
(`output/r5-typeless-30.codegen.json`).

- OpenAPI 3.0.4, Data Types: "This means JSON Schema keywords and formats do **NOT** implicitly
  require the expected type. Use the `type` keyword to explicitly constrain the type."
- JSON Schema Wright draft 00 Validation: "Validation keywords that are missing never restrict
  validation."

## F5. A `oneOf` of branches that only list `required` is emptied

`r6-required-oneof-31.yaml` and `r6-required-oneof-30.yaml`: `allOf: [{oneOf: [{required:
[command]}, {required: [argv]}]}]` becomes `allOf: [{nullable: true, oneOf: []}, ...]`
(`output/r6-required-oneof-31.json`, `output/r6-required-oneof-30.json`). No instance matches an
empty `oneOf`. The generated Python client is not affected: it loads `{"command": "ls"}`.

- JSON Schema 2020-12 Core, `oneOf`: "This keyword's value MUST be a non-empty array."
- JSON Schema Wright draft 00 Validation, `oneOf`: "This keyword's value MUST be an array. This
  array MUST have at least one element."

## Existing issues

Searched on 2026-10-11 with the GitHub issue search API, in OpenAPITools/openapi-generator
(`is:issue`): `exclusiveMinimum 3.1`, `exclusiveMinimum`, `nullable 3.1`, `type null 3.1`,
`oneOf required`, `empty oneOf`, `type object added`, `3.1 type object`. No issue in the first
results describes these behaviors of the OpenAPI document generator. Related issues about 3.1 null
handling in other generators exist (#24520, #25176, #23866). The search was not exhaustive; check
again before filing.

## Not checked

The default branch (head `9f6536eca424` on 2026-10-09) was not built, so whether it still behaves
this way is not known. Snapshot builds could not be downloaded from this machine.
