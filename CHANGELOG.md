# Changelog

What somebody using eleman notices, newest first. What you have to do after an update is in
[`docs/UPGRADING.md`](docs/UPGRADING.md); the reasons behind a design are in
[`docs/DESIGN.md`](docs/DESIGN.md).

## Unreleased

### Added

- A test suite (`tests/`) that runs on Linux, macOS and Windows. It sets up a memory core and runs the real
  tools on it, a whole consolidation included.
- Input safety: text from outside waits in `memory/quarantine/`, and the nightly model works in a copy of the
  repository without keys, tools or git (`memory/rules/input-safety.md`).
- `session-capture.py`, off by default: copies the owner's own messages from finished Claude Code sessions
  into the inbox.
- `session-start.sh`, `inbox-append.py`, and `CLAUDE.md` that loads the rules under Claude Code.
- `memory/rules/reply.md`: short replies in plain language.
- `memory/rules/collaborator-input.md`: how to weigh a pull request, an issue or a list of corrections from
  somebody you work with, more and more often written by their AI assistant.

### Changed

- `upstream-sync.py` asks before it takes an update. Until 22 December 2026 it took one by itself.
- `memory-recall.py` without a local model searches with SQLite FTS5 and finds more.
- `sleep-audit.py` also checks addresses, people, quotes behind a proposed rule, and mechanism changes.

### Fixed

- With Python 3.9, the `python3` that comes with the macOS developer tools, `question-pick.py --asked` failed,
  and since 22 December 2026 no consolidation ran.
- On Windows two sessions that wrote to the same log at the same moment could lose a block.
- `lint.py` accepted a required field with nothing after it (`summary:`).
- `sleep-audit.py`, run by hand before a commit, did not look into a folder that was new.
- `sleep-audit.py` did not recognise the first sentence of an inbox block as a whole sentence, so a rule
  proposal that quoted it was refused.

## 1.0.0 (5 November 2026)

First numbered version: the two-layer memory, the write gate, the schema with its linter, consolidation with
its audit, the setup interview and the optional integrations. DOI for all versions:
[10.5281/zenodo.23975338](https://doi.org/10.5281/zenodo.23975338).
