#!/bin/sh
# sleep-run.sh — consolidation runner: nightly, opportunistic and by hand (AGENTS.md §6).
#
# WHY: the opportunistic trigger ties consolidation to opening a session. Skip a few days and the
# inbox piles up; open two machines on the same day and both start consolidating the same inbox —
# the same logs get distilled twice and the archive moves collide. A scheduler pins the trigger to
# a fixed hour, and a lock pins it to one machine at a time.
#
# This script does NO distilling and calls no model: it syncs, asks whether a run is due, takes the
# lock and hands over to sleep-sandbox.py. The rules live in rules/consolidation.md and
# rules/input-safety.md.
#
# SEPARATE TREE: the lock, the commits and any roll-back happen in a temporary git worktree. If the
# run fails, that tree is deleted. `reset --hard` never runs in the owner's folder, so work left
# half-finished in an open session survives the night.
#
# Lock: the repo is multi-machine and git is the only shared channel. `memory/.sleep-lock` is
# committed and pushed when a run starts and deleted when it ends; a lock older than 2 hours is
# treated as a crashed run and taken over. Only the run that took a lock releases it, and a run whose
# lock was taken over publishes nothing.
#
# Schedule it on ONE machine only — the one that is usually powered on. Every other machine keeps
# the opportunistic trigger. Duplicating the schedule turns the collision into a nightly event.
#   cron:      0 4 * * *  sh /path/to/repo/memory/tools/sleep-run.sh
#   launchd:   a StartCalendarInterval job running the same line
#   Windows:   Task Scheduler, daily 04:00, action `sh.exe "C:/path/to/sleep-run.sh"`
#
# The standalone CLI needs its own login. A desktop app's credentials are not inherited by a
# scheduled process — log the CLI in once, or the nightly run fails on authentication.
#
# Usage: sh memory/tools/sleep-run.sh [--dry-run] [--force]
#   --force: do not ask whether a run is due (by hand, or the opportunistic trigger)
# Exit:  0 = ran / not due · 1 = another machine is consolidating · 2 = error, the logs are still there

ROOT=$(cd "$(dirname "$0")/../.." && pwd) || exit 2
cd "$ROOT" || exit 2

LOCK="memory/.sleep-lock"
STATE="$ROOT/memory/tools/.state"
LOG="$STATE/sleep-run.log"
STALE=7200                       # 2h: a lock older than this belongs to a crashed run
DRY=""; FORCE=""

for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --force)   FORCE=1 ;;
    *) echo "unknown argument: $a" >&2; exit 2 ;;
  esac
done

mkdir -p "$STATE"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; echo "$*"; return 0; }

. memory/tools/python-find.sh
PY=$(find_python) || { log "ERROR no Python 3 that runs on this machine — run aborted"; exit 2; }
MACHINE=$("$PY" memory/tools/_machine.py)

# --- 1. be current --------------------------------------------------------
# --ff-only alone is not enough. Across several machines a failed push leaves an
# orphan commit behind and the branch diverges; --ff-only then says "Not possible to
# fast-forward" and gives up, so sleep would never run again on that machine. Our
# commits are append-only markdown on a single branch, so rebasing is safe.
sync_repo() {
  git pull -q --ff-only origin main >/dev/null 2>&1 && return 0
  # A rebase that is already under way is the owner's; the --abort below would throw it away.
  for p in rebase-merge rebase-apply; do [ -e "$(git rev-parse --git-path $p)" ] && return 1; done
  git pull -q --rebase --autostash origin main >/dev/null 2>&1 && return 0
  git rebase --abort >/dev/null 2>&1
  return 1
}
sync_repo || { log "ERROR pull failed (real conflict or no network) — run aborted"; exit 2; }

# What was said in earlier sessions on this machine, before the inbox is counted (off until the owner
# says yes). It commits what it writes; the push below takes it along.
if [ -z "$DRY" ] && [ "$(git symbolic-ref --short -q HEAD)" = main ]; then
  "$PY" memory/tools/session-capture.py >> "$LOG" 2>&1 || log "WARN session-capture failed — consolidation goes on"
fi

# --- 2. is it due ---------------------------------------------------------
if [ -z "$FORCE" ]; then
  REASON=$(sh memory/tools/sleep-check.sh --nightly)
  if [ $? -ne 0 ]; then log "skipped: ${REASON:-not due}"; exit 0; fi
  log "trigger: $REASON"
else
  log "trigger: --force"
fi
if [ -n "$DRY" ]; then
  log "dry run: no lock taken, no model called"
  exit 0
fi
if [ -n "$(git log --oneline origin/main..HEAD 2>/dev/null)" ]; then
  git push -q origin main >/dev/null 2>&1 || { log "ERROR a waiting commit could not be pushed — run aborted"; exit 2; }
fi

# --- 3. temporary tree and lock -------------------------------------------
TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/sleep-tree.XXXXXX") || exit 2
TREE="$TMP_ROOT/repo"
if ! git worktree add -q --detach "$TREE" origin/main >> "$LOG" 2>&1; then
  log "ERROR could not open a temporary worktree"
  rm -rf "$TMP_ROOT"
  exit 2
fi
[ -f memory/.machine ] && cp memory/.machine "$TREE/memory/.machine"
LOCKED=""
EPOCH=$(date +%s)
export ASSISTANT_SLEEP_LOCK="$EPOCH"    # sleep-sandbox.py checks before publishing that the lock is still ours

release() {
  for _ in 1 2 3; do
    git fetch -q origin main && git reset -q --hard origin/main
    grep -qx "epoch=$EPOCH" "$LOCK" 2>/dev/null || return 0
    git rm -q -f "$LOCK" && git commit -q -m "sleep lock released: $MACHINE" \
      && git push -q origin HEAD:main && return 0
    sleep 3
  done
  return 1
}
finish() {
  if [ -n "$LOCKED" ]; then
    cd "$TREE" && release >/dev/null 2>&1 || log "WARN could not push the lock release"
  fi
  cd "$ROOT" || exit 2
  git worktree remove --force "$TREE" >/dev/null 2>&1
  rm -rf "$TMP_ROOT"
  git worktree prune >/dev/null 2>&1
  sync_repo || log "WARN pull after the run did not work"
}
trap finish EXIT
trap 'exit 2' INT TERM

cd "$TREE" || exit 2
for _ in 1 2 3; do
  git fetch -q origin main && git reset -q --hard origin/main || break
  if [ -f "$LOCK" ]; then
    L_MACHINE=$(sed -n 's/^machine=//p' "$LOCK")
    L_EPOCH=$(sed -n 's/^epoch=\([0-9]\{1,12\}\)$/\1/p' "$LOCK")   # digits only: the shell evaluates this
    AGE=$(( $(date +%s) - ${L_EPOCH:-0} ))
    if [ "$AGE" -lt "$STALE" ]; then
      log "STOP: $L_MACHINE is consolidating (started ${AGE}s ago) — run skipped"
      exit 1
    fi
    log "WARN $L_MACHINE lock is stale (${AGE}s) — taking over"
  fi
  printf 'machine=%s\nstarted=%s\nepoch=%s\n' "$MACHINE" "$(date '+%F %T %z')" "$EPOCH" > "$LOCK"
  git add -f "$LOCK" >/dev/null 2>&1
  git commit -q -m "sleep lock: $MACHINE" >/dev/null 2>&1
  # A failed push means someone pushed in between: look again, and stop if the lock is theirs.
  git push -q origin HEAD:main >/dev/null 2>&1 && { LOCKED=1; break; }
done
[ -n "$LOCKED" ] || { log "ERROR could not push the lock — run aborted"; exit 2; }

# --- 4. a newer template? -------------------------------------------------
# It only asks the owner in questions.md; code from upstream never runs unattended.
"$PY" memory/tools/upstream-sync.py >> "$LOG" 2>&1 || log "WARN upstream-sync failed — consolidation goes on"

# --- 5. distil ------------------------------------------------------------
log "consolidation starting ($MACHINE)"
"$PY" memory/tools/sleep-sandbox.py --home "$ROOT" >> "$LOG" 2>&1
CODE=$?
if [ "$CODE" -eq 0 ]; then
  log "consolidation finished"
  exit 0
fi
log "ERROR consolidation exit $CODE; the logs are still in place. Details: $LOG"
exit 2
