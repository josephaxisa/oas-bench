# oasbench scorecard, 2026-12-23

✅ pass · ❌ fail · ⚠️ tool error · N/A the tool does not do this kind of work.

## Summary (passed / applicable)

| Tool | Version | resolve | codegen | diff | All |
| --- | --- | --- | --- | --- | --- |
| @apidevtools/swagger-parser | `13.1.0` | 13 / 15 | N/A | N/A | **13 / 15** |
| @readme/openapi-parser | `9.1.0` | 12 / 15 | N/A | N/A | **12 / 15** |
| @redocly/openapi-core | `2.62.1` | 14 / 15 | N/A | N/A | **14 / 15** |
| prance | `26.7.19.0` | 11 / 15 | N/A | N/A | **11 / 15** |
| openapi-generator | `7.26.0` | 8 / 15 | 10 / 12 | N/A | **18 / 27** |
| fastmcp (from_openapi) | `4.2.6` | 5 / 15 | N/A | N/A | **5 / 15** |
| kin-openapi | `0.153.0` | 14 / 15 | N/A | N/A | **14 / 15** |
| oasdiff | `1.33.0` | N/A | N/A | 16 / 18 | **16 / 18** |
| openapi-changes | `0.2.12` | N/A | N/A | 9 / 18 | **9 / 18** |

## Results

| Case | @apidevtools/swagger-parser | @readme/openapi-parser | @redocly/openapi-core | prance | openapi-generator | fastmcp (from_openapi) | kin-openapi | oasdiff | openapi-changes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `dif-001-request-property-becomes-required` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-002-optional-request-property-added` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-003-response-enum-value-added` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-004-request-enum-value-added` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-005-inline-schema-moved-to-a-component` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-006-nullable-rewritten-as-a-type-array` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-007-request-exclusive-minimum-raised` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-008-response-property-becomes-nullable` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-009-request-property-becomes-nullable` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-010-required-added-next-to-a-ref` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-011-ref-replaced-by-an-inline-schema-that-adds-required` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-012-ref-pointed-at-a-schema-with-a-different-type` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-013-ref-replaced-in-a-description-with-a-reference-cycle` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-014-additional-operation-removed` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ❌ | ✅ |
| `dif-015-additional-operation-request-property-becomes-required` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ❌ | ❌ |
| `dif-016-item-schema-request-property-becomes-required` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `dif-017-item-schema-response-enum-value-added` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ❌ |
| `dif-018-item-schema-request-enum-value-added` | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | ✅ |
| `gen-001-type-array-with-null` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-002-nullable-in-3-0` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-003-const` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-004-numeric-exclusive-minimum` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-005-prefix-items` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-006-ref-with-description` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-007-null-in-enum` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-008-multiple-types` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-009-discriminator-mapping` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-010-oneof-distinguished-by-const` | N/A | N/A | N/A | N/A | ❌ | N/A | N/A | N/A | N/A |
| `gen-011-nullable-ref-with-anyof` | N/A | N/A | N/A | N/A | ✅ | N/A | N/A | N/A | N/A |
| `gen-012-pattern-starting-with-slash` | N/A | N/A | N/A | N/A | ❌ | N/A | N/A | N/A | N/A |
| `res-001-relative-ref-to-another-file` | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ✅ | N/A | N/A |
| `res-002-relative-ref-uses-the-referring-file` | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ✅ | N/A | N/A |
| `res-003-id-sets-the-base-uri` | ✅ | ⚠️ | ❌ | ❌ | ❌ | ⚠️ | ❌ | N/A | N/A |
| `res-004-ref-siblings-apply-in-3-1` | ❌ | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ | N/A | N/A |
| `res-005-ref-siblings-ignored-in-3-0` | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | N/A | N/A |
| `res-006-json-pointer-escapes` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | N/A | N/A |
| `res-007-internal-ref-in-a-referenced-file` | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ✅ | N/A | N/A |
| `res-008-reference-cycle` | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ | ✅ | N/A | N/A |
| `res-009-path-item-ref` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | N/A | N/A |
| `res-010-percent-encoded-pointer` | ✅ | ✅ | ✅ | ⚠️ | ✅ | ❌ | ✅ | N/A | N/A |
| `res-011-object-type-kept` | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | N/A | N/A |
| `res-012-type-array-kept` | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | N/A | N/A |
| `res-013-exclusive-bounds-kept` | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | N/A | N/A |
| `res-014-typeless-schema-in-another-file` | ✅ | ✅ | ✅ | ✅ | ❌ | ⚠️ | ✅ | N/A | N/A |
| `res-015-required-only-oneof-kept` | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ✅ | N/A | N/A |

## Failure details

- `dif-003-response-enum-value-added` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-006-nullable-rewritten-as-a-type-array` · **openapi-changes**: reported breaking, expected the opposite
- `dif-009-request-property-becomes-nullable` · **openapi-changes**: reported breaking, expected the opposite
- `dif-010-required-added-next-to-a-ref` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-011-ref-replaced-by-an-inline-schema-that-adds-required` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-012-ref-pointed-at-a-schema-with-a-different-type` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-013-ref-replaced-in-a-description-with-a-reference-cycle` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-014-additional-operation-removed` · **oasdiff**: reported not breaking, expected the opposite
- `dif-015-additional-operation-request-property-becomes-required` · **oasdiff**: reported not breaking, expected the opposite
- `dif-015-additional-operation-request-property-becomes-required` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-017-item-schema-response-enum-value-added` · **openapi-changes**: reported not breaking, expected the opposite
- `gen-010-oneof-distinguished-by-const` · **openapi-generator**: Pet: cannot load {"kind":"cat","name":"Tom"}: ValueError: Multiple matches found when deserializing the JSON string into Pet with oneOf schemas: Cat, Dog. Details:; Pet: cannot load {"kind":"dog","name":"Rex"}: ValueError: Multiple matches found when deserializing the JSON string into Pet with oneOf schemas: Cat, Dog. Details:
- `gen-012-pattern-starting-with-slash` · **openapi-generator**: Link: cannot load {"self":"/health_question_definition/21"}: ValidationError: 1 validation error for Link; Link: cannot load {"self":"/pub/health_question_definition/21"}: ValidationError: 1 validation error for Link
- `res-001-relative-ref-to-another-file` · **fastmcp (from_openapi)**: ValueError: Failed to resolve reference './schemas/pet.yaml': External or non-local reference not supported: ./schemas/pet.yaml
- `res-002-relative-ref-uses-the-referring-file` · **fastmcp (from_openapi)**: ValueError: Failed to resolve reference './schemas/pet.yaml': External or non-local reference not supported: ./schemas/pet.yaml
- `res-003-id-sets-the-base-uri` · **@readme/openapi-parser**: Error downloading https://example.com/schemas/tag: HTTP ERROR 404
- `res-003-id-sets-the-base-uri` · **@redocly/openapi-core**: /components/schemas/Pet: reference left unresolved: /components/schemas/tag
- `res-003-id-sets-the-base-uri` · **prance**: /components/schemas/Pet: rejects {"tag":{"label":"good"}}, which it must accept; /components/schemas/Pet: accepts {"tag":{"colour":"red"}}, which it must reject
- `res-003-id-sets-the-base-uri` · **openapi-generator**: /components/schemas/Pet: reference left unresolved: /components/schemas/tag
- `res-003-id-sets-the-base-uri` · **fastmcp (from_openapi)**: ValueError: External or non-local reference not supported: tag. FastMCP only supports local schema references starting with '#/'. Please include all schema definitions within the OpenAPI document.
- `res-003-id-sets-the-base-uri` · **kin-openapi**: /components/schemas/Pet: reference left unresolved: /components/schemas/tag
- `res-004-ref-siblings-apply-in-3-1` · **@apidevtools/swagger-parser**: /components/schemas/Item: accepts {"name":"a"}, which it must reject
- `res-004-ref-siblings-apply-in-3-1` · **@readme/openapi-parser**: /components/schemas/Item: accepts {"name":"a"}, which it must reject
- `res-004-ref-siblings-apply-in-3-1` · **prance**: /components/schemas/Item: accepts {"id":1}, which it must reject
- `res-004-ref-siblings-apply-in-3-1` · **openapi-generator**: /components/schemas/Item: accepts {"id":1}, which it must reject
- `res-004-ref-siblings-apply-in-3-1` · **fastmcp (from_openapi)**: /components/schemas/Item: accepts {"name":"a"}, which it must reject
- `res-005-ref-siblings-ignored-in-3-0` · **@apidevtools/swagger-parser**: /components/schemas/Item: rejects {"id":1}, which it must accept; /components/schemas/Item: accepts {"name":"a"}, which it must reject
- `res-005-ref-siblings-ignored-in-3-0` · **@readme/openapi-parser**: /components/schemas/Item: rejects {"id":1}, which it must accept; /components/schemas/Item: accepts {"name":"a"}, which it must reject
- `res-006-json-pointer-escapes` · **fastmcp (from_openapi)**: /paths/\~1pets/get/responses/200/content/application\~1json/schema: no 'get' in the document
- `res-007-internal-ref-in-a-referenced-file` · **fastmcp (from_openapi)**: ValueError: Failed to resolve reference './common.yaml#/components/schemas/Pet': External or non-local reference not supported: ./common.yaml#/components/schemas/Pet
- `res-008-reference-cycle` · **prance**: ResolutionError: Recursion reached limit of 1 trying to resolve "cases/resolve/res-008-reference-cycle/spec/openapi.yaml#/components/schemas/Node"!
- `res-009-path-item-ref` · **fastmcp (from_openapi)**: /paths/\~1pets/post/requestBody/content/application\~1json/schema: no '/pets' in the document
- `res-010-percent-encoded-pointer` · **prance**: ResolutionError: Cannot resolve reference "cases/resolve/res-010-percent-encoded-pointer/spec/openapi.yaml#/paths/\~1pets\~1%7BpetId%7D/put/requestBody/content/application\~1json/schema": 'Object at "/paths" does not contain key: /pets/%7BpetId%7D'
- `res-010-percent-encoded-pointer` · **fastmcp (from_openapi)**: /paths/\~1pets\~1{petId}/patch/requestBody/content/application\~1json/schema: accepts {}, which it must reject
- `res-011-object-type-kept` · **openapi-generator**: /components/schemas/Pet: accepts "Rex", which it must reject; /components/schemas/Pet: accepts [1,2], which it must reject
- `res-012-type-array-kept` · **openapi-generator**: /components/schemas/Domain/properties/gitBranch: rejects null, which it must accept
- `res-013-exclusive-bounds-kept` · **openapi-generator**: /components/schemas/Mass: rejects 0.5, which it must accept; /components/schemas/Mass: rejects 99.5, which it must accept
- `res-014-typeless-schema-in-another-file` · **openapi-generator**: /paths/\~1variables/get/responses/200/content/application\~1json/schema/items/properties/example: rejects "John Doe", which it must accept; /paths/\~1variables/get/responses/200/content/application\~1json/schema/items/properties/example: rejects 3, which it must accept; /paths/\~1variables/get/responses/200/content/application\~1json/schema/items/properties/example: rejects true, which it must accept; /paths/\~1variables/get/responses/200/content/application\~1json/schema/items/properties/example: rejects ["a"], which it must accept; /paths/\~1variables/get/responses/200/content/application\~1json/schema/items: rejects {"name":"n","example":"John Doe"}, which it must accept
- `res-014-typeless-schema-in-another-file` · **fastmcp (from_openapi)**: ValueError: External or non-local reference not supported: ./variable.yaml. FastMCP only supports local schema references starting with '#/'. Please include all schema definitions within the OpenAPI document.
- `res-015-required-only-oneof-kept` · **openapi-generator**: /components/schemas/Command: rejects {"command":"ls"}, which it must accept; /components/schemas/Command: rejects {"argv":["ls","-la"]}, which it must accept
- `res-015-required-only-oneof-kept` · **fastmcp (from_openapi)**: /components/schemas/Command: accepts {}, which it must reject; /components/schemas/Command: accepts {"command":"ls","argv":["ls"]}, which it must reject
