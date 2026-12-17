# Governance

oas-bench publishes scores for other people's software. These rules exist so those scores stay
trustworthy: anyone should be able to see why a tool passed or failed, reproduce it, and
challenge it.

## Roles

- **Lead maintainer**: Joseph Axisa ([@josephaxisa](https://github.com/josephaxisa)), who reviews
  and merges changes, publishes scorecards and makes the final call when contributors disagree.
- **Contributors**: anyone who opens an issue or a pull request. [CONTRIBUTING.md](CONTRIBUTING.md)
  explains how.
- **Tool maintainers**: people who maintain a tool the suite scores. They can dispute a result
  like any contributor, and their disputes are answered first.

Someone who has contributed cases or adapters over a sustained period can be invited to become a
maintainer. Once there is more than one maintainer, a change needs the approval of a maintainer
other than its author, and a disagreement the discussion on its issue does not settle is decided
by the lead maintainer.

## The specification decides

A case's expectation comes from the text of the OpenAPI Specification, never from what a tool
does, from how many tools do it, or from who proposes the case.

- A **normative** case follows from the specification text it quotes. If a reader shows that the
  text supports a different reading, the case is corrected or withdrawn.
- A **derived** case depends on a definition the specification leaves to tools, stated in the
  case. Diff cases use schema containment as their definition of a breaking change, and name the
  change in the terms of the [OpenAPI Changes Model](https://github.com/oasdiff/openapi-changes-model).
  A different definition can be proposed in an issue. Adopting one changes every case it affects
  at once, never one case to suit one tool.
- If the OpenAPI Initiative clarifies the text, for instance in a patch release, the case follows
  the clarified text and quotes the version that contains it.

## Tools

Any publicly released tool that reads OpenAPI descriptions can be scored when it can be installed
at an exact version, by a command the setup script can run.

- Every tool runs on every case of the kinds it supports. Cases are not chosen or left out for a
  particular tool.
- An adapter uses the tool as its documentation tells users to, with default options unless the
  documentation requires one for the input. The adapter records any option it passes and where
  the documentation requires it.
- A tool can be removed when it can no longer be installed or when its maintainers ask. Its
  published scorecards stay.

## Results

- **Pinned.** A scorecard names the version of every tool it ran and comes from one commit of
  the cases. `tools.json` pins the versions the published scorecard uses.
- **Never rewritten.** A dated result is never edited after it is published, and
  `results/history.jsonl` is append only. A correction, a new release or a new case shows up as a
  new dated scorecard. `results/latest.*` is the current published scorecard, and only the lead
  maintainer replaces it.
- **Reproducible.** [docs/rescoring.md](docs/rescoring.md) says how to reproduce each kind of
  result. A result that cannot be reproduced is withdrawn: it stays in place, and the documents
  that cite it say why.
- **Checked against raw output.** Before a failure is reported as a finding, it is reproduced from
  the tool's own output, not only from the judge's verdict, so a fault in an adapter is never
  reported as a fault in the tool.
- **Reported upstream.** A finding is reported to the tool's maintainers, in their issue tracker,
  with the case as a reproducer.

## Conflicts of interest

Anyone who maintains, works on or is paid in connection with a scored tool, maintainers
included, says so in any issue or pull request that affects that tool's score. The change is
judged by the same rules as any other.

## Changing these rules

Changes to this document are made by pull request, open for comment for at least seven days
before they are merged, and recorded in its history.
