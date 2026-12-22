#!/usr/bin/env python3
"""session-capture.py: copies what was said in finished sessions into memory's intake. It calls no model.

Why it exists: capture depends on the agent remembering to log. What it forgets is gone with the session.
The obvious net is a model that summarises each session, but a session may have read a web page or a mail,
and the summary would carry a stranger's sentence into the inbox, which the gates treat as the owner's
word (memory/rules/input-safety.md). So nothing is summarised here. A script splits the record by who
wrote it, and the nightly distiller, which has no authority, decides what lasts:

  the owner's messages      -> memory/inbox/        "(from the session ...)", one line each
  the assistant's answers   -> memory/quarantine/   kind `answer`: the model may have read outside text
  messages that cannot      -> memory/quarantine/   kind `said`: under three words ("yes"), over 1,000
  stand as the owner's word                         characters or five line breaks (probably pasted), or
                                                    with a tag this script does not know

Who wrote a message is the harness's own mark (`origin.kind` = `human`), never something found in a text.
Output of a `!` command and pasted text sit inside the owner's record; both are left out. A message that
speaks of a password or holds something like a key is not written at all, nor are the answers around it.

It reads Claude Code's records of sessions opened in this repository's folder, once they have been quiet
for 30 minutes. Off until the owner says yes; `memory/.capture-sessions` is the switch and travels with
the repository. A machine starts at the moment it first sees the switch: older sessions are not read.

Usage:
  python3 memory/tools/session-capture.py          # session-start.sh and sleep-run.sh call it
  python3 memory/tools/session-capture.py --on     # after the owner's yes;  --off to stop
  python3 memory/tools/session-capture.py --dry-run
It commits the files it wrote, and only those; the push is the caller's. It never fails a session.
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _outside as outside  # noqa: E402
from _machine import ROOT, add_block, log_header, machine  # noqa: E402

SWITCH = ROOT / "memory" / ".capture-sessions"
SLEEP_LOCK = ROOT / "memory" / ".sleep-lock"
STATE = ROOT / "memory" / "tools" / ".state" / "session-capture.json"
QUIET, LIMIT, BREAKS, WORDS = 30 * 60, 1000, 5, 3

_HARNESS = re.compile(r"<(system-reminder|task-notification|command-name|command-message|command-args|"
                      r"local-command-stdout|local-command-stderr|local-command-caveat)\b[^>]*>.*?</\1>", re.S)
_SHELL = re.compile(r"<bash-(?:input|stdout|stderr)\b")                 # a `!` command and what it printed
_PASTED = re.compile(r"<pasted_content\b[^>]*>.*?(?:</pasted_content>|\Z)", re.S)
_TAG = re.compile(r"</?[a-zA-Z][\w-]*(?:\s[^<>]*)?/?>")
_SECRET = re.compile(r"\b(?:pass(?:word|wort|wd|phrase|code)s?|parola\w*|sifre\w*|contrasena|senha|mot de passe|"
                     r"(?:api|access|private|secret|recovery)[ _-]?keys?|token|secret|pin|otp|2fa)\b")
_KEYLIKE = re.compile(r"(?=\S*\d)(?=\S*[a-z])(?=\S*[A-Z])[\w+/=.~-]{16,200}")

for _s in (sys.stdout, sys.stderr):
    with contextlib.suppress(AttributeError, ValueError):
        _s.reconfigure(encoding="utf-8")


def records_folder():
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return base / "".join(c if c.isascii() and c.isalnum() else "-" for c in str(ROOT))


def words_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b["text"] for b in content or [] if isinstance(b, dict) and b.get("type") == "text"
                     and isinstance(b.get("text"), str))


def secret(text):
    flat = "".join(c for c in unicodedata.normalize("NFKD", text.lower().replace("\u0131", "i"))
                   if not unicodedata.combining(c))
    return bool(_SECRET.search(flat) or _KEYLIKE.search(outside.clean(text, outside._READ)))


def read(path):
    """[(moment, who, text)] in order, and whether the record has typed messages but no mark at all.
    `who` is `owner` or `model`. Everything the harness did not mark as typed by a human is left out: tool output,
    other sessions, notifications, `claude -p` prompts, compaction summaries."""
    out, queued, unmarked = [], set(), False
    with path.open(encoding="utf-8", errors="replace") as f:
        for raw in f:
            if '"user"' not in raw and '"assistant"' not in raw and '"queued_command"' not in raw:
                continue
            try:
                r = json.loads(raw)
                when = dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).astimezone()
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
            if r.get("isMeta") or r.get("isSidechain") or r.get("isCompactSummary") or r.get("isApiErrorMessage"):
                continue
            extra = r.get("attachment")
            if isinstance(extra, dict) and extra.get("type") == "queued_command":     # typed while the model worked
                record, text, mid = extra, words_of(extra.get("prompt")), True
            elif r.get("type") in ("user", "assistant") and isinstance(r.get("message"), dict):
                record, text, mid = r, words_of(r["message"].get("content")), False
            else:
                continue
            if not text.strip():
                continue
            if r.get("type") == "assistant":
                out.append((when, "model", text))
                continue
            origin = record.get("origin")
            if not isinstance(origin, dict) or origin.get("kind") != "human" or record.get("isMeta"):
                unmarked |= not mid and origin is None and not r.get("turnOrigin")
                continue
            if mid:
                queued.add(text)
            elif text in queued:
                continue
            out.append((when, "owner", text))
    return out, unmarked and not any(who == "owner" for _, who, _ in out)


def sort_out(turns, since, seen):
    """What goes where: (inbox lines, quarantine lines as (kind, moment, text), messages left out)."""
    # `asked`: the last message was the owner's and may be copied, so what the model says now answers it.
    inbox, quarantine, left_out, answer, asked = [], [], 0, None, False

    def close():
        nonlocal answer
        if answer and not secret(answer[1]):
            quarantine.append(("answer", *answer))
        answer = None

    for when, who, text in turns:
        if when <= since:
            continue
        if who == "model":
            answer = (when, text) if asked else None
            continue
        text = _HARNESS.sub(" ", text).strip()
        if not text or _SHELL.search(text) or re.match(r"/[a-z][\w:-]*(?:\s|$)", text):
            continue
        # A forked or resumed session carries the old records along in a new file.
        key = hashlib.sha256(f"{when.isoformat()}|{text}".encode("utf-8", "replace")).hexdigest()[:16]
        if key in seen:
            answer, asked = None, False
            continue
        seen.append(key)
        typed = _PASTED.sub(" (pasted text left out) ", text)
        if secret(text):
            left_out, answer, asked = left_out + 1, None, False       # the answers before and after go too
            continue
        close()
        asked = True
        own = _PASTED.sub(" ", text)
        if len(own.split()) < WORDS or len(own) > LIMIT or own.strip().count("\n") >= BREAKS or _TAG.search(own):
            quarantine.append(("said", when, typed))
        else:
            inbox.append(f'- {when:%Y-%m-%d %H:%M} "{outside.clean(typed, LIMIT)}"')
    close()
    return inbox, quarantine, left_out


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=60)


@contextlib.contextmanager
def alone():
    """Two sessions opened at the same moment must not both copy the same messages."""
    lock = STATE.with_suffix(".lock")
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        if time.time() - lock.stat().st_mtime > 600:        # its run died
            lock.unlink()
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        yield False
        return
    try:
        yield True
    finally:
        with contextlib.suppress(OSError):
            lock.unlink()


def save(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    os.replace(tmp, STATE)


def capture(dry):
    now = dt.datetime.now().astimezone()
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
        start = dt.datetime.fromisoformat(state["start"])
        done, seen = state["done"], state["seen"]
    except (OSError, ValueError, KeyError, TypeError):
        if not dry:
            save({"start": now.isoformat(), "done": {}, "seen": []})
        print("session capture: starts now on this machine, older sessions are not read")
        return
    inbox_blocks, quarantine, messages, left_out, unmarked = [], [], 0, 0, False
    for path in sorted(records_folder().glob("*.jsonl"), key=lambda p: p.stat().st_mtime):
        changed = path.stat().st_mtime
        if changed <= start.timestamp() or time.time() - changed < QUIET or done.get(path.stem, [0])[0] == changed:
            continue
        turns, bare = read(path)
        last = done.get(path.stem, [0, start.isoformat()])[1]
        said, foreign, dropped = sort_out(turns, max(start, dt.datetime.fromisoformat(last)), seen)
        done[path.stem] = [changed, max([last, *(t[0].isoformat() for t in turns[-1:])],
                                        key=dt.datetime.fromisoformat)]
        sid = re.sub(r"[^a-z0-9]", "", path.stem.lower())[:8] or "unknown"
        unmarked |= bare
        left_out += dropped
        messages += len(said) + sum(k == "said" for k, _, _ in foreign)
        if said:
            inbox_blocks.append(f"(from the session {sid}) The owner's own messages, copied by a script.\n"
                                + "\n".join(said))
        quarantine += [outside.line(k, f"{w:%Y-%m-%d %H:%M}", "session", sid, t, LIMIT) for k, w, t in foreign]
    if unmarked:
        print("session capture: a session has messages without a mark of who wrote them; those are not copied "
              "(an old Claude Code version?)")
    if dry:
        print(*inbox_blocks, *quarantine, sep="\n")
        return
    written = []
    if inbox_blocks:
        name = machine()
        path = ROOT / "memory" / "inbox" / f"{now:%Y-%m-%d}--{name}.md"
        for block in inbox_blocks:
            add_block(path, log_header(now, name), f"## {now:%H:%M}\n{block}")
        written.append(path)
    if quarantine:
        written.append(outside.quarantine("session", quarantine))
    known = {p.stem for p in records_folder().glob("*.jsonl")}
    save({"start": start.isoformat(), "done": {k: v for k, v in done.items() if k in known}, "seen": seen[-3000:]})
    if written:
        names = [p.relative_to(ROOT).as_posix() for p in written]
        ok = git("add", "--", *names).returncode == 0 and git(
            "commit", "-q", "-m", f"inbox: what was said in earlier sessions ({machine()})", "--", *names).returncode == 0
        print(f"session capture: {messages} message(s) of the owner copied from earlier sessions"
              + ("" if ok else "; the commit FAILED, the files are on disk"))
    if left_out:
        print(f"session capture: {left_out} message(s) left out, they speak of a password or a key")


def main():
    ap = argparse.ArgumentParser(description="Copy what was said in finished sessions into memory's intake.")
    ap.add_argument("--on", action="store_true", help="switch it on, after the owner said yes")
    ap.add_argument("--off", action="store_true", help="switch it off")
    ap.add_argument("--dry-run", action="store_true", help="print what would be written")
    a = ap.parse_args()
    if a.off:
        SWITCH.unlink(missing_ok=True)
        STATE.unlink(missing_ok=True)
        print("session capture is off; commit the removal of memory/.capture-sessions")
        return
    if a.on:
        SWITCH.write_text("on\n", encoding="utf-8")
        print("session capture is on; commit memory/.capture-sessions")
    if not SWITCH.exists() or not (ROOT / "memory" / "MEMORY.md").exists():
        return
    if SLEEP_LOCK.exists() and not a.dry_run:       # a consolidation is moving these files; next time
        return
    with alone() as mine:
        if mine:
            capture(a.dry_run)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError) as e:
        print(f"session capture: failed ({type(e).__name__}), nothing else is affected")
