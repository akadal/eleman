# Capability index — `memory/tools/`

The single answer to "what do I have?". `AGENTS.md` points here; **tool detail is not repeated
there** (invariant #7, one home per fact). Each tool's rationale and usage live in its own
docstring — this file carries only *what it does* and its **trigger** (when to run it).

Lint checks both directions: every `.py`/`.sh` under `memory/tools/` must appear here, and every
path here must exist. A tool without a trigger dies silently — that is why this file exists.

## Memory core

- `memory/tools/session-start.sh` — pull, push what is waiting, is a consolidation due, the question of
  the day, the reply rules; says `STALE` when the copy is old. **Trigger:** the first command of a
  session, by hand or as a hook (`integrations/claude-code/README.md`).
- `memory/tools/inbox-append.py` — adds a `## HH:MM` block to today's log and opens the file with its
  header. **Trigger:** every write to the inbox; never `cat >>`.
- `memory/tools/session-capture.py` — copies finished sessions into the intake, without a model: the
  owner's messages to the inbox, the answers to quarantine. Off until `--on`. **Trigger:**
  `session-start.sh`, `sleep-run.sh`.
- `memory/tools/_machine.py`, `memory/tools/python-find.sh` — the machine's name and the write to a
  day's file; a Python that runs. **Trigger:** called by the other tools.
- `memory/tools/lint.py` — schema, link targets, alias uniqueness, character budgets; also the rule
  files themselves, orphan rules, orphan tools, project files in the archive.
  **Trigger:** before every consolidation commit; whenever a memory file is edited by hand.
- `memory/tools/sleep-audit.py` — mechanical quality audit of the consolidation diff: fabrication,
  loss, bloat, ratchet, L2 integrity, addresses and people from outside text, unquoted rule proposals,
  mechanism changes.
  **Trigger:** second gate of every run; `--last` to audit a past sleep commit.
- `memory/tools/sleep-check.sh` — exit 0 means a consolidation is due; never while a fresh lock exists.
  `--nightly` skips the once-a-day test. **Trigger:** `session-start.sh` and `sleep-run.sh`.
- `memory/tools/sleep-run.sh` — the one way a consolidation runs: pull → due? → temporary worktree →
  lock → distil → release. **Trigger:** a scheduler on **one** machine; `--force` when the owner
  asks or `sleep-check.sh` says SLEEP DUE.
- `memory/tools/sleep-sandbox.py` — called by `sleep-run.sh`: pulls the sources, runs the model in a
  key-less copy with file tools only, takes back allowed paths, runs both gates, commits. Model
  command: `memory/.sleep-command`; extra taps: `memory/.sleep-sources`. **Trigger:** never by hand.
- `memory/tools/_outside.py` — cleans text from outside and writes `memory/quarantine/`
  (`memory/rules/input-safety.md`). **Trigger:** imported by every tap.
- `memory/tools/upstream-sync.py` — looks for mechanism updates in the template and asks once in
  `questions.md`; takes nothing by itself. No-op without an `upstream` remote. **Trigger:** every
  sleep; `--show <sha>` when the owner asks what is new, `--apply <sha>` after a yes.
- `memory/tools/question-pick.py` — picks the question of the day by effective due date and says what
  a yes to it does not cover. **Trigger:** `session-start.sh`; `--asked` immediately after asking.
- `memory/tools/eval.py` — golden-set runner; logs accuracy, turns and tokens to `eval-log.csv`;
  `record` logs non-interactively. **Trigger:** after a change in schema or distillation, and when the
  newest row in `eval-log.csv` is more than 30 days old (put a monthly reminder in your calendar).
- `memory/tools/session-wrapup.py` — closes a session on purpose: the agent's own wrap-up goes to the
  inbox with a `(wrapup)` trace, then lint, commit, push. **Trigger:** the owner says the session is
  over ("wrap up", "stop"). Bind a
  slash command to it if your harness has them.
- `memory/tools/golden-set.md` — the versioned question set; an old question is never removed.
- `memory/tools/memory-recall.py` — recall without navigation: finds the 5 closest chunks with a local
  model (by words without Ollama); `--answer` has a local model answer in one shot. **Trigger:** every
  memory question in local or weak model mode (AGENTS.md §4).
- `memory/tools/delegate.py` — hands bulk, low-judgement work to an external agent CLI; the engines are
  set in `memory/delegate.ini`. Never opens the repository root, `memory/` whole, `secret/` or a
  symbolic link; exit 3 means the chain is exhausted, give the work to the backup. **Trigger:** work
  that is high in volume and low in judgement (`memory/rules/delegation.md`).

## Integrations

- `memory/tools/secret-put.py` — the owner types a key into their own terminal; it lands in
  `secret/<name>.json`. **Trigger:** every time a token or key is needed from the owner.

- `memory/tools/literature-fetch.py` — bridge to a WoS + Scopus literature search; runs a separate
  toolkit under `temp/` with the keys from `secret/literature.json` and prints the output paths.
  **Trigger:** any academic work that rests on the literature (`memory/rules/literature.md`);
  `--doctor` once per machine.

- `memory/tools/integrations/google/` — optional, read-first Google connectors (calendar, tasks,
  mail, drive). **Trigger:** only when the owner has configured credentials; see the directory's
  own README. Writing outward is never automatic.

- `memory/tools/integrations/claude-code/` — optional hooks: `session-start.sh` runs by itself, a
  made-up memory path is sent back with the right file, an abstention without a search is sent back
  once. **Trigger:** enabled once in `.claude/settings.json` (see its README).

- `memory/tools/integrations/notion/` — optional Notion notebook: `notebook.py` `write`, `append`,
  `read`, `list`; Markdown in, Markdown out, a `(notebook)` trace in the inbox. **Trigger:** the
  owner says "take a note", "write it in the notebook", "look at that note"
  (`memory/rules/notebook.md`).
