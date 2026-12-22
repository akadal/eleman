# Capability index — `memory/tools/`

The single answer to "what do I have?". `AGENTS.md` points here; **tool detail is not repeated
there** (invariant #7, one home per fact). Each tool's rationale and usage live in its own
docstring — this file carries only *what it does* and its **trigger** (when to run it).

Lint checks both directions: every `.py`/`.sh` under `memory/tools/` must appear here, and every
path here must exist. A tool without a trigger dies silently — that is why this file exists.

## Memory core

- `memory/tools/lint.py` — schema, link targets, alias uniqueness, character budgets; also checks
  the rule files themselves (router/rule) and catches orphan rules and orphan tools.
  **Trigger:** before every consolidation commit; whenever a memory file is edited by hand.
- `memory/tools/sleep-audit.py` — mechanical quality audit of the consolidation diff: fabrication,
  loss, bloat, ratchet, L2 integrity, addresses and people seen only in outside text, rule proposals
  without the owner's words, mechanism changes.
  **Trigger:** second gate of every run; `--last` to audit a past sleep commit.
- `memory/tools/sleep-check.sh` — sleep trigger; exit 0 means a run is due. Says "NO SLEEP" while
  a fresh lock exists. `--nightly` skips the once-a-day test. **Trigger:** at the start of every
  session; `--nightly` from `sleep-run.sh`.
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
  a yes to it does not cover;
  `--asked` bumps the counter. **Trigger:** session start; immediately after asking (`--asked`).
- `memory/tools/eval.py` — golden-set runner; logs accuracy, turns and tokens to `eval-log.csv`.
  `kayit`/`record` subcommand logs non-interactively. **Trigger:** whenever the north-star metric
  is measured — after a schema change or a change in distillation behaviour, **and whenever the
  newest row in `eval-log.csv` is more than 30 days old** (the prose trigger alone does not fire;
  put the calendar check wherever your health check lives).
- `memory/tools/session-wrapup.py` — closes a session on purpose: writes the agent's own
  wrap-up to the inbox with a `(wrapup)` trace, runs lint as the gate, commits and pushes. Runs
  no consolidation; stamps the block when other sessions were open at the same time.
  **Trigger:** the owner says the session is over ("wrap up", "that's a wrap", "stop"). Bind a
  slash command to it if your harness has them.
- `memory/tools/golden-set.md` — the versioned question set; an old question is never removed.
- `memory/tools/memory-recall.py` — recall without navigation: embeds memory with local bge-m3
  (`memory/.index/`, incremental) and prints the 5 closest chunks; `--answer` has a local model
  answer in one shot. Falls back to lexical retrieval without Ollama. **Trigger:** every memory
  question in local or weak model mode (AGENTS.md §4).

- `memory/tools/delegate.py` — hands bulk, low-judgement work to an external agent CLI. Roles
  are configuration (`chain`, `backup`; `ASSISTANT_DELEGATE_*` then `memory/delegate.ini`), so no
  vendor is hardcoded. Never opens the repository root, `memory/` whole, `secret/` or a symbolic
  link; exit 3 means the chain is exhausted, give the work to the backup. **Trigger:** work that is high in volume and low in
  judgement (AGENTS.md section 12).

## Integrations

- `memory/tools/secret-put.py` — the owner types a key into their own terminal; it lands in
  `secret/<name>.json`. **Trigger:** every time a token or key is needed from the owner.

- `memory/tools/literature-fetch.py` — bridge to a WoS + Scopus literature search: clones the
  toolkit repository under `temp/`, copies the keys from `secret/literature.json` into its
  `.env`, runs it in its own venv, prints the output paths. Not a crawler. **Trigger:** any
  academic work that rests on the literature (`memory/rules/literature.md`); `--doctor` once
  per machine.

- `memory/tools/integrations/google/` — optional, read-first Google connectors (calendar, tasks,
  mail, drive). **Trigger:** only when the owner has configured credentials; see the directory's
  own README. Writing outward is never automatic.

- `memory/tools/integrations/claude-code/` — optional hooks that enforce the read protocol: a
  made-up memory path is sent back with the right file, an abstention without a search is sent
  back once. **Trigger:** enabled once in `.claude/settings.json` (see its README).

- `memory/tools/integrations/notion/` — optional Notion notebook: `notebook.py` `write`, `append`,
  `read`, `list`; Markdown in, Markdown out, a `(notebook)` trace in the inbox. **Trigger:** the
  owner says "take a note", "write it in the notebook", "look at that note"
  (`memory/rules/notebook.md`).
