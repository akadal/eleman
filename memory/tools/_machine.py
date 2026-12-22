"""_machine.py: the one answer to "which machine is this?" (stdlib only).

Every log file name ends with it. Four tools used to work it out for themselves and did not agree, so on
a machine without `memory/.machine` one day got two logs under two names.

Order: `memory/.machine` (the name given at setup), then ASSISTANT_MACHINE, then the host name. A cloud
container clones the repository afresh and loses the file; set the variable there.

Python tools import machine(); shell scripts run this file and read the name it prints.
"""
import os
import re
import socket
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


if __name__ == "__main__":
    print(machine())
