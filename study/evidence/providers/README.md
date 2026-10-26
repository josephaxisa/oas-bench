# Evidence for the provider study (2026-10-25)

Checks of `study/RESULTS-providers.md` against the tools' raw output. Third-party descriptions are
referenced by their APIs.guru path at commit `f04b8d0`; they are not copied here. Raw outputs of
every tool on every description are kept, outside the repository, in
`.tools/study-runs/providers-2026-10-25/outputs/`.

## P1. prance reads a property named `$ref` as a reference

`p1-ref-property-30.yaml` is written for this study: a schema with one property whose name is
`$ref`. `reproduce.sh` runs the four other resolvers' adapters on it (`output/p1-*.json`): prance
26.7.19.0 (the latest release on PyPI on 2026-10-25) fails with
`ResolutionError: 'dict' object has no attribute 'decode' -- Unable to parse url: {'type': 'string'}`;
swagger-parser, @readme/openapi-parser and redocly keep the property.

- OpenAPI 3.0.4, Schema Object: "properties - Property definitions MUST be a Schema Object and not a
  standard JSON Schema (inline or referenced)." The keys of `properties` are names; no sentence
  makes a key named `$ref` a reference, so this is reported as derived, not as a violation of a
  quoted sentence.

Seen in googleapis.com/discovery/v1 (`JsonSchema.properties.$ref`) and one github.com description.
prance's tracker and default branch were not checked (this study stays local).

## Python client load failures

The study rows keep the first line of each error. `load_failures.py` regenerates the client
(openapi-generator 7.26.0, as the adapter does) and prints the full error for each failed example;
`output/load-failures.txt` holds its output for the 20 failed loads:

- 11 in twinehealth.com: `must validate the regular expression /health_question_definition/[0-9]+`,
  the pattern bug G3.
- 2 refer to a class the generator did not define (twinehealth.com `Data`, codat.io `BrandingButton`).
- 7 in amazonaws.com are `date-time` examples that are not RFC 3339 (`'20161215T193015Z'`,
  `'2021-09-31T15:52:25.573Z'`, `'Wed May 20 13:51:10 PDT 2015'`). The reference validator does not
  assert `format`, so it accepts them; the fault is the description's.

## Version pairs

`pairs_check.py` produces the reports again for every pair where oasdiff and openapi-changes
disagree, and for every pair where an openapi-changes build counts differently from the release,
and keeps them under `.tools/study-runs/providers-2026-10-25/outputs/pairs/`.
`output/pairs-check.jsonl` is its output:

- 31 disagreements: in 23, openapi-changes' breaking changes are all in the `servers` section; in
  the other 8 they include `components` (and in one `paths` and `tags`). oasdiff reports only
  warnings (level 2) for 3 of the 31, and nothing for 28.
- 17 pairs where the #668 branch counts more breaking changes than the release: each count was the
  same on a second run, and every difference is an addition (none removed), mostly
  `object_removed properties` and `property_added required` behind a changed `$ref`. One was read
  by hand: adyen.com HopService 1 → 5, where `invalidFields.items` changes from
  `$ref: ErrorFieldTypeWrapper` (one property, `ErrorFieldType`) to `$ref: ErrorFieldType`. The
  release reports no change behind the `$ref`; the #668 branch reports the removed property.
- 1 pair where libopenapi v0.41.7 counts differently from v0.41.6: googleapis.com content v2 → v2.1,
  122 → 150, also additions only.
