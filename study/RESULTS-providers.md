# Provider impact study, 2026-10-25

Which of the behaviors this suite measures affect the API descriptions of specific providers, by
sector? Corpus: APIs.guru openapi-directory at `f04b8d0bcd39c52e1cf3ad7a5fe744709832ae49`
(2026-04-20), the same snapshot as [RESULTS.md](RESULTS.md). The measures are those of
[README.md](README.md), applied to every description of 82 named providers, plus two that are
new here (e, f). Raw results, one JSON line per description and per version pair:
[data/providers-2026-10-25.jsonl](data/providers-2026-10-25.jsonl). Code: `study/providers.py`
(run, pairs, recount, export) and `study/providers_report.py` (the tables).

Every table under "Tables" is printed by `python -m study.providers report
study/data/providers-2026-10-25.jsonl` and pasted unchanged. Every number has its denominator. "no
effect" means the measure ran and found nothing; "-" means it does not apply (for example, no
example to compare, or no schema of that kind). The findings named in the text were checked
against the raw tool output; the checks are in [evidence/providers/](evidence/providers/).

## Released versions and fix branches

Unless a column or sentence says otherwise, results come from **released** versions: the tools
pinned in `tools.json` (swagger-parser 13.1.0, @readme/openapi-parser 9.1.0, @redocly/openapi-core
2.62.1, prance 26.7.19.0, openapi-generator 7.26.0, oasdiff 1.33.0, openapi-changes 0.2.12). The
sector tables count released-tool findings only.

Three questions needed builds that are not releases. Each is a Go build (go 1.27.2) of a released
tool's tag with one dependency replaced (`go mod edit -replace`), in its own worktree:

| Build | Tool at | Dependency replaced by | Kind |
| --- | --- | --- | --- |
| oasdiff + yaml3 fix | oasdiff v1.33.0 (`322d7ae815`) | yaml3 branch `fix/tab-after-block-scalar-indentation` (`9df5aad068`; the release is v0.0.14, `72f40b7727`) | **fix branch** |
| openapi-changes + libopenapi v0.41.6 | openapi-changes v0.2.12 (`6442847525`) | libopenapi v0.41.6 (`c4c4be74ab`), the version 0.2.12 pins | released library, local build (control) |
| openapi-changes + libopenapi v0.41.7 | same | libopenapi v0.41.7 (`b65dfd8eb3`) | **released library, unreleased build**: no openapi-changes release uses it (0.2.13 also pins v0.41.6) |
| openapi-changes + #668 branch | same | libopenapi `fix-668` (`c7ba868df0`): the pushed PR head `ffb70f048d` plus one local commit that compares each schema pair behind a changed `$ref` once | **fix branch** |

The control build counts exactly what the 0.2.12 release counts on all 119 version pairs (table f).

Environment: macOS 26.5.2 on arm64, Node 22.23.2, Temurin OpenJDK 11.0.32.1 (`-Xmx4g`), Python
3.12.15, pydantic 2.14.0; the reference validator is jsonschema 4.26.0 with openapi-schema-validator
0.9.0 and referencing 0.37.0, as in the earlier studies. Six descriptions ran at a time. The
measures took 24 minutes and the version pairs under 10.

## Short answer

- **27 of the 80 providers with a measured description are affected by at least one released-tool
  finding.** By sector: government 5 of 24, healthcare and life sciences 2 of 11, finance 9 of 20,
  security and identity 3 of 11, infrastructure 7 of 13, transport 1 of 3. Two providers could not
  be measured (below).
- **Resolution is reliable for these providers, except in openapi-generator and prance.**
  swagger-parser, @readme/openapi-parser and redocly agree with the reference on every example
  compared, for every provider, and never fail. openapi-generator's output disagrees on 47 examples
  in 6 descriptions (5 providers), and each of the 47 is explained by exactly one change it makes
  to the description: G1 (8, adyen.com and codat.io), and two not in FINDINGS.md, H1 (19, slack.com
  and apisetu.gov.in) and H2 (20, openbankingproject.ch). Resolvers fail for reasons of their own on 128 descriptions of 17
  providers: prance on 120 (112 of them at its recursion limit of 1, case `res-008`) and
  openapi-generator on 11 (SnakeYAML's size limit); 3 descriptions fail in both.
- **3.1 support (G1, G2) only matters for Adyen and Codat** among these providers: they have all 98
  of the 3.1 descriptions measured (adyen.com 91, codat.io 7). G1 drops `type: object` from 6,291 of 6,952 object schemas in 90
  Adyen descriptions.
- **Python clients**: 13 of 1,341 descriptions do not generate (11 because the YAML exceeds
  SnakeYAML's 3 MiB limit) and 15 generate code that does not import, in 10 providers together.
  The import failures have seven different causes in the generator, three of them invalid Python.
- **oasdiff 1.33.0 cannot read 32 descriptions** (adyen.com 30, codat.io 1, amadeus.com 1) because
  its YAML parser rejects a tab after a block scalar's indentation. **With the yaml3 fix branch,
  31 of the 32 load**; the last then fails on something else (a `definitions` keyword).
- **On the 119 version pairs (adyen.com, googleapis.com, microsoft.com), oasdiff and openapi-changes
  disagree on 31 of the 88 pairs both read**; in 23 of the 31, openapi-changes' only breaking
  changes are removed or changed servers, as in RESULTS.md. **The #668 branch of libopenapi raises
  openapi-changes' breaking-change count in 17 pairs** (adyen.com 508 → 765 over 36 pairs read,
  googleapis.com 4,762 → 4,868, microsoft.com 800 → 832), always by adding changes behind a changed
  `$ref`, which the release misses. libopenapi v0.41.7 changes one pair (googleapis.com content
  v2 → v2.1, 122 → 150).
- **Example quality differs by provider far more than by sector.** apisetu.gov.in: 1,765 of 19,487
  examples rejected by their own schema, in all 181 descriptions; twilio.com and googleapis.com
  have no examples at all.

## What each finding code means

| Code | Finding | Source |
| --- | --- | --- |
| R | A resolver's output accepts an example the reference rejects, or the reverse | measure 3 |
| RE | A resolver fails on the description for a reason of its own (failures caused by the description, such as prance's validation of `default` values, are listed but not counted) | measure 3 |
| G1, G2, G6, G8 | openapi-generator's parsed output makes the change of that name in FINDINGS.md, in at least one schema | measure 3, structural |
| G7 | openapi-generator adds `type: object` to a schema without `type`. FINDINGS.md's G7 needs a schema in a referenced file, which APIs.guru does not have; this is the single-file form found here | measure 3, structural |
| H1 | New: openapi-generator sets `type: array` on a schema with `items`, where the description has no `type` (slack.com) or `type: string` (apisetu.gov.in). In OpenAPI 3.0, as in JSON Schema, `items` applies only to arrays, so the schema accepted other values | measure 3, structural |
| H2 | openapi-generator drops an empty `{}` branch from a `oneOf` (and adds `nullable: true`). Noted once in RESULTS.md | measure 3, structural |
| CG, CI | The Python client does not generate, or does not import | measure 4 |
| CL | A valid component example does not load in the Python client, for a reason in the generator | measure 4 |
| Y | oasdiff 1.33.0 (released yaml3) cannot parse a description that the reference's YAML loaders read | e |
| D | oasdiff 1.33.0 and openapi-changes 0.2.12 give different verdicts on a version pair. Either may be right: there is no shared definition of a breaking change | f |

Structural counts (G, H) compare each schema of the description with the schema at the same
pointer in the generator's output, following references there. They show the change in the
written document whether or not an example exercises it; R shows where it changed an example's
outcome.

## Notes on the providers

**`.local` providers** describe software or interfaces that anyone may run, not an API the named
organisation operates. Each description's server is APIs.guru's placeholder
(`http://<provider>.local`):

| Provider | `info.title` | What it describes |
| --- | --- | --- |
| cdcgov.local | Prime ReportStream | CDC's open-source ReportStream data hub |
| etsi.local | ETSI GS MEC 010-2 - Part 2: Application lifecycle, rules and requirements management | A standard interface, implemented by vendors |
| c19qrserver.local | API for the COVID-19 Tracking QR Code Signin Server. | Self-hosted server software |
| okta.local | Users (Okta API) | Okta's per-customer API, served at each customer's own Okta domain, not self-hosted |
| keycloak.local | Keycloak Admin REST API | Self-hosted identity server |
| conjur.local | Conjur | Self-hosted secrets manager |

**Not measured.** bunq.com (1 description) and atlassian.com (1) do not parse with the study's
YAML loaders (PyYAML, then ruamel.yaml): `ParserError` and `ConstructorError`. oasdiff cannot read
bunq.com either, and can read atlassian.com. 8 descriptions over 8 MB were not measured (github.com
6, microsoft.com graph and graph-beta); oasdiff loading (e) was still checked on them.

**amazonaws.com was run last and in full**: all 369 descriptions of 354 services, about 41 minutes of
tool time over six workers. No sampling was needed.

**Description faults are listed, not counted as findings:** prance's validation rejects 111
descriptions, all for values the specification forbids (a `default` of the wrong type, for which
OpenAPI 3.0.4 says "the value MUST conform to the defined `type`", or unknown root fields);
oasdiff refuses 28 descriptions (healthcare.gov 1, xero.com 1, googleapis.com 26; table e)
whose paths differ only in template names, of which OpenAPI says "Templated paths with the same
hierarchy but different templated names MUST NOT exist as they are identical"; 7 amazonaws.com
examples are `date-time` values that are not RFC 3339.

### New observations, not yet reduced to cases

- **P1, prance**: a property *named* `$ref` is read as a reference, and resolution fails
  (googleapis.com discovery v1, one github.com description). Reduced to a 10-line description in
  [evidence/providers/](evidence/providers/); the other resolvers keep the property.
- **H1, openapi-generator**: described above; 19 examples in slack.com (15) and apisetu.gov.in (4)
  change outcome, and undoing H1 alone restores all 19.
- **openapi-generator Python clients that do not import**, each a different cause (table d): enum
  member names written with quotes (`NUMBER_'ghMINUS_pages'`, 4 github.com descriptions), an enum
  class with an empty base (`class JobTypeID(, Enum)`, gov.bc.ca), a pattern containing a quote that
  ends the string it is written in (amazonaws.com datasync), a schema named `List` that shadows
  `typing.List` (googleapis.com docs and slides), and a field annotated `NoneType` (amazonaws.com
  forecast). The two already in FINDINGS.md (G4) are model modules or classes that are never
  written.
- **SnakeYAML's code-point limit**: openapi-generator stops on 11 descriptions larger than 3 MiB
  (github.com, googleapis.com compute and contentwarehouse, stripe.com, zoom.us, zuora.com,
  amazonaws.com ec2). The limit is a parser default, not a rule of OpenAPI.

None of these has been checked against the tools' default branches or trackers; that needs the
network and was left out.

## Deviations from the protocol

1. **Every description of each named provider**, not the one-per-provider sample of measures 3
   and 4, because the question is per provider.
2. **Size limit 8 MB for measures 3 and 4**, not 1 MB: the 1 MB limit was for a 3 GB machine.
3. **The Python client is generated for every description**, so "generates" and "imports" are known
   for all 1,341; examples are still loaded only from component schemas, as measure 4 defines.
4. **The generator's failure messages are taken from a second run.** The adapter reports the
   generator's first `ERROR` line, which is often a warning; for each failure the study runs the
   generator again and records the first exception line (`cause` in the data).
5. **Measure 5 pairs only plain numeric versions**, as defined. 22 amazonaws.com descriptions named
   by date, and 159 googleapis.com versions such as `v1beta1`, are left out (table "Providers with
   two or more versions"). Pairing dates would be safe to add, but it was not part of the measure.
6. **Two changes were added to the attribution of measure 3 (H1, H2)** after the run, from the saved
   outputs (`study.providers recount`), without running any tool again. The recount reproduced every
   earlier G count exactly before the new ones were added.

## Tables

### Coverage

82 providers, 1351 description files. Measured: 1341 (1243 OAS 3.0, 98 OAS 3.1). Not measured: 8 larger than 8 MB, 2 cannot parse.

### Findings over all providers

Providers with at least one finding from a released tool: 27 of 80 providers with a measured description.

| Code | Finding (released tools) | Providers | Affected | Which |
| --- | --- | --- | --- | --- |
| R | a resolver's output disagrees with the reference on an example | 5 of 80 | 6 of 1341 descriptions | apisetu.gov.in, adyen.com, openbankingproject.ch, codat.io, slack.com |
| RE | a resolver fails on the description for a reason of its own | 17 of 80 | 128 of 1341 descriptions | parliament.uk, tfl.gov.uk, ndhm.gov.in, patientview.org, stripe.com, squareup.com, brex.io, xero.com, codat.io, zuora.com, keycloak.local, conjur.local, microsoft.com, googleapis.com, github.com, zoom.us, amazonaws.com |
| G1 | openapi-generator: type: object dropped | 2 of 80 | 97 of 1341 descriptions | adyen.com, codat.io |
| G2 | openapi-generator: null written as nullable | 2 of 80 | 7 of 1341 descriptions | adyen.com, codat.io |
| G6 | openapi-generator: numeric exclusive bounds written as booleans | 0 of 80 | 0 of 1341 descriptions | no effect |
| G7 | openapi-generator: type: object added (single file) | 5 of 80 | 14 of 1341 descriptions | openbankingproject.ch, anchore.io, github.com, slack.com, amadeus.com |
| G8 | openapi-generator: oneOf emptied | 0 of 80 | 0 of 1341 descriptions | no effect |
| H1 | openapi-generator: type: array set because of items | 4 of 80 | 9 of 1341 descriptions | apisetu.gov.in, github.com, docker.com, slack.com |
| H2 | openapi-generator: empty oneOf branch dropped | 1 of 80 | 1 of 1341 descriptions | openbankingproject.ch |
| CG | Python client does not generate | 8 of 80 | 13 of 1341 descriptions | stripe.com, plaid.com, brex.io, zuora.com, googleapis.com, github.com, zoom.us, amazonaws.com |
| CI | Python client does not import | 5 of 80 | 15 of 1341 descriptions | gov.bc.ca, codat.io, googleapis.com, github.com, amazonaws.com |
| CL | a valid example does not load in the Python client | 2 of 80 | 2 of 1341 descriptions | twinehealth.com, codat.io |
| Y | oasdiff 1.33.0 cannot load the description | 3 of 80 | 32 of 1349 descriptions | adyen.com, codat.io, amadeus.com |
| D | oasdiff and openapi-changes disagree on a version pair | 3 of 80 | 31 of 119 pairs | adyen.com, microsoft.com, googleapis.com |

### By sector

#### Government

| Providers checked | Affected by at least one finding (released tools) | Findings (providers) |
| --- | --- | --- |
| 24 | 5 of 24 | R (1), RE (3), H1 (1), CI (1) |

| Provider | Descriptions measured | Findings (descriptions or pairs) |
| --- | --- | --- |
| va.gov | 4 of 4 | no effect |
| healthcare.gov | 1 of 1 | no effect |
| hhs.gov | 1 of 1 | no effect |
| cdcgov.local | 1 of 1 | no effect |
| nasa.gov | 2 of 2 | no effect |
| fec.gov | 1 of 1 | no effect |
| nrel.gov | 1 of 1 | no effect |
| api.gov.uk | 1 of 1 | no effect |
| parliament.uk | 10 of 10 | RE 3 |
| tfl.gov.uk | 1 of 1 | RE 1 |
| ato.gov.au | 1 of 1 | no effect |
| gov.bc.ca | 9 of 9 | CI 1 |
| bclaws.ca | 1 of 1 | no effect |
| ptv.vic.gov.au | 1 of 1 | no effect |
| highwaysengland.co.uk | 1 of 1 | no effect |
| apisetu.gov.in | 181 of 181 | R 1, H1 1 |
| ndhm.gov.in | 5 of 5 | RE 1 |
| digitallocker.gov.in | 1 of 1 | no effect |
| cowin.gov.cin | 1 of 1 | no effect |
| digitalnz.org | 1 of 1 | no effect |
| openstates.org | 1 of 1 | no effect |
| nsidc.org | 1 of 1 | no effect |
| etsi.local | 1 of 1 | no effect |
| circl.lu | 1 of 1 | no effect |

Unaffected: va.gov, healthcare.gov, hhs.gov, cdcgov.local, nasa.gov, fec.gov, nrel.gov, api.gov.uk, ato.gov.au, bclaws.ca, ptv.vic.gov.au, highwaysengland.co.uk, digitallocker.gov.in, cowin.gov.cin, digitalnz.org, openstates.org, nsidc.org, etsi.local, circl.lu.

#### Healthcare and life sciences

| Providers checked | Affected by at least one finding (released tools) | Findings (providers) |
| --- | --- | --- |
| 11 | 2 of 11 | RE (1), CL (1) |

| Provider | Descriptions measured | Findings (descriptions or pairs) |
| --- | --- | --- |
| drchrono.com | 1 of 1 | no effect |
| patientview.org | 1 of 1 | RE 1 |
| orthanc-server.com | 1 of 1 | no effect |
| twinehealth.com | 1 of 1 | CL 1 |
| mcw.edu | 1 of 1 | no effect |
| monarchinitiative.org | 1 of 1 | no effect |
| opentargets.io | 1 of 1 | no effect |
| wikipathways.org | 1 of 1 | no effect |
| covid19-api.com | 1 of 1 | no effect |
| c19qrserver.local | 1 of 1 | no effect |
| ideaconsult.net | 2 of 2 | no effect |

Unaffected: drchrono.com, orthanc-server.com, mcw.edu, monarchinitiative.org, opentargets.io, wikipathways.org, covid19-api.com, c19qrserver.local, ideaconsult.net.

#### Finance

| Providers checked | Affected by at least one finding (released tools) | Findings (providers) |
| --- | --- | --- |
| 20 | 9 of 20 | R (3), RE (6), G1 (2), G2 (2), G7 (1), H2 (1), CG (4), CI (1), CL (1), Y (2), D (1) |

| Provider | Descriptions measured | Findings (descriptions or pairs) |
| --- | --- | --- |
| stripe.com | 1 of 1 | RE 1, CG 1 |
| adyen.com | 95 of 95 | R 1, G1 90, G2 5, Y 30, D 23 |
| plaid.com | 1 of 1 | CG 1 |
| squareup.com | 1 of 1 | RE 1 |
| klarna.com | 2 of 2 | no effect |
| brex.io | 1 of 1 | RE 1, CG 1 |
| increase.com | 1 of 1 | no effect |
| interactivebrokers.com | 1 of 1 | no effect |
| openfigi.com | 1 of 1 | no effect |
| nbg.gr | 1 of 1 | no effect |
| bunq.com | 0 of 1 | not measured |
| openbanking.org.uk | 5 of 5 | no effect |
| openbankingproject.ch | 1 of 1 | R 1, G7 1, H2 1 |
| nordigen.com | 1 of 1 | no effect |
| yodlee.com | 1 of 1 | no effect |
| xero.com | 6 of 6 | RE 1 |
| codat.io | 7 of 7 | R 2, RE 5, G1 7, G2 2, CI 4, CL 1, Y 1 |
| zuora.com | 1 of 1 | RE 1, CG 1 |
| velopayments.com | 1 of 1 | no effect |
| up.com.au | 1 of 1 | no effect |

Unaffected: klarna.com, increase.com, interactivebrokers.com, openfigi.com, nbg.gr, openbanking.org.uk, nordigen.com, yodlee.com, velopayments.com, up.com.au. Not measured: bunq.com (1 cannot parse: ParserError).

#### Security and identity

| Providers checked | Affected by at least one finding (released tools) | Findings (providers) |
| --- | --- | --- |
| 11 | 3 of 11 | RE (2), G7 (1) |

| Provider | Descriptions measured | Findings (descriptions or pairs) |
| --- | --- | --- |
| 1password.com | 1 of 1 | no effect |
| snyk.io | 1 of 1 | no effect |
| anchore.io | 1 of 1 | G7 1 |
| probely.com | 1 of 1 | no effect |
| threatjammer.com | 1 of 1 | no effect |
| okta.local | 1 of 1 | no effect |
| keycloak.local | 1 of 1 | RE 1 |
| conjur.local | 1 of 1 | RE 1 |
| authentiq.io | 1 of 1 | no effect |
| fraudlabspro.com | 2 of 2 | no effect |
| ipqualityscore.com | 1 of 1 | no effect |

Unaffected: 1password.com, snyk.io, probely.com, threatjammer.com, okta.local, authentiq.io, fraudlabspro.com, ipqualityscore.com.

#### Infrastructure

| Providers checked | Affected by at least one finding (released tools) | Findings (providers) |
| --- | --- | --- |
| 13 | 7 of 13 | R (1), RE (5), G7 (2), H1 (3), CG (4), CI (3), D (2) |

| Provider | Descriptions measured | Findings (descriptions or pairs) |
| --- | --- | --- |
| mozilla.com | 1 of 1 | no effect |
| microsoft.com | 14 of 16 | RE 2, D 3 |
| googleapis.com | 498 of 498 | RE 80, CG 4, CI 2, D 5 |
| github.com | 14 of 20 | RE 3, G7 10, H1 5, CG 3, CI 4 |
| apple.com | 2 of 2 | no effect |
| docker.com | 3 of 3 | H1 2 |
| twilio.com | 45 of 45 | no effect |
| slack.com | 2 of 2 | R 1, G7 1, H1 1 |
| zoom.us | 1 of 1 | RE 1, CG 1 |
| atlassian.com | 0 of 1 | not measured |
| redhat.com | 1 of 1 | no effect |
| openai.com | 1 of 1 | no effect |
| amazonaws.com | 369 of 369 | RE 24, CG 1, CI 4 |

Unaffected: mozilla.com, apple.com, twilio.com, redhat.com, openai.com. Not measured: atlassian.com (1 cannot parse: ConstructorError).

#### Transport

| Providers checked | Affected by at least one finding (released tools) | Findings (providers) |
| --- | --- | --- |
| 3 | 1 of 3 | G7 (1), Y (1) |

| Provider | Descriptions measured | Findings (descriptions or pairs) |
| --- | --- | --- |
| lufthansa.com | 2 of 2 | no effect |
| amadeus.com | 5 of 5 | G7 1, Y 1 |
| deutschebahn.com | 1 of 1 | no effect |

Unaffected: lufthansa.com, deutschebahn.com.

### a. Constructs (measure 1)

| Provider | Constructs used (descriptions using it, of descriptions measured) |
| --- | --- |
| va.gov | $ref with constraint keywords beside it 1 of 4; nullable: true 2 of 4 |
| healthcare.gov | none of them |
| hhs.gov | none of them |
| cdcgov.local | discriminator 1 of 1 |
| nasa.gov | none of them |
| fec.gov | nullable: true 1 of 1 |
| nrel.gov | none of them |
| api.gov.uk | none of them |
| parliament.uk | nullable: true 8 of 10; recursive component schema 3 of 10 |
| tfl.gov.uk | recursive component schema 1 of 1 |
| ato.gov.au | none of them |
| gov.bc.ca | none of them |
| bclaws.ca | none of them |
| ptv.vic.gov.au | none of them |
| highwaysengland.co.uk | none of them |
| apisetu.gov.in | none of them |
| ndhm.gov.in | recursive component schema 1 of 5 |
| digitallocker.gov.in | none of them |
| cowin.gov.cin | none of them |
| digitalnz.org | none of them |
| openstates.org | none of them |
| nsidc.org | none of them |
| etsi.local | none of them |
| circl.lu | none of them |
| drchrono.com | none of them |
| patientview.org | recursive component schema 1 of 1 |
| orthanc-server.com | none of them |
| twinehealth.com | none of them |
| mcw.edu | none of them |
| monarchinitiative.org | none of them |
| opentargets.io | none of them |
| wikipathways.org | none of them |
| covid19-api.com | none of them |
| c19qrserver.local | none of them |
| ideaconsult.net | none of them |
| stripe.com | nullable: true 1 of 1; recursive component schema 1 of 1 |
| adyen.com | $ref with constraint keywords beside it 2 of 95; type array including null 5 of 95 |
| plaid.com | nullable: true 1 of 1 |
| squareup.com | recursive component schema 1 of 1 |
| klarna.com | none of them |
| brex.io | none of them |
| increase.com | nullable: true 1 of 1 |
| interactivebrokers.com | none of them |
| openfigi.com | nullable: true 1 of 1 |
| nbg.gr | nullable: true 1 of 1 |
| bunq.com | none of them |
| openbanking.org.uk | none of them |
| openbankingproject.ch | none of them |
| nordigen.com | nullable: true 1 of 1 |
| yodlee.com | none of them |
| xero.com | $ref with constraint keywords beside it 1 of 6; recursive component schema 1 of 6 |
| codat.io | $ref with constraint keywords beside it 6 of 7; nullable: true 7 of 7; type array including null 2 of 7; recursive component schema 7 of 7 |
| zuora.com | none of them |
| velopayments.com | nullable: true 1 of 1; discriminator 1 of 1 |
| up.com.au | nullable: true 1 of 1 |
| 1password.com | none of them |
| snyk.io | nullable: true 1 of 1 |
| anchore.io | nullable: true 1 of 1 |
| probely.com | none of them |
| threatjammer.com | none of them |
| okta.local | none of them |
| keycloak.local | recursive component schema 1 of 1 |
| conjur.local | none of them |
| authentiq.io | none of them |
| fraudlabspro.com | none of them |
| ipqualityscore.com | none of them |
| mozilla.com | none of them |
| microsoft.com | nullable: true 14 of 14; recursive component schema 2 of 14 |
| googleapis.com | recursive component schema 77 of 498 |
| github.com | nullable: true 13 of 14 |
| apple.com | nullable: true 1 of 2; discriminator 1 of 2 |
| docker.com | $ref with constraint keywords beside it 1 of 3; nullable: true 3 of 3 |
| twilio.com | $ref with constraint keywords beside it 32 of 45; nullable: true 45 of 45 |
| slack.com | nullable: true 1 of 2 |
| zoom.us | none of them |
| atlassian.com | none of them |
| redhat.com | nullable: true 1 of 1 |
| openai.com | nullable: true 1 of 1 |
| amazonaws.com | recursive component schema 23 of 369 |
| lufthansa.com | none of them |
| amadeus.com | none of them |
| deutschebahn.com | none of them |

### b. Examples against their own schemas (measure 2)

| Provider | Examples rejected by their own schema | Not evaluated | Descriptions with a rejected example |
| --- | --- | --- | --- |
| va.gov | 32 of 285 | 1 | 3 of 4 |
| healthcare.gov | no examples | 0 | - |
| hhs.gov | no examples | 0 | - |
| cdcgov.local | 3 of 49 | 0 | 1 of 1 |
| nasa.gov | no examples | 0 | - |
| fec.gov | 1 of 1 | 0 | 1 of 1 |
| nrel.gov | no examples | 0 | - |
| api.gov.uk | no effect | 0 | 0 of 1 |
| parliament.uk | no examples | 0 | - |
| tfl.gov.uk | no examples | 0 | - |
| ato.gov.au | no effect | 0 | 0 of 1 |
| gov.bc.ca | 5 of 114 | 0 | 1 of 4 |
| bclaws.ca | no examples | 0 | - |
| ptv.vic.gov.au | no examples | 0 | - |
| highwaysengland.co.uk | no examples | 0 | - |
| apisetu.gov.in | 1765 of 19487 | 0 | 181 of 181 |
| ndhm.gov.in | 13 of 342 | 0 | 4 of 5 |
| digitallocker.gov.in | 27 of 148 | 0 | 1 of 1 |
| cowin.gov.cin | no examples | 0 | - |
| digitalnz.org | 5 of 30 | 0 | 1 of 1 |
| openstates.org | 2 of 102 | 0 | 1 of 1 |
| nsidc.org | no examples | 0 | - |
| etsi.local | no effect | 0 | 0 of 1 |
| circl.lu | no examples | 0 | - |
| drchrono.com | no examples | 0 | - |
| patientview.org | no examples | 0 | - |
| orthanc-server.com | 2 of 70 | 0 | 1 of 1 |
| twinehealth.com | 19 of 132 | 0 | 1 of 1 |
| mcw.edu | no examples | 0 | - |
| monarchinitiative.org | no examples | 0 | - |
| opentargets.io | no effect | 0 | 0 of 1 |
| wikipathways.org | no examples | 0 | - |
| covid19-api.com | no examples | 0 | - |
| c19qrserver.local | no effect | 0 | 0 of 1 |
| ideaconsult.net | 2 of 59 | 0 | 2 of 2 |
| stripe.com | no examples | 0 | - |
| adyen.com | 854 of 5606 | 0 | 40 of 86 |
| plaid.com | 6 of 200 | 0 | 1 of 1 |
| squareup.com | 33 of 200 | 0 | 1 of 1 |
| klarna.com | no effect | 0 | 0 of 1 |
| brex.io | no effect | 0 | 0 of 1 |
| increase.com | 15 of 200 | 0 | 1 of 1 |
| interactivebrokers.com | no examples | 0 | - |
| openfigi.com | no examples | 0 | - |
| nbg.gr | no effect | 0 | 0 of 1 |
| bunq.com | no examples | 0 | - |
| openbanking.org.uk | no examples | 0 | - |
| openbankingproject.ch | 43 of 152 | 0 | 1 of 1 |
| nordigen.com | 3 of 200 | 0 | 1 of 1 |
| yodlee.com | no examples | 0 | - |
| xero.com | 113 of 570 | 0 | 6 of 6 |
| codat.io | 43 of 501 | 0 | 7 of 7 |
| zuora.com | 51 of 200 | 0 | 1 of 1 |
| velopayments.com | 18 of 200 | 0 | 1 of 1 |
| up.com.au | no effect | 0 | 0 of 1 |
| 1password.com | 2 of 25 | 0 | 1 of 1 |
| snyk.io | 14 of 200 | 0 | 1 of 1 |
| anchore.io | no effect | 0 | 0 of 1 |
| probely.com | 2 of 87 | 0 | 1 of 1 |
| threatjammer.com | no examples | 0 | - |
| okta.local | no effect | 0 | 0 of 1 |
| keycloak.local | no examples | 0 | - |
| conjur.local | no effect | 0 | 0 of 1 |
| authentiq.io | no examples | 0 | - |
| fraudlabspro.com | no effect | 0 | 0 of 2 |
| ipqualityscore.com | no effect | 0 | 0 of 1 |
| mozilla.com | no examples | 0 | - |
| microsoft.com | 80 of 1558 | 0 | 8 of 14 |
| googleapis.com | no examples | 0 | - |
| github.com | 5 of 2800 | 0 | 1 of 14 |
| apple.com | 1 of 20 | 0 | 1 of 1 |
| docker.com | 11 of 361 | 0 | 3 of 3 |
| twilio.com | no examples | 0 | - |
| slack.com | 34 of 200 | 0 | 1 of 1 |
| zoom.us | 62 of 200 | 0 | 1 of 1 |
| atlassian.com | no examples | 0 | - |
| redhat.com | 3 of 30 | 0 | 1 of 1 |
| openai.com | 8 of 55 | 0 | 1 of 1 |
| amazonaws.com | 34 of 866 | 22 | 11 of 41 |
| lufthansa.com | no examples | 0 | - |
| amadeus.com | 13 of 195 | 0 | 2 of 5 |
| deutschebahn.com | no examples | 0 | - |

### c. Resolver agreement (measure 3), released tools

| Provider | swagger-parser | readme-openapi-parser | redocly | prance | openapi-generator |
| --- | --- | --- | --- | --- | --- |
| va.gov | no effect | no effect | no effect | no effect | no effect |
| healthcare.gov | no effect | no effect | no effect | no effect | no effect |
| hhs.gov | no effect | no effect | no effect | no effect | no effect |
| cdcgov.local | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| nasa.gov | no effect | no effect | no effect | no effect | no effect |
| fec.gov | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| nrel.gov | no effect | no effect | no effect | no effect | no effect |
| api.gov.uk | no effect | no effect | no effect | no effect | no effect |
| parliament.uk | no effect | no effect | no effect | fails on 3 of 10 | no effect |
| tfl.gov.uk | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| ato.gov.au | no effect | no effect | no effect | no effect | no effect |
| gov.bc.ca | no effect | no effect | no effect | fails on 1 of 9 | no effect |
| bclaws.ca | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| ptv.vic.gov.au | no effect | no effect | no effect | no effect | no effect |
| highwaysengland.co.uk | no effect | no effect | no effect | no effect | no effect |
| apisetu.gov.in | no effect | no effect | no effect | no effect | 4 of 19487 examples disagree |
| ndhm.gov.in | no effect | no effect | no effect | fails on 1 of 5 | no effect |
| digitallocker.gov.in | no effect | no effect | no effect | no effect | no effect |
| cowin.gov.cin | no effect | no effect | no effect | no effect | no effect |
| digitalnz.org | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| openstates.org | no effect | no effect | no effect | no effect | no effect |
| nsidc.org | no effect | no effect | no effect | no effect | no effect |
| etsi.local | no effect | no effect | no effect | no effect | no effect |
| circl.lu | no effect | no effect | no effect | no effect | no effect |
| drchrono.com | no effect | no effect | no effect | no effect | no effect |
| patientview.org | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| orthanc-server.com | no effect | no effect | no effect | no effect | no effect |
| twinehealth.com | no effect | no effect | no effect | no effect | no effect |
| mcw.edu | no effect | no effect | no effect | no effect | no effect |
| monarchinitiative.org | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| opentargets.io | no effect | no effect | no effect | no effect | no effect |
| wikipathways.org | no effect | no effect | no effect | no effect | no effect |
| covid19-api.com | no effect | no effect | no effect | no effect | no effect |
| c19qrserver.local | no effect | no effect | no effect | no effect | no effect |
| ideaconsult.net | no effect | no effect | no effect | no effect | no effect |
| stripe.com | no effect | no effect | no effect | fails on 1 of 1 | fails on 1 of 1 |
| adyen.com | no effect | no effect | no effect | fails on 2 of 95 | 1 of 5399 examples disagree |
| plaid.com | no effect | no effect | no effect | no effect | no effect |
| squareup.com | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| klarna.com | no effect | no effect | no effect | no effect | no effect |
| brex.io | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| increase.com | no effect | no effect | no effect | no effect | no effect |
| interactivebrokers.com | no effect | no effect | no effect | no effect | no effect |
| openfigi.com | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| nbg.gr | no effect | no effect | no effect | no effect | no effect |
| bunq.com | - | - | - | - | - |
| openbanking.org.uk | no effect | no effect | no effect | no effect | no effect |
| openbankingproject.ch | no effect | no effect | no effect | no effect | 20 of 152 examples disagree |
| nordigen.com | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| yodlee.com | no effect | no effect | no effect | no effect | no effect |
| xero.com | no effect | no effect | no effect | fails on 1 of 6 | no effect |
| codat.io | no effect | no effect | no effect | fails on 5 of 7 | 7 of 498 examples disagree |
| zuora.com | no effect | no effect | no effect | fails on 1 of 1 | fails on 1 of 1 |
| velopayments.com | no effect | no effect | no effect | no effect | no effect |
| up.com.au | no effect | no effect | no effect | no effect | no effect |
| 1password.com | no effect | no effect | no effect | no effect | no effect |
| snyk.io | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| anchore.io | no effect | no effect | no effect | no effect | no effect |
| probely.com | no effect | no effect | no effect | no effect | no effect |
| threatjammer.com | no effect | no effect | no effect | no effect | no effect |
| okta.local | no effect | no effect | no effect | no effect | no effect |
| keycloak.local | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| conjur.local | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| authentiq.io | no effect | no effect | no effect | no effect | no effect |
| fraudlabspro.com | no effect | no effect | no effect | no effect | no effect |
| ipqualityscore.com | no effect | no effect | no effect | no effect | no effect |
| mozilla.com | no effect | no effect | no effect | no effect | no effect |
| microsoft.com | no effect | no effect | no effect | fails on 2 of 14 | no effect |
| googleapis.com | no effect | no effect | no effect | fails on 79 of 498 | fails on 4 of 498 |
| github.com | no effect | no effect | no effect | fails on 2 of 14 | fails on 3 of 14 |
| apple.com | no effect | no effect | no effect | no effect | no effect |
| docker.com | no effect | no effect | no effect | no effect | no effect |
| twilio.com | no effect | no effect | no effect | no effect | no effect |
| slack.com | no effect | no effect | no effect | no effect | 15 of 200 examples disagree |
| zoom.us | no effect | no effect | no effect | fails on 1 of 1 | fails on 1 of 1 |
| atlassian.com | - | - | - | - | - |
| redhat.com | no effect | no effect | no effect | no effect | no effect |
| openai.com | no effect | no effect | no effect | fails on 1 of 1 | no effect |
| amazonaws.com | no effect | no effect | no effect | fails on 116 of 369 | fails on 1 of 369 |
| lufthansa.com | no effect | no effect | no effect | no effect | no effect |
| amadeus.com | no effect | no effect | no effect | fails on 1 of 5 | no effect |
| deutschebahn.com | no effect | no effect | no effect | no effect | no effect |

### c. Resolver failures by cause

| Tool | Cause | Fault of | Descriptions | Providers |
| --- | --- | --- | --- | --- |
| openapi-generator | YAML larger than SnakeYAML's 3 MiB code-point limit | tool | 11 | amazonaws.com, github.com, googleapis.com, stripe.com, zoom.us, zuora.com |
| prance | recursion limit of 1 (res-008) | tool | 112 | amazonaws.com, codat.io, googleapis.com, keycloak.local, microsoft.com, ndhm.gov.in, parliament.uk, patientview.org, stripe.com, tfl.gov.uk, xero.com |
| prance | validation rejects the description | description | 111 | adyen.com, amadeus.com, amazonaws.com, bclaws.ca, cdcgov.local, digitalnz.org, fec.gov, github.com, googleapis.com, gov.bc.ca, monarchinitiative.org, nordigen.com, openai.com, openfigi.com, snyk.io, zoom.us, zuora.com |
| prance | percent-encoded { or } in a reference (res-010) | tool | 5 | brex.io, codat.io, conjur.local |
| prance | a property named $ref read as a reference (P1) | tool | 2 | github.com, googleapis.com |
| prance | other: ValueError: hour must be in 0..23 | tool | 1 | squareup.com |

### c. openapi-generator 7.26.0: changes in its parsed output

| Provider | G1: type: object dropped | G2: null written as nullable | G6: numeric exclusive bounds written as booleans | G7: type: object added | G8: oneOf emptied | H1: type: array set because of items | H2: empty oneOf branch dropped | Disagreements explained by |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| va.gov | - | - | - | no effect | - | - | - | - |
| healthcare.gov | - | - | - | no effect | - | - | - | - |
| hhs.gov | - | - | - | no effect | - | - | - | - |
| cdcgov.local | - | - | - | no effect | - | - | - | - |
| nasa.gov | - | - | - | no effect | - | - | - | - |
| fec.gov | - | - | - | - | - | - | - | - |
| nrel.gov | - | - | - | no effect | - | - | - | - |
| api.gov.uk | - | - | - | - | - | - | - | - |
| parliament.uk | - | - | - | no effect | - | - | - | - |
| tfl.gov.uk | - | - | - | - | - | - | - | - |
| ato.gov.au | - | - | - | - | - | - | - | - |
| gov.bc.ca | - | - | - | - | - | - | - | - |
| bclaws.ca | - | - | - | - | - | - | - | - |
| ptv.vic.gov.au | - | - | - | no effect | - | - | - | - |
| highwaysengland.co.uk | - | - | - | - | - | - | - | - |
| apisetu.gov.in | - | - | - | no effect | - | 10 of 10 schemas in 1 descriptions | - | H1 4 (of 4) |
| ndhm.gov.in | - | - | - | - | - | - | - | - |
| digitallocker.gov.in | - | - | - | no effect | - | - | - | - |
| cowin.gov.cin | - | - | - | - | - | - | - | - |
| digitalnz.org | - | - | - | - | - | - | - | - |
| openstates.org | - | - | - | no effect | - | - | - | - |
| nsidc.org | - | - | - | - | - | - | - | - |
| etsi.local | - | - | - | no effect | - | - | - | - |
| circl.lu | - | - | - | - | - | - | - | - |
| drchrono.com | - | - | - | - | - | - | - | - |
| patientview.org | - | - | - | no effect | - | - | - | - |
| orthanc-server.com | - | - | - | no effect | - | - | - | - |
| twinehealth.com | - | - | - | no effect | - | - | - | - |
| mcw.edu | - | - | - | - | - | - | - | - |
| monarchinitiative.org | - | - | - | - | - | - | - | - |
| opentargets.io | - | - | - | - | - | - | - | - |
| wikipathways.org | - | - | - | no effect | - | - | - | - |
| covid19-api.com | - | - | - | - | - | - | - | - |
| c19qrserver.local | - | - | - | - | - | - | - | - |
| ideaconsult.net | - | - | - | - | - | - | - | - |
| stripe.com | - | - | - | - | - | - | - | - |
| adyen.com | 6291 of 6952 schemas in 90 descriptions | 35 of 35 schemas in 5 descriptions | - | no effect | - | - | - | G1 1 (of 1) |
| plaid.com | - | - | - | no effect | - | - | - | - |
| squareup.com | - | - | - | no effect | - | - | - | - |
| klarna.com | - | - | - | - | - | - | - | - |
| brex.io | - | - | - | no effect | - | - | - | - |
| increase.com | - | - | - | - | - | - | - | - |
| interactivebrokers.com | - | - | - | - | - | - | - | - |
| openfigi.com | - | - | - | - | - | - | - | - |
| nbg.gr | - | - | - | - | - | - | - | - |
| bunq.com | - | - | - | - | - | - | - | - |
| openbanking.org.uk | - | - | - | - | - | - | - | - |
| openbankingproject.ch | - | - | - | 8 of 8 schemas in 1 descriptions | - | - | 8 of 8 schemas in 1 descriptions | H2 20 (of 20) |
| nordigen.com | - | - | - | no effect | - | - | - | - |
| yodlee.com | - | - | - | - | - | - | - | - |
| xero.com | - | - | - | no effect | - | - | - | - |
| codat.io | 298 of 445 schemas in 7 descriptions | 200 of 200 schemas in 2 descriptions | - | no effect | - | - | - | G1 7 (of 7) |
| zuora.com | - | - | - | - | - | - | - | - |
| velopayments.com | - | - | - | no effect | - | - | - | - |
| up.com.au | - | - | - | no effect | - | - | - | - |
| 1password.com | - | - | - | no effect | - | - | - | - |
| snyk.io | - | - | - | no effect | - | - | - | - |
| anchore.io | - | - | - | 1 of 9 schemas in 1 descriptions | - | - | - | - |
| probely.com | - | - | - | no effect | - | - | - | - |
| threatjammer.com | - | - | - | no effect | - | - | - | - |
| okta.local | - | - | - | - | - | - | - | - |
| keycloak.local | - | - | - | - | - | - | - | - |
| conjur.local | - | - | - | - | - | - | - | - |
| authentiq.io | - | - | - | no effect | - | - | - | - |
| fraudlabspro.com | - | - | - | - | - | - | - | - |
| ipqualityscore.com | - | - | - | - | - | - | - | - |
| mozilla.com | - | - | - | no effect | - | - | - | - |
| microsoft.com | - | - | - | no effect | - | - | - | - |
| googleapis.com | - | - | - | no effect | - | - | - | - |
| github.com | - | - | - | 50 of 198 schemas in 10 descriptions | - | 5 of 5 schemas in 5 descriptions | - | - |
| apple.com | - | - | - | no effect | - | - | - | - |
| docker.com | - | - | - | no effect | - | 3 of 3 schemas in 2 descriptions | - | - |
| twilio.com | - | - | - | no effect | - | - | - | - |
| slack.com | - | - | - | 6 of 39 schemas in 1 descriptions | - | 28 of 28 schemas in 1 descriptions | - | H1 15 (of 15) |
| zoom.us | - | - | - | - | - | - | - | - |
| atlassian.com | - | - | - | - | - | - | - | - |
| redhat.com | - | - | - | - | - | - | - | - |
| openai.com | - | - | - | no effect | - | - | - | - |
| amazonaws.com | - | - | - | no effect | - | - | - | - |
| lufthansa.com | - | - | - | - | - | - | - | - |
| amadeus.com | - | - | - | 2 of 18 schemas in 1 descriptions | - | - | - | - |
| deutschebahn.com | - | - | - | - | - | - | - | - |

### d. openapi-generator 7.26.0 Python client (measure 4)

| Provider | Client generates | Generated client imports | Timed out | Valid component examples that fail to load |
| --- | --- | --- | --- | --- |
| va.gov | 4 of 4 | 4 of 4 | 0 | - |
| healthcare.gov | 1 of 1 | 1 of 1 | 0 | - |
| hhs.gov | 1 of 1 | 1 of 1 | 0 | - |
| cdcgov.local | 1 of 1 | 1 of 1 | 0 | - |
| nasa.gov | 2 of 2 | 2 of 2 | 0 | - |
| fec.gov | 1 of 1 | 1 of 1 | 0 | - |
| nrel.gov | 1 of 1 | 1 of 1 | 0 | - |
| api.gov.uk | 1 of 1 | 1 of 1 | 0 | - |
| parliament.uk | 10 of 10 | 10 of 10 | 0 | - |
| tfl.gov.uk | 1 of 1 | 1 of 1 | 0 | - |
| ato.gov.au | 1 of 1 | 1 of 1 | 0 | - |
| gov.bc.ca | 9 of 9 | 8 of 9 | 0 | - |
| bclaws.ca | 1 of 1 | 1 of 1 | 0 | - |
| ptv.vic.gov.au | 1 of 1 | 1 of 1 | 0 | - |
| highwaysengland.co.uk | 1 of 1 | 1 of 1 | 0 | - |
| apisetu.gov.in | 181 of 181 | 181 of 181 | 0 | - |
| ndhm.gov.in | 5 of 5 | 5 of 5 | 0 | - |
| digitallocker.gov.in | 1 of 1 | 1 of 1 | 0 | - |
| cowin.gov.cin | 1 of 1 | 1 of 1 | 0 | - |
| digitalnz.org | 1 of 1 | 1 of 1 | 0 | - |
| openstates.org | 1 of 1 | 1 of 1 | 0 | - |
| nsidc.org | 1 of 1 | 1 of 1 | 0 | - |
| etsi.local | 1 of 1 | 1 of 1 | 0 | - |
| circl.lu | 1 of 1 | 1 of 1 | 0 | - |
| drchrono.com | 1 of 1 | 1 of 1 | 0 | - |
| patientview.org | 1 of 1 | 1 of 1 | 0 | - |
| orthanc-server.com | 1 of 1 | 1 of 1 | 0 | - |
| twinehealth.com | 1 of 1 | 1 of 1 | 0 | 12 of 16 |
| mcw.edu | 1 of 1 | 1 of 1 | 0 | - |
| monarchinitiative.org | 1 of 1 | 1 of 1 | 0 | - |
| opentargets.io | 1 of 1 | 1 of 1 | 0 | - |
| wikipathways.org | 1 of 1 | 1 of 1 | 0 | - |
| covid19-api.com | 1 of 1 | 1 of 1 | 0 | - |
| c19qrserver.local | 1 of 1 | 1 of 1 | 0 | - |
| ideaconsult.net | 2 of 2 | 2 of 2 | 0 | - |
| stripe.com | 0 of 1 | 0 of 0 | 0 | - |
| adyen.com | 95 of 95 | 95 of 95 | 0 | - |
| plaid.com | 0 of 1 | 0 of 0 | 0 | - |
| squareup.com | 1 of 1 | 1 of 1 | 0 | 0 of 48 |
| klarna.com | 2 of 2 | 2 of 2 | 0 | - |
| brex.io | 0 of 1 | 0 of 0 | 0 | - |
| increase.com | 1 of 1 | 1 of 1 | 0 | 0 of 38 |
| interactivebrokers.com | 1 of 1 | 1 of 1 | 0 | - |
| openfigi.com | 1 of 1 | 1 of 1 | 0 | - |
| nbg.gr | 1 of 1 | 1 of 1 | 0 | - |
| bunq.com | 0 of 0 | 0 of 0 | 0 | - |
| openbanking.org.uk | 5 of 5 | 5 of 5 | 0 | - |
| openbankingproject.ch | 1 of 1 | 1 of 1 | 0 | 0 of 6 |
| nordigen.com | 1 of 1 | 1 of 1 | 0 | - |
| yodlee.com | 1 of 1 | 1 of 1 | 0 | - |
| xero.com | 6 of 6 | 6 of 6 | 0 | 0 of 5 |
| codat.io | 7 of 7 | 3 of 7 | 0 | 1 of 11 |
| zuora.com | 0 of 1 | 0 of 0 | 0 | - |
| velopayments.com | 1 of 1 | 1 of 1 | 0 | 0 of 42 |
| up.com.au | 1 of 1 | 1 of 1 | 0 | - |
| 1password.com | 1 of 1 | 1 of 1 | 0 | - |
| snyk.io | 1 of 1 | 1 of 1 | 0 | - |
| anchore.io | 1 of 1 | 1 of 1 | 0 | - |
| probely.com | 1 of 1 | 1 of 1 | 0 | 0 of 4 |
| threatjammer.com | 1 of 1 | 1 of 1 | 0 | - |
| okta.local | 1 of 1 | 1 of 1 | 0 | - |
| keycloak.local | 1 of 1 | 1 of 1 | 0 | - |
| conjur.local | 1 of 1 | 1 of 1 | 0 | - |
| authentiq.io | 1 of 1 | 1 of 1 | 0 | - |
| fraudlabspro.com | 2 of 2 | 2 of 2 | 0 | - |
| ipqualityscore.com | 1 of 1 | 1 of 1 | 0 | - |
| mozilla.com | 1 of 1 | 1 of 1 | 0 | - |
| microsoft.com | 14 of 14 | 14 of 14 | 0 | - |
| googleapis.com | 494 of 498 | 492 of 494 | 0 | - |
| github.com | 11 of 14 | 7 of 11 | 0 | - |
| apple.com | 2 of 2 | 2 of 2 | 0 | - |
| docker.com | 3 of 3 | 3 of 3 | 0 | 0 of 12 |
| twilio.com | 45 of 45 | 45 of 45 | 0 | - |
| slack.com | 2 of 2 | 2 of 2 | 0 | - |
| zoom.us | 0 of 1 | 0 of 0 | 0 | - |
| atlassian.com | 0 of 0 | 0 of 0 | 0 | - |
| redhat.com | 1 of 1 | 1 of 1 | 0 | - |
| openai.com | 1 of 1 | 1 of 1 | 0 | - |
| amazonaws.com | 368 of 369 | 364 of 368 | 0 | 7 of 664 |
| lufthansa.com | 2 of 2 | 2 of 2 | 0 | - |
| amadeus.com | 5 of 5 | 5 of 5 | 0 | 0 of 9 |
| deutschebahn.com | 1 of 1 | 1 of 1 | 0 | - |

### d. Python client failures by cause

| Outcome | Cause | Fault of | Count | Providers |
| --- | --- | --- | --- | --- |
| example does not load | pattern starting with / read as /literal/flags (G3) | tool | 11 | twinehealth.com |
| does not generate | YAML larger than SnakeYAML's 3 MiB code-point limit | tool | 11 | amazonaws.com, github.com, googleapis.com, stripe.com, zoom.us, zuora.com |
| example does not load | date-time example not RFC 3339 | description | 7 | amazonaws.com |
| does not import | imports a model module it did not write | tool | 5 | amazonaws.com, codat.io |
| does not import | enum member names written with quotes: NUMBER_'ghMINUS_pages' | tool | 4 | github.com |
| example does not load | refers to a class it did not define | tool | 2 | codat.io, twinehealth.com |
| does not generate | Codegen Property not yet supported in getPydanticType | tool | 2 | brex.io, plaid.com |
| does not import | a schema named List shadows typing.List | tool | 2 | googleapis.com |
| does not import | enum class written with an empty base: class JobTypeID(, Enum) | tool | 1 | gov.bc.ca |
| does not import | refers to a class it did not define | tool | 1 | codat.io |
| does not import | a pattern containing a quote breaks the string literal it is written in | tool | 1 | amazonaws.com |
| does not import | a field annotated NoneType | tool | 1 | amazonaws.com |

### e. oasdiff 1.33.0 loading

| Provider | Descriptions | Loads: yaml3 v0.0.14 (released) | Loads: yaml3 fix branch |  |
| --- | --- | --- | --- | --- |
| va.gov | 4 | 4 of 4 | 4 of 4 | no effect |
| healthcare.gov | 1 | 0 of 1; duplicate path 1 | 0 of 1; duplicate path 1 |  |
| hhs.gov | 1 | 1 of 1 | 1 of 1 | no effect |
| cdcgov.local | 1 | 1 of 1 | 1 of 1 | no effect |
| nasa.gov | 2 | 2 of 2 | 2 of 2 | no effect |
| fec.gov | 1 | 1 of 1 | 1 of 1 | no effect |
| nrel.gov | 1 | 1 of 1 | 1 of 1 | no effect |
| api.gov.uk | 1 | 1 of 1 | 1 of 1 | no effect |
| parliament.uk | 10 | 10 of 10 | 10 of 10 | no effect |
| tfl.gov.uk | 1 | 1 of 1 | 1 of 1 | no effect |
| ato.gov.au | 1 | 1 of 1 | 1 of 1 | no effect |
| gov.bc.ca | 9 | 9 of 9 | 9 of 9 | no effect |
| bclaws.ca | 1 | 1 of 1 | 1 of 1 | no effect |
| ptv.vic.gov.au | 1 | 1 of 1 | 1 of 1 | no effect |
| highwaysengland.co.uk | 1 | 1 of 1 | 1 of 1 | no effect |
| apisetu.gov.in | 181 | 181 of 181 | 181 of 181 | no effect |
| ndhm.gov.in | 5 | 5 of 5 | 5 of 5 | no effect |
| digitallocker.gov.in | 1 | 1 of 1 | 1 of 1 | no effect |
| cowin.gov.cin | 1 | 1 of 1 | 1 of 1 | no effect |
| digitalnz.org | 1 | 1 of 1 | 1 of 1 | no effect |
| openstates.org | 1 | 1 of 1 | 1 of 1 | no effect |
| nsidc.org | 1 | 1 of 1 | 1 of 1 | no effect |
| etsi.local | 1 | 1 of 1 | 1 of 1 | no effect |
| circl.lu | 1 | 1 of 1 | 1 of 1 | no effect |
| drchrono.com | 1 | 1 of 1 | 1 of 1 | no effect |
| patientview.org | 1 | 1 of 1 | 1 of 1 | no effect |
| orthanc-server.com | 1 | 1 of 1 | 1 of 1 | no effect |
| twinehealth.com | 1 | 1 of 1 | 1 of 1 | no effect |
| mcw.edu | 1 | 1 of 1 | 1 of 1 | no effect |
| monarchinitiative.org | 1 | 1 of 1 | 1 of 1 | no effect |
| opentargets.io | 1 | 1 of 1 | 1 of 1 | no effect |
| wikipathways.org | 1 | 1 of 1 | 1 of 1 | no effect |
| covid19-api.com | 1 | 1 of 1 | 1 of 1 | no effect |
| c19qrserver.local | 1 | 1 of 1 | 1 of 1 | no effect |
| ideaconsult.net | 2 | 2 of 2 | 2 of 2 | no effect |
| stripe.com | 1 | 1 of 1 | 1 of 1 | no effect |
| adyen.com | 95 | 65 of 95; yaml 30 | 95 of 95 |  |
| plaid.com | 1 | 1 of 1 | 1 of 1 | no effect |
| squareup.com | 1 | 1 of 1 | 1 of 1 | no effect |
| klarna.com | 2 | 2 of 2 | 2 of 2 | no effect |
| brex.io | 1 | 1 of 1 | 1 of 1 | no effect |
| increase.com | 1 | 1 of 1 | 1 of 1 | no effect |
| interactivebrokers.com | 1 | 1 of 1 | 1 of 1 | no effect |
| openfigi.com | 1 | 1 of 1 | 1 of 1 | no effect |
| nbg.gr | 1 | 1 of 1 | 1 of 1 | no effect |
| bunq.com | 1 | 0 of 1; unparseable 1 | 0 of 1; unparseable 1 |  |
| openbanking.org.uk | 5 | 5 of 5 | 5 of 5 | no effect |
| openbankingproject.ch | 1 | 1 of 1 | 1 of 1 | no effect |
| nordigen.com | 1 | 1 of 1 | 1 of 1 | no effect |
| yodlee.com | 1 | 1 of 1 | 1 of 1 | no effect |
| xero.com | 6 | 5 of 6; duplicate path 1 | 5 of 6; duplicate path 1 |  |
| codat.io | 7 | 5 of 7; yaml 1; schema field of the wrong type 1 | 5 of 7; other: Error: failed to load base spec from "<dir>/openapi.yaml": bad data in "#/compon 1; schema field of the wrong type 1 |  |
| zuora.com | 1 | 1 of 1 | 1 of 1 | no effect |
| velopayments.com | 1 | 1 of 1 | 1 of 1 | no effect |
| up.com.au | 1 | 1 of 1 | 1 of 1 | no effect |
| 1password.com | 1 | 1 of 1 | 1 of 1 | no effect |
| snyk.io | 1 | 1 of 1 | 1 of 1 | no effect |
| anchore.io | 1 | 1 of 1 | 1 of 1 | no effect |
| probely.com | 1 | 1 of 1 | 1 of 1 | no effect |
| threatjammer.com | 1 | 1 of 1 | 1 of 1 | no effect |
| okta.local | 1 | 1 of 1 | 1 of 1 | no effect |
| keycloak.local | 1 | 1 of 1 | 1 of 1 | no effect |
| conjur.local | 1 | 1 of 1 | 1 of 1 | no effect |
| authentiq.io | 1 | 1 of 1 | 1 of 1 | no effect |
| fraudlabspro.com | 2 | 2 of 2 | 2 of 2 | no effect |
| ipqualityscore.com | 1 | 1 of 1 | 1 of 1 | no effect |
| mozilla.com | 1 | 1 of 1 | 1 of 1 | no effect |
| microsoft.com | 16 | 15 of 16; other: timed out after 120 s 1 | 15 of 16; other: timed out after 120 s 1 |  |
| googleapis.com | 498 | 472 of 498; duplicate path 26 | 472 of 498; duplicate path 26 |  |
| github.com | 20 | 20 of 20 | 20 of 20 | no effect |
| apple.com | 2 | 2 of 2 | 2 of 2 | no effect |
| docker.com | 3 | 3 of 3 | 3 of 3 | no effect |
| twilio.com | 45 | 45 of 45 | 45 of 45 | no effect |
| slack.com | 2 | 2 of 2 | 2 of 2 | no effect |
| zoom.us | 1 | 1 of 1 | 1 of 1 | no effect |
| atlassian.com | 1 | 1 of 1 | 1 of 1 | no effect |
| redhat.com | 1 | 1 of 1 | 1 of 1 | no effect |
| openai.com | 1 | 1 of 1 | 1 of 1 | no effect |
| amazonaws.com | 369 | 369 of 369 | 369 of 369 | no effect |
| lufthansa.com | 2 | 2 of 2 | 2 of 2 | no effect |
| amadeus.com | 5 | 4 of 5; yaml 1 | 5 of 5 |  |
| deutschebahn.com | 1 | 1 of 1 | 1 of 1 | no effect |

### f. Providers with two or more versions

| Provider | APIs with two or more versions | Their descriptions | APIs paired | Consecutive pairs | Versions left out (not plain numbers, such as dates or v1beta1) |
| --- | --- | --- | --- | --- | --- |
| adyen.com | 13 | 77 | 13 | 64 | 0 |
| microsoft.com | 4 | 14 | 4 | 10 | 0 |
| googleapis.com | 129 | 328 | 35 | 45 | 159 |
| amazonaws.com | 7 | 22 | 0 | 0 | 22 |

### f. Version pairs (measure 5) and openapi-changes breaking-change counts

| Provider | Pairs | oasdiff 1.33.0 / openapi-changes 0.2.12 (released) | oasdiff 1.33.0 + yaml3 fix branch | openapi-changes 0.2.12 release (libopenapi v0.41.6) | 0.2.12 built with libopenapi v0.41.6 | with v0.41.7 | with the #668 branch (fix) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| adyen.com | 64 | error / error: 28; not breaking / breaking: 23; breaking / breaking: 13 | not breaking: 45; breaking: 19 | 508 in 36 of 64 pairs read | 508 in 36 of 64 pairs read; 0 pairs differ from the release | 508 in 36 of 64 pairs read; 0 pairs differ from the release | 765 in 36 of 64 pairs read; 9 pairs differ from the release |
| microsoft.com | 10 | breaking / breaking: 7; not breaking / breaking: 3 | breaking: 7; not breaking: 3 | 800 in 10 of 10 pairs read | 800 in 10 of 10 pairs read; 0 pairs differ from the release | 800 in 10 of 10 pairs read; 0 pairs differ from the release | 832 in 10 of 10 pairs read; 2 pairs differ from the release |
| googleapis.com | 45 | breaking / breaking: 36; not breaking / breaking: 5; error / breaking: 3; not breaking / not breaking: 1 | breaking: 36; not breaking: 6; error: 3 | 4762 in 45 of 45 pairs read | 4762 in 45 of 45 pairs read; 0 pairs differ from the release | 4790 in 45 of 45 pairs read; 1 pairs differ from the release | 4868 in 45 of 45 pairs read; 6 pairs differ from the release |

## GitHub corpus: repositories of government, military, healthcare, finance and security organisations

The 2,258 pool descriptions of [RESULTS-github.md](RESULTS-github.md) were tagged by owner: an
owner is tagged when it is an organisation of one of the five sectors, judged from its name and
what is publicly known about it. No repository metadata was fetched for this, so a tag is a
judgment, not a lookup. The tags are in
[data/github-sector-tags-2026-10-25.jsonl](data/github-sector-tags-2026-10-25.jsonl); the code and
the full owner lists are in `study/github_sectors.py`, and the tables below are printed by
`python -m study.github_sectors study/data --markdown`.

134 repositories of 111 owners are tagged: government 35, military 1, healthcare 23, finance 28,
security 47. The owners named as examples, department-of-veterans-affairs, cisagov and nhsdigital,
have no repository in the pool; GSA and GSA-TTS do. Some tagged owners published a description that
is not an API of their sector (a sample or test application); the Organisation column says so.

Not tagged:

- **Owners whose name suggests a sector but that could not be identified** without fetching
  metadata: Vigil-SOC, kontext-security, GuardianWAF, IronSecCo, opendefender, sslboard,
  NHID-Clinical, aetna000, VTB-LINK, nexi-lab, GMWalletApp, finmap-org, EUDIPLO, au-research,
  Dstack-TEE. (`Ghent/capacitarr` is media software, not the city.)
- **Organisations in neighbouring sectors**: billing software (getlago, useautumn), blockchain
  platforms (cardano-foundation, celo-org, solana-foundation, ethereum, hiero-ledger, hashgraph,
  MystenLabs), and public research or transport bodies (SchweizerischeBundesbahnen,
  UnionInternationalCheminsdeFer, DiamondLightSource, ddbj, ITISFoundation). Crypto exchanges and
  wallets are tagged as finance.

### Measures already computed

Measures 1 and 2 ran on the whole pool on 2026-10-11, so they exist for all 134 (below). Measures 3
and 4 ran on the 90-description sample, which contains 2 of the 134:

- **MinBZK/nl-wallet** (government, OAS 3.1.1, 2 files). The description has no examples, so
  measure 3 compared 0 examples. swagger-parser, @readme/openapi-parser, redocly and
  openapi-generator resolved it; prance failed in its validation step because a schema says
  `type: int`, which is not a JSON Schema type (a fault of the description). Measure 4: no
  component examples, so nothing to load.
- **Sage-Bionetworks/sage-monorepo** (healthcare, biomedical research, OAS 3.0.3, 65 files). 119 of
  119 examples compared by swagger-parser, @readme/openapi-parser, redocly and prance, 64 by
  openapi-generator (55 not evaluated): no disagreement for any tool. Measure 4: no component
  examples.

Neither has a row in `data/github-attribution.jsonl`.

**Measures 3 and 4 were not run on the other 132.** Their files are not stored on this machine (the
GitHub study's file store is not part of the repository), and fetching them means contacting GitHub,
which this run avoided. Measures 1 and 2 come from `data/github-pool-measures.jsonl` and were not
computed again.

### Tagged repositories

| Sector | Repositories | OAS 3.1 | Multi-file | 3.1 descriptions using nullable | Examples rejected by their own schema | Descriptions with a rejected example | In the sample |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Government | 35 | 28 of 35 | 4 of 35 | 4 of 28 | 41 of 811 | 8 of 21 | 1 |
| Military | 1 | 1 of 1 | 0 of 1 | 0 of 1 | 0 of 3 | 0 of 1 | 0 |
| Healthcare | 23 | 22 of 23 | 3 of 23 | 1 of 22 | 37 of 790 | 5 of 18 | 1 |
| Finance | 28 | 24 of 28 | 2 of 28 | 6 of 24 | 47 of 2056 | 10 of 21 | 0 |
| Security | 47 | 43 of 47 | 3 of 47 | 3 of 43 | 47 of 2528 | 7 of 37 | 0 |

| Repository | Sector | Organisation | Stars | OAS | Files | Constructs (measure 1) | Examples rejected (measure 2) | In the 90-description sample |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `betagouv/conseillers-entreprises` | Government | France, beta.gouv.fr | 17 | 3.1.1 | 1 | type array with null | no examples | no |
| `BRP-API/Haal-Centraal-BRP-bevragen` | Government | Netherlands, Haal Centraal BRP (RvIG) | 39 | 3.1.2 | 88 | discriminator | 0 of 16 | no |
| `communitiesuk/epb-register-api` | Government | UK Ministry of Housing, Communities and Local Government | 12 | 3.1.0 | 1 | nullable, oneOf, $ref with siblings | 4 of 200 | no |
| `diggsweden/DCAT-AP-SE-Processor` | Government | Sweden, Agency for Digital Government | 11 | 3.1.0 | 1 | none | 0 of 1 | no |
| `digital-go-jp/abr-geocoder` | Government | Japan, Digital Agency | 174 | 3.1.0 | 1 | nullable | 15 of 84 | no |
| `eu-cdse/documentation` | Government | Copernicus Data Space Ecosystem (EU / ESA) | 28 | 3.1.0 | 1 | nullable, type array with null, oneOf, discriminator, $ref with siblings | 6 of 57 | no |
| `eu-digital-identity-wallet/eudi-doc-standards-and-technical-specifications` | Government | European Commission, EU Digital Identity Wallet | 52 | 3.1.0 | 1 | oneOf | no examples | no |
| `eu-federation-gateway-service/efgs-federation-gateway` | Government | EU Federation Gateway Service (COVID-19 apps) | 60 | 3.0.1 | 1 | none | 0 of 21 | no |
| `EWC-consortium/eudi-wallet-rfcs` | Government | EU Digital Identity Wallet Consortium (EU large-scale pilot) | 71 | 3.1.0 | 32 | oneOf | 0 of 11 | no |
| `govuk-one-login/authentication-api` | Government | UK Government Digital Service, GOV.UK One Login | 19 | 3.0.1 | 1 | none | no examples | no |
| `GSA-TTS/pic-standards` | Government | US GSA Technology Transformation Services | 12 | 3.1.0 | 1 | none | no examples | no |
| `GSA/open-gsa-redesign` | Government | US General Services Administration | 68 | 3.1.0 | 1 | oneOf | 0 of 2 | no |
| `HKPC-1967/spring-ant` | Government | Hong Kong Productivity Council (statutory body) (a Spring application template) | 22 | 3.1.0 | 1 | none | 0 of 7 | no |
| `hmcts/opal-fines-service` | Government | UK HM Courts and Tribunals Service | 12 | 3.1.1 | 5 | nullable, type array with null, oneOf, $ref with siblings | 0 of 5 | no |
| `island-is/island.is` | Government | Iceland, Digital Iceland | 443 | 3.0.1 | 1 | nullable | no examples | no |
| `it-at-m/Wahllokalsystem` | Government | City of Munich IT | 16 | 3.1.0 | 1 | none | no examples | no |
| `italia/ansc` | Government | Italy, Developers Italia | 29 | 3.1.0 | 1 | $ref with siblings | 4 of 193 | no |
| `Logius-standaarden/API-Design-Rules` | Government | Netherlands, Logius | 24 | 3.0.3 | 1 | none | no examples | no |
| `MinBZK/amt` | Government | Netherlands Ministry of the Interior | 10 | 3.1.0 | 1 | none | no examples | no |
| `MinBZK/nl-wallet` | Government | Netherlands Ministry of the Interior | 255 | 3.1.1 | 2 | type array with null, oneOf | no examples | yes |
| `mosip/documentation` | Government | MOSIP, national ID platform used by governments (not itself a government body) | 54 | 3.0.1 | 1 | none | no examples | no |
| `mosip/esignet` | Government | MOSIP, national ID platform used by governments (not itself a government body) | 39 | 3.1.0 | 1 | const, oneOf, discriminator | 1 of 80 | no |
| `mosip/esignet-signup` | Government | MOSIP, national ID platform used by governments (not itself a government body) | 14 | 3.1.0 | 1 | type array with null, const | 0 of 12 | no |
| `nationalarchives/ds-find-caselaw-docs` | Government | UK National Archives | 16 | 3.1.1 | 1 | none | 0 of 8 | no |
| `NatLabRockies/torc` | Government | National Laboratory of the Rockies, formerly NREL (US DOE) (workflow software) | 19 | 3.1.0 | 1 | type array with null, oneOf | no examples | no |
| `nobid-consortium/payment-reference-documentation` | Government | NOBID consortium (EU large-scale pilot, wallet payments) | 12 | 3.1.0 | 1 | none | 0 of 14 | no |
| `opencadc/science-platform` | Government | Canadian Astronomy Data Centre (National Research Council Canada) | 16 | 3.1.0 | 1 | none | no examples | no |
| `ORNL/flowcept` | Government | Oak Ridge National Laboratory (US DOE) (workflow provenance software) | 39 | 3.1.0 | 1 | none | no examples | no |
| `pagopa/pagopa-api` | Government | Italy, PagoPA S.p.A. (state-owned payments platform) | 24 | 3.0.1 | 1 | none | 0 of 7 | no |
| `proconnect-gouv/proconnect-identite` | Government | France, ProConnect (DINUM) | 42 | 3.1.0 | 1 | type array with null | 0 of 14 | no |
| `refugies-info/karfur` | Government | France, refugies.info (interministerial delegation for refugees) | 32 | 3.1.0 | 1 | none | 4 of 28 | no |
| `spbgovbr-vlibras/vlibras-translator-api` | Government | Brazil, VLibras (federal government) | 18 | 3.0.0 | 1 | none | 3 of 18 | no |
| `swiyu-admin-ch/swiyu-issuer` | Government | Switzerland, federal e-ID (swiyu) | 17 | 3.1.0 | 1 | type array with null | 4 of 29 | no |
| `swiyu-admin-ch/swiyu-verifier` | Government | Switzerland, federal e-ID (swiyu) | 22 | 3.1.0 | 1 | none | no examples | no |
| `TheMdTF/mdtf-public` | Government | Maryland Test Facility (US DHS Science and Technology) | 16 | 3.1.0 | 1 | none | 0 of 4 | no |
| `NSWC-Crane/C-PAT` | Military | Naval Surface Warfare Center Crane (US Navy) | 23 | 3.1.2 | 1 | type array with null, oneOf | 0 of 3 | no |
| `aignostics/python-sdk` | Healthcare | Aignostics (pathology) | 14 | 3.1.0 | 1 | none | 0 of 85 | no |
| `bihealth/reev` | Healthcare | Berlin Institute of Health | 11 | 3.1.0 | 1 | const | 0 of 11 | no |
| `cdisc-org/DDF-RA` | Healthcare | CDISC (clinical data standards) | 54 | 3.1.0 | 1 | const | no examples | no |
| `cytomine/cytomine` | Healthcare | Cytomine (digital pathology) | 25 | 3.1.0 | 1 | nullable | 0 of 14 | no |
| `DataBiosphere/consent` | Healthcare | Data Biosphere (biomedical data, Broad Institute) | 11 | 3.1.2 | 280 | type array with null | 5 of 56 | no |
| `elexis/elexis-3-core` | Healthcare | Elexis (Swiss medical practice software) | 19 | 3.1.0 | 1 | $ref with siblings | 0 of 2 | no |
| `gematik/api-popp` | Healthcare | gematik, German national agency for digital health | 10 | 3.1.0 | 1 | const | 0 of 6 | no |
| `gematik/app-Authenticator` | Healthcare | gematik, German national agency for digital health | 15 | 3.1.0 | 1 | none | 1 of 9 | no |
| `gematik/app-Tiger` | Healthcare | gematik, German national agency for digital health | 26 | 3.1.0 | 1 | none | 0 of 13 | no |
| `gematik/spec-VSDM2` | Healthcare | gematik, German national agency for digital health | 10 | 3.1.0 | 1 | none | 0 of 4 | no |
| `gematik/zeta` | Healthcare | gematik, German national agency for digital health | 14 | 3.1.0 | 6 | const, oneOf, discriminator | 0 of 3 | no |
| `HealthIntersections/FHIRsmith` | Healthcare | Health Intersections (FHIR) | 21 | 3.1.0 | 1 | oneOf | 0 of 15 | no |
| `informatici/openhospital-api` | Healthcare | Informatici Senza Frontiere, Open Hospital | 47 | 3.1.0 | 1 | none | 12 of 200 | no |
| `informatici/openhospital-ui` | Healthcare | Informatici Senza Frontiere, Open Hospital | 53 | 3.1.0 | 1 | none | 12 of 200 | no |
| `med-united/epa4all` | Healthcare | med-united, German healthcare IT community | 25 | 3.1.0 | 1 | $ref with siblings | 7 of 21 | no |
| `med-united/popp-smartphone-konnektor` | Healthcare | med-united, German healthcare IT community | 10 | 3.1.0 | 1 | const | 0 of 6 | no |
| `openregulatory/eudamed-api` | Healthcare | OpenRegulatory (medical device regulation) | 20 | 3.1.0 | 1 | none | no examples | no |
| `rvohealth/psychic` | Healthcare | RVO Health (a web framework's test application, not a health API) | 17 | 3.1.0 | 1 | type array with null | no examples | no |
| `Sage-Bionetworks/sage-monorepo` | Healthcare | Sage Bionetworks (biomedical research) | 29 | 3.0.3 | 65 | nullable, oneOf, $ref with siblings | 0 of 119 | yes |
| `tidepool-org/TidepoolApi` | Healthcare | Tidepool (diabetes data) | 12 | 3.1.0 | 1 | none | 0 of 21 | no |
| `uc-cdis/metadata-service` | Healthcare | University of Chicago Center for Translational Data Science (biomedical data) | 19 | 3.1.0 | 1 | none | no examples | no |
| `UMEssen/DICOM-RST` | Healthcare | University Medicine Essen | 28 | 3.1.0 | 1 | none | 0 of 5 | no |
| `varfish-org/mehari` | Healthcare | VarFish (clinical variant analysis, BIH) | 33 | 3.1.0 | 1 | type array with null, oneOf | no examples | no |
| `1inch/1inch-sdk-go` | Finance | 1inch (crypto exchange) | 24 | 3.0.0 | 1 | none | 2 of 7 | no |
| `AbacatePay/documentation` | Finance | AbacatePay (payments) | 51 | 3.1.0 | 1 | nullable | 14 of 200 | no |
| `Adyen/adyen-openapi` | Finance | Adyen | 80 | 3.1.0 | 1 | nullable, type array with null, oneOf, discriminator | 0 of 200 | no |
| `checkmarble/marble-backend` | Finance | Marble (fraud and AML for financial institutions) | 52 | 3.1.0 | 1 | oneOf | no examples | no |
| `databolsahq/databolsa` | Finance | DataBolsa (market and credit data) | 16 | 3.1.0 | 1 | type array with null, const, oneOf | no examples | no |
| `enablebanking/open_banking_eidas_broker` | Finance | Enable Banking (open banking) | 21 | 3.0.2 | 1 | none | 0 of 6 | no |
| `finlabsuk/open-banking-connector` | Finance | Finlabs UK (open banking) | 44 | 3.0.4 | 1 | nullable | no examples | no |
| `finternet-io/specs` | Finance | Finternet | 32 | 3.1.0 | 1 | none | 0 of 9 | no |
| `formancehq/fctl` | Finance | Formance (financial ledger) | 11 | 3.1.0 | 1 | none | no examples | no |
| `guidewire-oss/fern-platform` | Finance | Guidewire (insurance software) (a test-reporting platform, not an insurance API) | 458 | 3.1.0 | 1 | nullable | no examples | no |
| `interledger/open-payments-php` | Finance | Interledger Foundation (payments) | 10 | 3.1.0 | 2 | oneOf, $ref with siblings | 9 of 32 | no |
| `interledger/rafiki` | Finance | Interledger Foundation (payments) | 359 | 3.1.0 | 1 | nullable, oneOf | 0 of 6 | no |
| `jup-ag/docs` | Finance | Jupiter (crypto exchange) | 10 | 3.1.0 | 1 | type array with null | 0 of 7 | no |
| `jup-ag/rfq-webhook-toolkit` | Finance | Jupiter (crypto exchange) | 31 | 3.1.0 | 1 | type array with null | 4 of 24 | no |
| `Kucoin/kucoin-universal-sdk` | Finance | KuCoin (crypto exchange) | 56 | 3.0.1 | 1 | none | 3 of 3 | no |
| `LerianStudio/midaz` | Finance | Lerian (banking ledger) | 450 | 3.1.0 | 1 | type array with null | 0 of 145 | no |
| `LerianStudio/midaz-sdk-golang` | Finance | Lerian (banking ledger) | 12 | 3.1.0 | 1 | type array with null | 0 of 145 | no |
| `lightsparkdev/grid-api` | Finance | Lightspark (Bitcoin payments) | 27 | 3.1.0 | 912 | type array with null, oneOf, discriminator | 0 of 200 | no |
| `mugraph-payments/mugraph` | Finance | Mugraph (payments) | 23 | 3.1.0 | 1 | type array with null, oneOf | 0 of 6 | no |
| `QuantConnect/Documentation` | Finance | QuantConnect (trading) | 263 | 3.1.0 | 1 | type array with null, oneOf, $ref with siblings | 3 of 200 | no |
| `revolut-engineering/revolut-openapi` | Finance | Revolut | 64 | 3.1.0 | 1 | none | 5 of 200 | no |
| `Snaplii-Inc/agent-to-merchant-payments` | Finance | Snaplii (payments) | 813 | 3.1.0 | 1 | type array with null | 0 of 24 | no |
| `stellar/stellar-docs` | Finance | Stellar Development Foundation (payments network) | 141 | 3.1.0 | 1 | type array with null, oneOf | 2 of 200 | no |
| `tonkeeper/ton-console` | Finance | Tonkeeper (crypto wallet) | 88 | 3.1.1 | 1 | oneOf, discriminator | 2 of 200 | no |
| `tonkeeper/tonapi-js` | Finance | Tonkeeper (crypto wallet) | 86 | 3.1.0 | 1 | prefixItems | 3 of 200 | no |
| `trezor/blockbook` | Finance | Trezor (crypto wallet) | 796 | 3.1.0 | 1 | oneOf | 0 of 42 | no |
| `ynab/ynab-sdk-js` | Finance | YNAB (personal finance) | 239 | 3.1.1 | 1 | nullable, type array with null | no examples | no |
| `ynab/ynab-sdk-python` | Finance | YNAB (personal finance) | 52 | 3.1.1 | 1 | nullable, type array with null | no examples | no |
| `Abblix/Oidc.Server.GettingStarted` | Security | Abblix (OpenID Connect) | 12 | 3.1.1 | 1 | type array with null | no examples | no |
| `alpha-omega-security/scrutineer` | Security | OpenSSF Alpha-Omega | 246 | 3.1.0 | 1 | nullable, oneOf | no examples | no |
| `caido/doc-developer` | Security | Caido (web security testing) | 10 | 3.1.0 | 1 | type array with null, oneOf | no examples | no |
| `cbomkit/cbomkit` | Security | CBOMkit (cryptography inventory) | 147 | 3.1.0 | 1 | none | 0 of 1 | no |
| `chaitin/MagicChat` | Security | Chaitin Tech | 32 | 3.0.3 | 1 | none | no examples | no |
| `chaitin/MonkeyCode` | Security | Chaitin Tech | 4816 | 3.1.0 | 1 | type array with null, const, oneOf | 0 of 3 | no |
| `checkmarx-ts/checkmarx-python-sdk` | Security | Checkmarx | 31 | 3.1.0 | 1 | oneOf, $ref with siblings | 0 of 6 | no |
| `confidential-containers/trustee` | Security | Confidential Containers (CNCF) | 186 | 3.1.0 | 1 | oneOf, discriminator | 0 of 2 | no |
| `Cosmian/kms` | Security | Cosmian (encryption) | 363 | 3.1.0 | 1 | oneOf | 0 of 16 | no |
| `CycloneDX/transparency-exchange-api` | Security | OWASP CycloneDX | 120 | 3.1.1 | 1 | const | 0 of 74 | no |
| `DarkNavySecurity/web3-exploit-analysis` | Security | DarkNavy (security research) | 30 | 3.1.0 | 1 | nullable | 22 of 200 | no |
| `decentralized-identity/universal-registrar` | Security | Decentralized Identity Foundation | 90 | 3.1.0 | 1 | oneOf, discriminator | 2 of 28 | no |
| `decentralized-identity/universal-resolver` | Security | Decentralized Identity Foundation | 644 | 3.1.0 | 1 | oneOf | 0 of 18 | no |
| `descope-sample-apps/descope-fastapi-sample-app` | Security | Descope (authentication), sample apps (sample application) | 28 | 3.1.0 | 1 | none | no examples | no |
| `Devolutions/devolutions-gateway` | Security | Devolutions (privileged access) | 162 | 3.1.0 | 1 | nullable, $ref with siblings | no examples | no |
| `ferriskey/ferriskey` | Security | FerrisKey (identity) | 722 | 3.1.0 | 1 | type array with null, oneOf | no examples | no |
| `fingerprintjs/dotnet-sdk` | Security | Fingerprint (fraud detection) | 21 | 3.1.1 | 1 | const, oneOf, discriminator | 0 of 200 | no |
| `fingerprintjs/node-sdk` | Security | Fingerprint (fraud detection) | 27 | 3.1.1 | 1 | const, oneOf, discriminator | 0 of 200 | no |
| `fingerprintjs/openapi` | Security | Fingerprint (fraud detection) | 11 | 3.1.1 | 135 | const, oneOf, discriminator, $ref with siblings | 0 of 111 | no |
| `fingerprintjs/php-sdk` | Security | Fingerprint (fraud detection) | 34 | 3.1.1 | 1 | const, oneOf, discriminator | 0 of 200 | no |
| `fingerprintjs/python-sdk` | Security | Fingerprint (fraud detection) | 24 | 3.1.1 | 1 | const, oneOf, discriminator | 0 of 200 | no |
| `fortanix/salmiac` | Security | Fortanix | 21 | 3.1.0 | 1 | oneOf | no examples | no |
| `FriendlyCaptcha/friendly-challenge` | Security | Friendly Captcha | 452 | 3.0.1 | 1 | none | 0 of 1 | no |
| `guacsec/trustify` | Security | GUAC (OpenSSF supply chain security) | 80 | 3.1.0 | 1 | type array with null, oneOf | 0 of 5 | no |
| `hoophq/hoop` | Security | hoop.dev (access gateway) | 831 | 3.1.0 | 1 | none | no examples | no |
| `hyperledger-identus/cloud-agent` | Security | Hyperledger Identus (identity) | 96 | 3.1.0 | 1 | const, oneOf, discriminator | 3 of 198 | no |
| `IntelligenceX/SDK` | Security | Intelligence X | 555 | 3.1.0 | 1 | none | 0 of 29 | no |
| `Keyfactor/signserver-ce` | Security | Keyfactor (PKI) | 437 | 3.1.0 | 1 | $ref with siblings | 0 of 35 | no |
| `mend/renovate-ce-ee` | Security | Mend.io | 318 | 3.1.0 | 1 | type array with null, const, oneOf | 0 of 25 | no |
| `MISP/misp-feedback` | Security | MISP (threat intelligence) | 15 | 3.1.0 | 1 | none | 0 of 1 | no |
| `openid/authzen` | Security | OpenID Foundation | 164 | 3.0.4 | 1 | none | 1 of 18 | no |
| `opentdf/platform` | Security | OpenTDF (data encryption) | 52 | 3.1.0 | 1 | const, oneOf, $ref with siblings | 0 of 3 | no |
| `PaloAltoNetworks/pan.dev` | Security | Palo Alto Networks | 80 | 3.1.0 | 1 | const, oneOf, discriminator | 0 of 36 | no |
| `persona-id/persona-openapi` | Security | Persona (identity verification) | 22 | 3.1.0 | 878 | type array with null, const, oneOf, discriminator, $ref with siblings | 0 of 200 | no |
| `pomerium/pomerium` | Security | Pomerium (identity-aware proxy) | 5033 | 3.1.0 | 1 | type array with null, const, oneOf, discriminator | 0 of 9 | no |
| `practisec/pwnedhub` | Security | PractiSec (security training) | 124 | 3.0.3 | 1 | none | 0 of 27 | no |
| `RedHatProductSecurity/aegis-ai` | Security | Red Hat Product Security | 32 | 3.1.0 | 1 | none | 0 of 12 | no |
| `RedHatProductSecurity/osim` | Security | Red Hat Product Security | 14 | 3.1.0 | 1 | oneOf | 0 of 9 | no |
| `secunet-AG/hwaas` | Security | secunet Security Networks | 43 | 3.1.0 | 1 | const, oneOf | 0 of 4 | no |
| `Security-Onion-Solutions/securityonion-docs` | Security | Security Onion Solutions | 95 | 3.1.0 | 1 | none | 0 of 200 | no |
| `seontechnologies/playwright-utils` | Security | SEON (fraud prevention) (a test utility's sample application) | 109 | 3.1.0 | 1 | type array with null | 0 of 60 | no |
| `snyk/go-application-framework` | Security | Snyk | 18 | 3.1.3 | 1 | oneOf, discriminator | 0 of 97 | no |
| `spiffe/tornjak` | Security | SPIFFE (CNCF workload identity) | 103 | 3.1.0 | 1 | oneOf, $ref with siblings | 2 of 83 | no |
| `strongdm/cxdb` | Security | StrongDM (access) | 520 | 3.1.0 | 1 | none | no examples | no |
| `teamhanko/docs` | Security | Hanko (passkeys) | 12 | 3.1.0 | 1 | none | 9 of 9 | no |
| `teamhanko/passkeys` | Security | Hanko (passkeys) | 172 | 3.1.0 | 1 | type array with null | 8 of 8 | no |
| `zitadel/nextgen` | Security | ZITADEL (identity) | 25 | 3.1.0 | 484 | const, oneOf, discriminator | 0 of 200 | no |

## Limits

- **82 providers chosen by name**, not at random; several are dominated by one large family of
  descriptions (apisetu.gov.in 181, googleapis.com 498, amazonaws.com 369), and a sector's numbers
  follow those.
- **A finding is counted when a released tool shows it on at least one description.** The tables give
  how many descriptions; one description of 498 counts the same as one of one in the sector tables.
- **The disagreements of measure 5 are not adjudicated.** The containment check of `docs/case-format.md`
  was not applied to the 31 pairs; their composition is reported instead.
- **The fix branches were measured, not reviewed.** A higher count from the #668 branch shows that it
  reports changes the release does not; the one pair read by hand is correct, the other 16 were not
  read.
- **Results describe these descriptions at the 2026-04-20 snapshot**, not the providers' current
  APIs.
