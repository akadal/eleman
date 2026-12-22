#!/bin/sh
# session-start.sh: the first command of a session (AGENTS.md §0.3). Its output is where the session starts.
#
# Why a script: pull, notice a stale copy, push what is waiting, ask whether a consolidation is due, pick
# one question, read the reply rules. As prose that was six steps, and steps get skipped. In the reference
# deployment one failed push left a machine 13 commits behind. Its pull gave up with a message nobody
# read, the session went on with old files, and the owner was asked a question they had answered that day.
#
# By hand, or bound to a hook that puts the output into the context (Claude Code:
# memory/tools/integrations/claude-code/README.md). It prints and never fails: a session opens anyway.

cd "$(dirname "$0")/../.." || exit 0
echo "[session start] This is the output of memory/tools/session-start.sh; it does not have to run again now."
if [ ! -f memory/MEMORY.md ]; then
  echo "This repository is not set up yet: read INSTALL.md and run the interview it describes."
  exit 0
fi

# A network that hangs, or a key that asks for its password, must not hold the session up.
if [ -z "$GIT_SSH" ]; then
  GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-$(git config core.sshCommand || echo ssh)} -o BatchMode=yes -o ConnectTimeout=10"
  export GIT_SSH_COMMAND
fi
net() { GIT_TERMINAL_PROMPT=0 GIT_HTTP_LOW_SPEED_LIMIT=1000 GIT_HTTP_LOW_SPEED_TIME=10 git "$@" 2>&1; }
reason() { { printf '%s\n' "$1" | grep -im1 'conflict\|error\|fatal\|could not' || printf '%s\n' "$1" | head -1; } | cut -c1-200; }
under_way() {
  for _p in rebase-merge rebase-apply MERGE_HEAD; do [ -e "$(git rev-parse --git-path $_p)" ] && return 0; done
  return 1
}

# --- 1. be current --------------------------------------------------------
# Fast-forward first. It gives up on a branch that has diverged, which is what a failed push leaves
# behind, so a rebase follows: our commits are append-only markdown on a single branch.
STALE=""
BRANCH=$(git symbolic-ref --short -q HEAD)
ORIGIN=$(git remote get-url origin 2>/dev/null)
if [ -z "$ORIGIN" ]; then
  echo "git: there is no origin remote, so there is nothing to pull and no copy anywhere else"
elif under_way; then
  STALE="a merge or rebase is still under way in this folder"
elif ! OUT=$(net fetch -q origin main); then
  STALE=$OUT
elif git merge -q --ff-only FETCH_HEAD >/dev/null 2>&1; then
  echo "git pull: up to date"
elif OUT=$(git rebase -q --autostash FETCH_HEAD 2>&1); then
  echo "git pull: up to date, by rebasing what was only on this machine"
else
  git rebase --abort >/dev/null 2>&1
  STALE=$OUT
fi
if [ -n "$STALE" ]; then
  echo "STALE: this copy could not be brought up to date ($(reason "$STALE"))."
  echo "  Another machine may have written since. Treat every memory file you read as suspect, solve this before"
  echo "  you write anything, and tell the owner in one sentence. The question of the day is left out: it may"
  echo "  have been answered elsewhere."
elif [ -n "$(git ls-files --unmerged)" ]; then
  echo "CONFLICT: uncommitted changes in this folder clash with what came in. They are safe in 'git stash list'."
  echo "  Put them back together before you write anything."
fi
[ "$BRANCH" = main ] || echo "branch: ${BRANCH:-none}; the work still lands on main (AGENTS.md §0.1)"

# --- 2. what was said in earlier sessions ----------------------------------
# Before the push, so it goes out with it; before the sleep check, so the check counts it. Off until the
# owner says yes (session-capture.py). A stale copy is not written to.
. memory/tools/python-find.sh
PY=$(find_python) || PY=""
if [ -n "$PY" ] && [ -z "$STALE" ] && [ "$BRANCH" = main ] && [ -z "$(git ls-files --unmerged)" ]; then
  "$PY" memory/tools/session-capture.py
fi

# --- 3. nothing stays behind on this machine ------------------------------
if [ -n "$ORIGIN" ] && [ -z "$STALE" ] && [ "$BRANCH" = main ] && [ -n "$(git log --oneline FETCH_HEAD..HEAD)" ]; then
  if [ "$ORIGIN" = "$(git remote get-url upstream 2>/dev/null)" ]; then
    echo "STOP: origin is the public template. Nothing personal is pushed there (AGENTS.md §9); ask the owner."
  elif OUT=$(net push -q origin main); then
    echo "git push: a commit that was waiting on this machine is pushed"
  else
    echo "git push FAILED, a commit exists on this machine only; tell the owner ($(reason "$OUT"))"
  fi
fi

# --- 4. is a consolidation due --------------------------------------------
DUE=$(sh memory/tools/sleep-check.sh)
echo "consolidation: ${DUE:-not due}"
case "$DUE" in "SLEEP DUE"*) echo "  Run 'sh memory/tools/sleep-run.sh --force' before the actual work (AGENTS.md §6)." ;; esac

# --- 5. one question ------------------------------------------------------
[ -z "$STALE" ] && [ -n "$PY" ] && "$PY" memory/tools/question-pick.py

# --- 6. the rules for every reply -----------------------------------------
echo
cat memory/rules/reply.md
exit 0
