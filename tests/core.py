"""core.py: builds a small, set-up memory core in a temporary folder for the tests.

The tools find the repository from their own location, so a test copies the mechanism files and runs the
copies. Nothing is mocked in between: what a test runs is what a user runs. Every name and address in the
tests is made up.
"""
import datetime as dt
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "memory" / "tools"
TODAY = dt.date.today()
MACHINE = "testbox"

# The tests commit, so git needs a name, and the settings of the person running them must not matter.
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "ASSISTANT_", "CLAUDE"))}
ENV.update(GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_NAME="Test",
           GIT_COMMITTER_EMAIL="test@example.invalid", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_TERMINAL_PROMPT="0", PYTHONIOENCODING="utf-8")


def load(name):
    """Imports a tool by file name; most of them have a hyphen in it."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_").removesuffix(".py"), TOOLS / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def day(offset=0):
    return (TODAY + dt.timedelta(days=offset)).isoformat()


def template(name, **values):
    """A setup template as the interview writes it: placeholders filled in, the notes removed."""
    text = (REPO / "setup" / "templates" / name).read_text(encoding="utf-8")
    text = re.sub(r"\n<!-- TEMPLATE NOTES.*?-->\n?", "", text, flags=re.S)
    values = {"YYYY-MM-DD": day(), "NAME": "Sam", "LANGUAGE": "English", **values}
    return re.sub(r"\{\{([^}]+)\}\}", lambda m: values.get(m[1], "text"), text)


def topic(name, body, domain="work", **fields):
    head = {"id": name, "type": "topic", "domain": domain, "title": f'"{name}"', "summary": '"A test topic"',
            "status": "active", "updated": day(), **fields}
    return "---\n" + "".join(f"{k}: {v}\n" for k, v in head.items()) + f"---\n# {name}\n\n{body}\n"


def person(name, spelling, aliases, body="Colleague."):
    return (f'---\nid: {name}\ntype: entity\nentity: person\nname: "{spelling}"\n'
            f"aliases: [{', '.join(chr(34) + a + chr(34) for a in aliases)}]\ndomains: [work]\n"
            f"updated: {day()}\n---\n# {spelling}\n\n{body}\n")


def log(date, *blocks, machine=MACHINE):
    return (f"---\ntype: log\ndate: {date}\nmachine: {machine}\n---\n# {date} ({machine})\n"
            + "".join(f"\n## {9 + i:02d}:00\n{b}\n" for i, b in enumerate(blocks)))


class CoreTest(unittest.TestCase):
    """Each test gets its own set-up core in self.root, with a git history and an `origin` to push to."""

    maxDiff = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="eleman-test-")
        self.addCleanup(self.remove, tmp)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "core"
        self.root.mkdir()
        for name in ("AGENTS.md", "CLAUDE.md", ".gitignore", ".gitattributes"):
            shutil.copy(REPO / name, self.root / name)
        shutil.copytree(REPO / "memory", self.root / "memory", ignore=shutil.ignore_patterns(
            "__pycache__", ".state", ".index", ".machine", ".sleep-*", "secret", "delegate.ini"))
        self.write("memory/secret/README.md", "secret\n")
        self.write("memory/MEMORY.md", template("MEMORY.md", domain="work", **{"short scope": "the job"}))
        self.write("memory/domains/work/_index.md", template("domain-index.md", domain="work", Domain="Work"))
        self.write("memory/people/_index.md", template("people-index.md"))
        for name in ("state.md", "questions.md", "todo.md"):
            self.write(f"memory/{name}", template(name))
        self.write("memory/.machine", MACHINE + "\n")
        # The shell scripts look for `python3` on the PATH; it has to be the Python that runs the tests.
        python = self.tmp / "bin" / "python3"
        python.parent.mkdir()
        python.write_bytes(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n'.encode("utf-8"))
        python.chmod(0o755)
        self.env = {**ENV, "PATH": f"{python.parent}{os.pathsep}{ENV.get('PATH', '')}"}
        self.origin = self.tmp / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True, env=ENV)
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(self.origin))
        self.commit("setup: initial memory core")
        self.git("push", "-q", "-u", "origin", "main")

    @staticmethod
    def remove(tmp):
        # git writes its objects read-only, and Windows does not delete a read-only file.
        def writable(func, path, _):
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(tmp.name, onerror=writable)
        tmp.cleanup() if os.path.exists(tmp.name) else tmp._finalizer.detach()

    # --- files ---
    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))      # bytes: no Windows line endings
        return path

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def append(self, rel, text):
        return self.write(rel, self.read(rel) + text)

    def replace(self, rel, old, new):
        text = self.read(rel)
        self.assertIn(old, text)
        return self.write(rel, text.replace(old, new, 1))

    # --- commands ---
    def git(self, *args, check=True):
        r = subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=ENV)
        if check and r.returncode:
            self.fail(f"git {' '.join(args)}: {r.stderr}")
        return r.stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def tool(self, name, *args, stdin=None, env=None):
        """Runs a tool of the copied core; returns the finished process."""
        path = self.root / "memory" / "tools" / name
        head = ["sh"] if name.endswith(".sh") else [sys.executable]
        return subprocess.run([*head, str(path), *args], cwd=self.root, input=stdin, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120, env={**self.env, **(env or {})})

    def lint(self):
        r = self.tool("lint.py")
        return r.returncode, r.stdout + r.stderr

    def audit(self, *args):
        r = self.tool("sleep-audit.py", *args)
        return r.returncode, r.stdout + r.stderr

    def assertGreen(self, result):
        self.assertEqual(result[0], 0, result[1])

    def assertRed(self, result, *words):
        self.assertEqual(result[0], 1, result[1])
        for w in words:
            self.assertIn(w, result[1])
