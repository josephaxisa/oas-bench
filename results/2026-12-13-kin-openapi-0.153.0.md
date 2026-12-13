# oasbench scorecard, 2026-12-13

✅ pass · ❌ fail · ⚠️ tool error · N/A the tool does not do this kind of work.

## Summary (passed / applicable)

| Tool | Version | resolve | All |
| --- | --- | --- | --- |
| kin-openapi | `0.153.0` | 14 / 15 | **14 / 15** |

## Results

| Case | kin-openapi |
| --- | --- |
| `res-001-relative-ref-to-another-file` | ✅ |
| `res-002-relative-ref-uses-the-referring-file` | ✅ |
| `res-003-id-sets-the-base-uri` | ❌ |
| `res-004-ref-siblings-apply-in-3-1` | ✅ |
| `res-005-ref-siblings-ignored-in-3-0` | ✅ |
| `res-006-json-pointer-escapes` | ✅ |
| `res-007-internal-ref-in-a-referenced-file` | ✅ |
| `res-008-reference-cycle` | ✅ |
| `res-009-path-item-ref` | ✅ |
| `res-010-percent-encoded-pointer` | ✅ |
| `res-011-object-type-kept` | ✅ |
| `res-012-type-array-kept` | ✅ |
| `res-013-exclusive-bounds-kept` | ✅ |
| `res-014-typeless-schema-in-another-file` | ✅ |
| `res-015-required-only-oneof-kept` | ✅ |

## Failure details

- `res-003-id-sets-the-base-uri` · **kin-openapi**: /components/schemas/Pet: reference left unresolved: /components/schemas/tag
