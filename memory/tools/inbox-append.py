#!/usr/bin/env python3
"""inbox-append.py: adds one `## HH:MM` block to today's log, and opens the file properly when it is new.

Why it exists: "the day's first write opens the file with frontmatter" was a sentence in AGENTS.md. In the
reference deployment agents appended with `cat >>` instead and broke it three times in six days; one of
those logs was committed while lint was red. Sleep moves the logs to the archive, so the first write of
the day, and the chance to forget, comes round every day. The rule did not change; a tool now keeps it.

Usage:
  python3 memory/tools/inbox-append.py --text "What happened."
  echo "What happened." | python3 memory/tools/inbox-append.py
  python3 memory/tools/inbox-append.py --date 2026-03-14 --time 18:30 --text "..."   # another moment

Prints the path it wrote. It does not touch git; the commit is the caller's (AGENTS.md §0.1).
"""
import argparse
import datetime as dt
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _machine import ROOT, machine  # noqa: E402

INBOX = ROOT / "memory" / "inbox"
BOM = b"\xef\xbb\xbf"

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def append(text, when):
    """Everything is encoded before the file is opened, and a log is only added to. An earlier version
    rewrote the whole file: an encoding error in the middle of that left the day's log empty, and of two
    sessions writing at the same moment one could lose its block."""
    name = machine()
    path = INBOX / f"{when:%Y-%m-%d}--{name}.md"
    header = f"---\ntype: log\ndate: {when:%Y-%m-%d}\nmachine: {name}\n---\n# {when:%Y-%m-%d} ({name})\n".encode()
    block = f"\n## {when:%H:%M}\n{text}\n".encode("utf-8", "replace")
    INBOX.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb", buffering=0) as f:     # "x": of two sessions, only one opens the day
            f.write(header + block)
        return path
    except FileExistsError:
        old = path.read_bytes()
    for _ in range(20):
        if old:
            break
        time.sleep(0.01)                            # empty for a moment: the other session is opening it
        old = path.read_bytes()
    if old.startswith((b"---\n", b"---\r\n")):
        with path.open("ab") as f:
            f.write(block if old.endswith(b"\n") else b"\n" + block)
        return path
    # Opened by hand, without its header: what is there stays, the header goes on top.
    rest = old.removeprefix(BOM).strip()
    if not rest.startswith(b"---"):
        rest = (header + b"\n" + rest).rstrip()
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_bytes(rest + b"\n" + block)
    os.replace(tmp, path)
    return path


def main():
    now = dt.datetime.now()
    ap = argparse.ArgumentParser(description="Add one block to today's log.")
    ap.add_argument("--text", help="the block; read from stdin when omitted")
    ap.add_argument("--date", type=dt.date.fromisoformat, default=now.date(), help="YYYY-MM-DD (default: today)")
    ap.add_argument("--time", type=lambda s: dt.datetime.strptime(s, "%H:%M").time(), default=now.time(),
                    help="HH:MM (default: now)")
    a = ap.parse_args()
    # Bytes, because a Windows console decodes stdin with its own code page and mangles the text.
    text = a.text if a.text is not None else sys.stdin.buffer.read().decode("utf-8-sig", "replace")
    text = "\n".join(text.strip().splitlines())
    if not text:
        ap.error("an empty block is not written")
    print(append(text, dt.datetime.combine(a.date, a.time)).relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
