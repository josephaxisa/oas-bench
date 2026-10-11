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
