# oasbench scorecard, 2026-12-09

✅ pass · ❌ fail · ⚠️ tool error · N/A the tool does not do this kind of work.

## Summary (passed / applicable)

| Tool | Version | resolve | codegen | diff | All |
| --- | --- | --- | --- | --- | --- |
| openapi-changes | `0.4.4` | N/A | N/A | 9 / 13 | **9 / 13** |

## Results

| Case | openapi-changes |
| --- | --- |
| `dif-001-request-property-becomes-required` | ✅ |
| `dif-002-optional-request-property-added` | ✅ |
| `dif-003-response-enum-value-added` | ❌ |
| `dif-004-request-enum-value-added` | ✅ |
| `dif-005-inline-schema-moved-to-a-component` | ✅ |
| `dif-006-nullable-rewritten-as-a-type-array` | ❌ |
| `dif-007-request-exclusive-minimum-raised` | ✅ |
| `dif-008-response-property-becomes-nullable` | ✅ |
| `dif-009-request-property-becomes-nullable` | ❌ |
| `dif-010-required-added-next-to-a-ref` | ❌ |
| `dif-011-ref-replaced-by-an-inline-schema-that-adds-required` | ✅ |
| `dif-012-ref-pointed-at-a-schema-with-a-different-type` | ✅ |
| `dif-013-ref-replaced-in-a-description-with-a-reference-cycle` | ✅ |
| `gen-001-type-array-with-null` | N/A |
| `gen-002-nullable-in-3-0` | N/A |
| `gen-003-const` | N/A |
| `gen-004-numeric-exclusive-minimum` | N/A |
| `gen-005-prefix-items` | N/A |
| `gen-006-ref-with-description` | N/A |
| `gen-007-null-in-enum` | N/A |
| `gen-008-multiple-types` | N/A |
| `gen-009-discriminator-mapping` | N/A |
| `gen-010-oneof-distinguished-by-const` | N/A |
| `gen-011-nullable-ref-with-anyof` | N/A |
| `gen-012-pattern-starting-with-slash` | N/A |
| `res-001-relative-ref-to-another-file` | N/A |
| `res-002-relative-ref-uses-the-referring-file` | N/A |
| `res-003-id-sets-the-base-uri` | N/A |
| `res-004-ref-siblings-apply-in-3-1` | N/A |
| `res-005-ref-siblings-ignored-in-3-0` | N/A |
| `res-006-json-pointer-escapes` | N/A |
| `res-007-internal-ref-in-a-referenced-file` | N/A |
| `res-008-reference-cycle` | N/A |
| `res-009-path-item-ref` | N/A |
| `res-010-percent-encoded-pointer` | N/A |
| `res-011-object-type-kept` | N/A |
| `res-012-type-array-kept` | N/A |
| `res-013-exclusive-bounds-kept` | N/A |
| `res-014-typeless-schema-in-another-file` | N/A |
| `res-015-required-only-oneof-kept` | N/A |

## Failure details

- `dif-003-response-enum-value-added` · **openapi-changes**: reported not breaking, expected the opposite
- `dif-006-nullable-rewritten-as-a-type-array` · **openapi-changes**: reported breaking, expected the opposite
- `dif-009-request-property-becomes-nullable` · **openapi-changes**: reported breaking, expected the opposite
- `dif-010-required-added-next-to-a-ref` · **openapi-changes**: reported not breaking, expected the opposite
