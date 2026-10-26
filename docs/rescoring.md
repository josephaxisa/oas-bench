# Rescoring

Two scripts keep the scorecard and the provider study current without touching what has been
published. Tool releases and corpus snapshots are handled separately, so a change in a result can
always be traced to one of the two.

| | `scripts/rescore.sh` | `scripts/refresh-corpus.sh` |
| --- | --- | --- |
| Changes | the tool version | the APIs.guru snapshot |
| Keeps fixed | the cases, the corpus (`f04b8d0`), the other tools | the tools pinned in `tools.json` |
| Runs | weekly (LaunchAgent), or by hand | by hand, about quarterly |
| Network | npm, PyPI and GitHub releases: version lookups and the new release | a clone of APIs.guru |

Neither script changes `tools.json`, `results/latest.*` or any dated result. Both refuse to write a
file that already exists.

## Setup

The pinned tools are installed by `scripts/setup-tools.sh`. On a Mac without Node, Java or Go on the
`PATH`, they live under `.tools/runtime` and `.tools/go`, and `.tools/env.sh` puts them on the
`PATH`; both scripts source it. They use `.venv/bin/python` unless `PYTHON` is set.

## rescore.sh

```bash
scripts/rescore.sh                    # check every tool; score the new releases
scripts/rescore.sh --check-only       # only report which tools have a newer release
scripts/rescore.sh --tool oasdiff     # one tool
scripts/rescore.sh --skip-study       # cases only, not the provider study
```

For each tool in `tools.json`:

1. **Look up the latest release.** npm (`registry.npmjs.org/<package>/latest`) for the three
   JavaScript resolvers, PyPI (`pypi.org/pypi/<package>/json`) for prance and
   openapi-generator-cli, GitHub releases (`api.github.com/repos/<repo>/releases/latest`) for
   oasdiff and openapi-changes.
2. **Compare it with the last version scored**: the tool's last line in `results/history.jsonl`, or
   its `tools.json` version when it has none. Nothing more happens unless the release is newer.
3. **Install it next to the pinned version** in `.tools/track/<tool>-<version>/`: an npm prefix, a
   Python virtual environment with this package installed in editable mode, or the release
   binary. The pinned install in `.tools/` is not touched.
4. **Run every case** with that version, through a temporary copy of `tools.json` in which only that
   tool is replaced (`oasbench run --tool <tool> --tools-file …`). It writes
   `results/<date>-<tool>-<version>.json` and `.md`.
5. **Run the provider study** (`study/providers.py`, measures for that tool only, released tools
   only) on the pinned snapshot `.tools/apis-guru` at `f04b8d0`. It writes
   `study/data/providers-<date>-<tool>-<version>.jsonl`. If the snapshot is not at that commit, the
   study is skipped and the log says so.
6. **Append one line to `results/history.jsonl`**:

   ```json
   {"date": "2026-11-02", "tool": "openapi-changes", "version": "0.2.13", "pinned": false,
    "previous_version": "0.2.12", "dependencies": {"github.com/pb33f/libopenapi": "v0.41.6"},
    "scores": {"diff": [6, 13]}, "changed_cases": [{"case": "dif-003-…", "from": "fail", "to": "pass"}],
    "result": "results/2026-11-02-openapi-changes-0.2.13.json",
    "study": "study/data/providers-2026-11-02-openapi-changes-0.2.13.jsonl"}
   ```

   `scores` are `[passed, applicable]` per kind. `changed_cases` compares each case's outcome with
   the previous version's scorecard; a case added since then counts as changed from `absent`.
   `dependencies` records what can change a result without the tool's own version changing:
   - the Go modules built into a binary (libopenapi for openapi-changes; yaml3 and kin-openapi for
     oasdiff), read with `go version -m`;
   - the npm dependencies of a JavaScript resolver;
   - the requirements of a Python tool, plus openapi-spec-validator for prance;
   - pydantic and the Java version for openapi-generator.

The first seven lines of `history.jsonl` are the pinned versions, from the 2026-10-25 scorecard
(`python scripts/rescore.py --seed results/2026-10-25.json`).

A failure for one tool (a registry that does not answer, an install that fails) is logged and the
other tools still run; the next run tries that tool again, because nothing was recorded for it.
A lock in `.tools/track/.lock` stops two runs from overlapping.

### Weekly schedule (macOS)

`scripts/launchd/local.oasbench.rescore.plist` runs `rescore.sh` on Mondays at 03:00, or at the next
wake if the Mac was asleep, with output in `results/rescore.log` (not committed). It is not
installed by anything in this repository. The file says `__REPO__` where the repository's path
goes; install it from the repository root, which fills that in, and load it:

```bash
sed "s#__REPO__#$PWD#g" scripts/launchd/local.oasbench.rescore.plist \
  > ~/Library/LaunchAgents/local.oasbench.rescore.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.oasbench.rescore.plist
launchctl kickstart gui/$(id -u)/local.oasbench.rescore      # optional: run once now
launchctl print gui/$(id -u)/local.oasbench.rescore | head   # check it is loaded
```

To unload and remove it:

```bash
launchctl bootout gui/$(id -u)/local.oasbench.rescore
rm ~/Library/LaunchAgents/local.oasbench.rescore.plist
```

The repository lives under `~/Documents`, which macOS protects: a job started by launchd may get
"Operation not permitted" until `/bin/bash` is allowed under System Settings → Privacy & Security →
Files and Folders (or Full Disk Access). The first line of `results/rescore.log` shows whether it
ran.

## refresh-corpus.sh

```bash
scripts/refresh-corpus.sh                       # clone APIs.guru now, run the provider study
scripts/refresh-corpus.sh --released-only       # without the fix-branch builds
scripts/refresh-corpus.sh --source <path-or-url> # another clone source
```

It clones the directory (`--filter=blob:none`) into `.tools/apis-guru-<date>-<commit>/` and
appends the snapshot (date, full commit, commit time, directory, source) to
`study/data/corpus-snapshots.jsonl`. It then runs the provider study with the tools in `tools.json`,
and writes `study/data/providers-<date>-<commit>.jsonl`. By default it also runs the fix-branch
builds the 2026-10-25 study used (see below), so the two can be compared row by row; they must exist
in `.tools/study-builds/bin`. Providers missing from the new snapshot are recorded, not fatal.

## Where results go

| Path | What | Written by |
| --- | --- | --- |
| `results/latest.json`, `.md` | The published scorecard | by hand, never by these scripts |
| `results/<date>.json`, `.md` | A full scorecard with the pinned tools | `oasbench run` |
| `results/<date>-<tool>-<version>.json`, `.md` | One tool's new release on every case | `rescore.sh` |
| `results/history.jsonl` | One line per tool version scored | `rescore.sh` (append only) |
| `results/rescore.log` | Output of scheduled runs | launchd |
| `study/data/providers-<date>.jsonl` | Provider study, pinned tools, snapshot `f04b8d0` | `study.providers` |
| `study/data/providers-<date>-<tool>-<version>.jsonl` | Provider study with one tool's new release | `rescore.sh` |
| `study/data/providers-<date>-<commit>.jsonl` | Provider study on a new snapshot | `refresh-corpus.sh` |
| `.tools/track/<tool>-<version>/` | Installs of new releases | `rescore.sh` |
| `.tools/study-runs/…/` | Raw tool outputs behind each provider study | `study.providers` |

## Reproducing a dated result

Every dated result names what produced it:

- **A pinned scorecard** (`results/<date>.json`): install the versions in its `tools` list
  (`scripts/setup-tools.sh` at the commit that wrote it), check out that commit, and run
  `oasbench run --json … --markdown …`. The cases are the ones in `cases/` at that commit.
- **A tracked release** (`results/<date>-<tool>-<version>.json`): its line in `history.jsonl` gives
  the version and dependencies. Install that version into `.tools/track/<tool>-<version>` (the
  `install` step of `scripts/rescore.py` does this), then run
  `oasbench run --tool <tool> --tools-file <tools.json with that tool replaced>`.
  npm and PyPI resolve a package's own dependencies at install time, so the recorded dependency
  versions are the ones to pin if they have moved since.
- **A provider study** (`study/data/providers-*.jsonl`): check out the snapshot commit
  (`f04b8d0` for the dated studies; `corpus-snapshots.jsonl` for refreshed ones), then
  `python -m study.providers run|pairs|export` with the same tools. For the 2026-10-25 study, the
  fix-branch builds are listed in `study/RESULTS-providers.md`, each a Go build of a released tool
  with one dependency replaced by a local checkout (`go mod edit -replace`).
