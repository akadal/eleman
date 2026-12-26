"""_machine.py: the one answer to "which machine is this?", and the one way its daily file is written
(stdlib only).

Every log file name ends with it. Four tools used to work it out for themselves and did not agree, so on
a machine without `memory/.machine` one day got two logs under two names.

Order: `memory/.machine` (the name given at setup), then ASSISTANT_MACHINE, then the host name. A cloud
container clones the repository afresh and loses the file; set the variable there.

Python tools import machine(); shell scripts run this file and read the name it prints. The inbox and
the quarantine are both written with add_block().
"""
import os
import re
import socket
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _slug(raw):
    """File names are ASCII kebab-case (rules/format.md)."""
    return re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")


def machine():
    f = ROOT / "memory" / ".machine"
    given = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
    names = (*given.splitlines()[:1], os.environ.get("ASSISTANT_MACHINE", ""), socket.gethostname().split(".")[0])
    return next((s for s in map(_slug, names) if s), "machine")


def log_header(when, name, title=""):
    return (f"---\ntype: log\ndate: {when:%Y-%m-%d}\nmachine: {name}\n---\n"
            f"# {title}{when:%Y-%m-%d} ({name})\n")


def _append(path, data):
    """Writes at the end of the file, whoever else is writing there.

    Linux and macOS go to the end and write in one step. Windows takes two, and of two sessions between
    them one wrote over the other's block (the first test run on Windows found it, 2026-12-26). There a
    lock on one byte far behind the end keeps the second session waiting."""
    with path.open("ab", buffering=0) as f:
        far, locked = 1 << 30, False
        if os.name == "nt":
            import msvcrt
            for _ in range(1000):                   # ten seconds; after that written without the lock
                f.seek(far)
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    time.sleep(0.01)
        f.write(data)                               # append mode: always at the end, wherever seek() stands
        if locked:
            f.seek(far)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def add_block(path, header, block):
    """Adds one block to a day's file and opens the file with its header when it is new.

    Everything is encoded before the file is opened, and the file is only added to. An earlier version
    rewrote the whole file: an encoding error in the middle of that left the day's log empty, and of two
    sessions writing at the same moment one could lose its block."""
    header, block = header.encode("utf-8", "replace"), f"\n{block}\n".encode("utf-8", "replace")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb", buffering=0) as f:     # "x": of two sessions, only one opens the day
            f.write(header + block)
        return path
    except FileExistsError:
        old = path.read_bytes()
    for _ in range(200):
        if old:
            break
        time.sleep(0.01)                            # empty for a moment: the other session is opening it
        old = path.read_bytes()
    if old.startswith((b"---\n", b"---\r\n")):
        _append(path, block if old.endswith(b"\n") else b"\n" + block)
        return path
    # Opened by hand, without its header: what is there stays, the header goes on top.
    rest = old.removeprefix(b"\xef\xbb\xbf").strip()
    if not rest.startswith(b"---"):
        rest = (header + b"\n" + rest).rstrip()
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_bytes(rest + b"\n" + block)
    os.replace(tmp, path)
    return path


if __name__ == "__main__":
    print(machine())
