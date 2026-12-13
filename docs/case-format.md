# Case format

A case is a directory `cases/<kind>/<id>/`:

```text
case.json        the rule, the specification text it follows from, and the expectation
spec/            resolve and codegen cases: openapi.yaml plus any files it references
old/, new/       diff cases: the two descriptions compared, each with an openapi.yaml
```

Ids are `res-`, `gen-` or `dif-`, three digits and a kebab-case summary, and match the directory
name. `oasbench validate` checks every case.

## `case.json`

| Key | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Same as the directory name. |
| `title` | yes | One line. |
| `rule` | yes | The rule under test, in one sentence. |
| `status` | yes | `normative` when the quoted specification text settles the expectation; `derived` when it follows from a definition the specification leaves to tools, stated in `rationale`. |
| `oas` | yes | The specification version quoted, and the version the documents declare: `3.0.4`, `3.1.1` or `3.2.0`. |
| `citations` | yes | One or more `{"section", "quote"}`. `quote` is the specification text with Markdown links reduced to their text. `oasbench check-citations` checks every quote against the published Markdown of that version. |
| `rationale` | derived cases | How the expectation follows from the definition used. |
| `expect` | yes | Depends on the kind, below. |

## Expectations

**resolve**: `{"probes": [{"at": "<JSON pointer>", "accept": [...], "reject": [...]}]}`.
The adapter returns the tool's resolved document. The judge takes the schema at `at` and validates
each instance with a reference validator for the case's OAS version, following references that
remain inside the returned document. A tool may bundle (keep internal references) or dereference;
a reference to another file left in the output fails the probe.

**codegen**: `{"probes": [{"model": "<schema name>", "accept": [...]}]}`. The adapter generates
code, loads each instance into the model generated for `components/schemas/<name>`, and reports
which loads succeeded. Only acceptance is checked: the specification does not require a generated
client to reject invalid data, but a client that cannot load valid data is broken.

**diff**: `{"breaking": true | false}`. The adapter reports whether the tool considers the change
from `old/` to `new/` breaking. The specification does not define breaking changes, so these cases
are `derived`; the definition is schema containment: a request change is breaking when the new
description rejects a request the old one accepted, and a response change is breaking when the new
description allows a response the old one did not.

A diff case may also name the change it demonstrates, in the terms of the
[OpenAPI Changes Model](https://github.com/oasdiff/openapi-changes-model):
`"changes": [{"id": "<change id>", "claim": "<location>:<action>"}]`. `claim` is the edit as the
model writes it, such as `paths.*.*.requestBody.content.*.schema.required:add`. `id` is the
model's change for that edit; leave it out when the model has none yet (OpenAPI 3.2's
`additionalOperations`, edits inside an `itemSchema`), and the case then defines the expected
behavior first.

A tool that reports the model's change ids (oasdiff does) passes only when it names every `id`
the case lists, so a correct verdict reached through a different change fails. A tool that does
not use the model's ids is scored on its verdict alone.

`oasbench check-model` checks these entries against a pinned export of the model
(`oasbench.model.COMMIT`): every id is a change in the model and makes the claim given, a breaking
case names a change of level `error` and a case that is not breaking names none, and a claim
without an id is not yet covered by a change. When a newer export covers it, the command names
the change to add.
