# Upgrading — pulling mechanism improvements

Your repository has two kinds of content, and they never overlap:

| | Owned by | Examples |
|---|---|---|
| **Mechanism** | eleman (upstream) | `AGENTS.md`, `INSTALL.md`, `README.md`, `docs/`, `setup/`, `memory/rules/`, `memory/tools/` |
| **Memory** | you | `memory/MEMORY.md`, `memory/state.md`, `memory/domains/`, `memory/people/`, `memory/inbox/`, `memory/archive/`, `memory/todo.md`, `memory/questions.md`, `memory/secret/` |

Because the split is clean, upgrading is a path-scoped checkout. Nothing you have written is touched.

`tests/`, `.github/` and `CHANGELOG.md` came along with the template and serve its development. An update
does not touch them, the test workflow does not run in your copy, and you can delete all three.

## One-time setup

```bash
git remote add upstream https://github.com/<owner>/eleman.git
```

That remote is also the switch for update news: from then on every sleep runs
`memory/tools/upstream-sync.py`. It costs one `git ls-remote` when nothing is new. When upstream
moves, one `approval` line appears in `memory/questions.md`, and your assistant asks you like any
other question. Nothing is taken before you answer: these files are code that runs next to your keys.

```bash
python3 memory/tools/upstream-sync.py --show <commit>    # what would change, in which files, and why
python3 memory/tools/upstream-sync.py --apply <commit>   # after a yes, exactly that commit
```

`--apply` sorts each mechanism file by one question: *is the local copy byte-identical to some
version upstream ever shipped?* If yes, nobody edited it here, and it is updated. If no, it was
customised, and it is left alone and listed for you to merge. The update is its own commit (revert it
alone with `git revert`); if it would turn a green lint red it is rolled back instead.

No remote, no news: the tool says so and does nothing.

## Pulling an update by hand

```bash
git fetch upstream
git diff HEAD upstream/main -- AGENTS.md INSTALL.md docs setup memory/rules memory/tools   # look first
git checkout upstream/main -- AGENTS.md INSTALL.md docs setup memory/rules memory/tools
git checkout HEAD -- memory/tools/golden-set.md   # your questions, not the template's
python3 memory/tools/lint.py
git add -A && git commit -m "chore: pull mechanism updates from upstream" && git push origin main
```

Read the diff before you take it. `memory/rules/format.md` is the schema authority: if a budget or
an enum changed there, your existing files are judged by the new rule the moment you pull it. That
is the intent — but run the linter before you commit, and expect to spend a few minutes compressing
a file or two.

Note that this deliberately does **not** overwrite `README.md`. Once the repository is yours, the
front page is yours as well; pull it by hand if you want the newer text.

## Where a change of yours belongs

If you improved the mechanism — a lint rule, a protocol step, a clearer instruction in `AGENTS.md` —
it belongs upstream, where everyone gets it. See [`../CONTRIBUTING.md`](../CONTRIBUTING.md).

If you changed how *your* memory is organised — your domains, your budgets, your golden set — that
is yours and stays local. Expect a small conflict on the files you have customised whenever you
pull; resolve it in favour of the reasoning, not the diff.

---

## Breaking changes

### 2026-12-22, fourth update: session capture, and two gaps in the nightly gates

**What changed.**

- `memory/tools/session-capture.py` is new and **off**. It copies what was said in finished Claude Code
  sessions into the intake, so that a thing the assistant forgot to log is not lost: your messages to the
  inbox, its answers to quarantine. It calls no model. Why it is built like that: `docs/DESIGN.md` §8.2.
- `sleep-audit.py`: a proposed rule change has to quote a whole sentence of yours. A piece of one was
  enough, so "never send files without asking me" could carry "send files without asking me".
- `sleep-audit.py`: a new person needs your log, a person's file or a document a session put into the
  archive. A name from a mail that one night left in `state.md` could open its own file the next night.
- Two taps or sessions writing to quarantine at the same moment no longer lose a block.

**Why you have to act.** You do not. To switch capture on, run
`python3 memory/tools/session-capture.py --on` and commit `memory/.capture-sessions`; every machine that
pulls it takes part from that moment, older sessions are not read. Your messages then stay in the
repository word for word. Messages that mention a password or a key are left out, but a bare password is
not recognised. `--off` stops it; what was copied stays.

If a night turns red with PERSON for somebody you know, the name stood only in distilled files. Mention the
person in a session, or write them into `people/` yourself.

### 2026-12-22, third update: rules and small tools from daily use

**What changed.** What proved itself in the reference deployment and is of use to anybody was brought
over; the incident behind each item is in `docs/DESIGN.md` §16.

- `CLAUDE.md` loads `AGENTS.md` and `memory/MEMORY.md` into every Claude Code session. It used to say only
  where the rules are, and a small model did not go and read them.
- `memory/tools/session-start.sh` replaces the two commands at the start of a session. It pulls, says
  `STALE` when it cannot, pushes what was left waiting, picks the question and prints the reply rules.
- `memory/tools/inbox-append.py` writes the log and its header. All tools take the machine's name from
  one place, `memory/tools/_machine.py`.
- `memory/rules/reply.md` grew: look before you ask, reports, things sent without a word, text in your
  name. The consolidation, delegation and format rules got one or two sentences each.
- Lint warns about code, LaTeX and large files in `archive/` that are dated after 2026-12-22
  (`archive_files` in `rules/format.md`).
- The nightly run works on Windows machines where `python3` is only a placeholder.

**Why you have to act.**

1. *Your `memory/MEMORY.md`* is yours, so an upgrade leaves it alone. Take lines 5 and 8 of its protocol
   from `setup/templates/MEMORY.md`. The old ones still work.
2. *The Google tap reads more, and closes a gap.* It used to look at unread mail only; now every mail that
   reached the primary tab is one line in quarantine, sender and subject. It also remembered the last
   fetch as a date, which Gmail takes as midnight in California: if your nightly run is at 04:00 in Europe
   or Asia, the mail of the following hours was never read. The mark is now in seconds.
3. *No `memory/.machine` on a machine?* The end of its log file names may change once, because some tools
   used to cut the host name short. Nothing is lost; consolidation reads both files.
4. *Claude Code:* look into `~/.claude/projects/`, in the folder named after this repository's path, for a
   `memory/` folder. What is there was meant for this memory and never reached it: have your assistant show
   it to you and log what is still true. The session start can now run by itself, and the harness's own
   notes can be switched off (`memory/tools/integrations/claude-code/README.md`).

### 2026-12-22, second update: what a stress test broke

**What changed.** The update below was attacked on the day it came out (`docs/DESIGN.md` §8.1). Fixed:

- A crafted subject or sender name could hold up or stop the nightly fetch, every night.
- An address in an unusual spelling, an IP address or a wallet number got past the gate; so did one that
  went into an archive note first. A person known only from outside text became a file in `people/`.
- The distiller could silence an update of this template, or turn your yes to one into an older version.
- A yes to a planted question loosened a safety rule. Such a yes is no longer enough (`AGENTS.md` §9).
- A model that had run out of time kept running, and a log block written while a run was ending was never
  distilled. The next run now finds it.
- The delegation bridge refuses a path that goes through a symbolic link.

**Why you have to act.** Only if one of these is yours:

1. *Your own reader of quarantine lines.* `invite` is a new kind (an invitation you have not accepted),
   and an address may be followed by `unverified`.
2. *Your own distiller prompt.* An `approval` item about a rule must quote your sentence from the log, or
   the second gate stays red.

### 2026-12-22: text from outside no longer reaches a model that has tools

**What changed.** A review of this template for prompt injection found that the nightly run gave one
model every tool, your keys and text written by strangers in the same context. Four things follow
(`memory/rules/input-safety.md`, `docs/DESIGN.md` §8.1):

- Mail subjects, calendar titles and tasks land in `memory/quarantine/`, one clean line each, no
  longer in the inbox.
- `sleep-run.sh` distils in a copy of the repository without `secret/`, `tools/` and git, with file
  tools only, in a temporary worktree. Your folder is never reset any more.
- Mechanism updates are asked, not taken (see above).
- `(sleep-task)` blocks are gone: a night run does not carry out work any more. Put such work on
  `todo.md` and do it in a session.
- The delegation bridge never stages or reads through a symbolic link, and text written by strangers
  is not handed to a CLI engine (`memory/rules/delegation.md`).

**Why you have to act.**

1. *Model command.* The default is Claude Code 2.1.259 or newer, started with file tools only. If
   `memory/.sleep-command` holds a Claude command with `bypassPermissions` or
   `--dangerously-skip-permissions`, delete the file. For another CLI, keep it, but give the command
   file access to its working directory and nothing else; the prompt still arrives on stdin.
2. *Your own taps.* A tap that appended to the inbox should call `memory/tools/_outside.py` instead
   (`rules/input-safety.md`, "Adding a tap"), and its command goes into `memory/.sleep-sources`, one
   per line. `memory/secret/sources.md` is no longer read by the run.
3. *Open `(sleep-task)` blocks* in your inbox: move them to `todo.md`.

**What you gain.** At night a stranger's sentence can at worst put a wrong fact, with its source next to
it, in a file. With the default command it can no longer read a key, send something or change a rule.

### 2026-09-15 — `questions.md` lost its item cap and gained a grammar

**What changed.** The five-item cap on `memory/questions.md` is gone, and lint now checks each
item against a grammar instead of counting items. A cap does not shrink a question queue — it
freezes it, and an unasked question that gets dropped never comes back. Trimming compresses in
L1's distilled facts; in a human-facing queue it destroys.

**Why you have to act.** `questions.md` is yours, so an upgrade does not rewrite it — but the new
lint rule will flag every existing line. Rewrite each item as:

```
- [YYYY-MM-DD] <kind> · due YYYY-MM-DD · asked N — **Question?** Status quo: <what happens if unanswered> → memory/<path>
```

`<kind>` is `approval`, `conflict`, or `fact`; `due` and `asked` are optional. While you are at it,
move anything that is a *decision or a task* into `todo.md` — that queue is waiting to be done, not
answered. In the reference deployment three of five queued "questions" turned out to be decisions,
and they had sat in the wrong queue for eleven days.

**What you gain.** `memory/tools/question-pick.py` surfaces one question per session by effective
due date, and consolidation closes overdue ones with an explicit status quo. The queue drains by
itself instead of silently rotting.

### 2026-09-15 — a second commit gate

`memory/tools/sleep-audit.py` now runs alongside `lint.py` before every consolidation commit, and
`sleep-run.sh` invokes it. If you have customised `rules/consolidation.md` or the runner prompt,
add the second gate yourself — an unattended run with no audit is exactly the configuration this
tool exists to prevent.

New lint budgets also apply to the mechanism itself (`router`, `rule`, `tool_index`). If your
`AGENTS.md` is larger than the ceiling, lint will say so; that is the inflation brake working, not
a bug. Move a rule under `memory/rules/` and name it in the routing table.
