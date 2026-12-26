#!/usr/bin/env python3
"""sleep-audit.py — mechanical quality audit of a consolidation diff.

Why this exists: once sleep runs unattended (scheduled nightly run), the human diff review is
gone. `lint.py` checks the *schema*; nothing checked the *distillation itself*. The failure it
catches is not hypothetical — it was measured in the reference deployment: `consolidation.md` had
said "budgets are targets, not ceilings; aggressive distillation is lossless" for 25 days, yet
20 of 61 topic files sat in the 95-100% band of the ceiling and none went over. Consolidation was
optimising "don't turn the lint red" instead of "distil". Prose alone could not stop that; a
mechanical gate can.

Nine checks, all diff-based (no LLM):
  1. FABRICATION — a dated fact added to L1 must have its date somewhere in the raw layer.
  2. LOSS        — a removed dated line's CONTENT must survive (same file, History, or archive).
  3. BLOAT       — the number of files in the ceiling band must not grow.
  4. RATCHET     — a file pressed against the ceiling may not grow at all.
  5. L2          — archive is append-only; memory *content* is never deleted (operational
                   state such as memory/.sleep-lock is outside that rule).
  6. ADDRESS     — a link, e-mail address or account number new to L1 or to a new archive file must
                   appear in a trusted source; one that exists only in outside text may not settle.
  7. PERSON      — a name or alias new to people/ must appear in a log, in people/, or in an archive
                   note a session wrote; not merely in what an earlier night distilled.
  8. APPROVAL    — a question that proposes a rule change must quote a whole sentence from a log.
  9. SEPARATE    — the consolidation commit may not carry a rule, tool, hook or router change.

Usage:
  python memory/tools/sleep-audit.py            # working tree vs HEAD (before committing)
  python memory/tools/sleep-audit.py --last     # audit the most recent 'sleep:' commit
  python memory/tools/sleep-audit.py --last <sha>

Exit: 0 = green (safe to commit), 1 = red (do not commit; fix, or reset --hard pre-sleep).
Dependencies: stdlib + git.
"""

from __future__ import annotations

import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _outside as outside  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
MEMORY = ROOT / "memory"

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

BAND = 0.95              # above this fraction of the ceiling counts as "pressed against it"
RATCHET_TOLERANCE = 150  # growth below this on an over-target file is normal evolution

# Calibration note: the first version turned red when an over-target file grew by 3 characters.
# That blocks even a factual correction — too strict to live with. The line drawn instead:
# any growth of a file already in the ceiling band is pathological (that is exactly where the
# "lean on the ceiling instead of distilling" behaviour is produced); growth of an over-target
# file that is not yet in the band is normal unless it exceeds RATCHET_TOLERANCE.

DATE_RE = re.compile(r"\[(\d{4}-\d{2}-\d{2})")
L1_RE = re.compile(r"^memory/(domains|people)/.*\.md$")
# Mechanism lives in its own commit, and the night run has no way to change it.
MECHANISM_RE = re.compile(r"^(memory/(tools|rules)/|\.claude/|\.github/|AGENTS\.md$|CLAUDE\.md$)")
SURFACE_RE = re.compile(r"^memory/(domains/|people/|state\.md$|MEMORY\.md$|questions\.md$)")
DETAIL_RE = re.compile(r"^memory/archive/(?!inbox/|quarantine/)")      # detail files the distiller opens
# Trusted text: whatever the owner, a session or an earlier green run wrote.
TRUSTED = (":(exclude)memory/quarantine", ":(exclude)memory/archive/quarantine", ":(exclude)memory/secret")
EXEMPT_RE = re.compile(r"←\s*\[\[|\[\[archive|\(default:")

errors: list[str] = []
warnings: list[str] = []


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout or ""


def budgets() -> dict:
    """format.md is the single schema authority (invariant #4) — budgets are read from it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_lint", Path(__file__).parent / "lint.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return (m.load_config().get("budgets_chars") or {})


def kind(path: str) -> str | None:
    if not L1_RE.match(path):
        return None
    if path == "memory/people/_index.md":
        # Same budget as lint uses [2026-09-18]. If the two gates read different budgets the
        # calibration is only half done -- the "ported but the caller stayed behind" failure.
        return "people_index"
    if path.startswith("memory/people/"):
        return "index" if path.endswith("_index.md") else "entity"
    return "index" if path.endswith("_index.md") else "topic"


def collect(base: str, target: str | None) -> dict:
    span = [base] if target is None else [base, target]
    files = []
    for ln in git("diff", "--name-status", "-M", *span).splitlines():
        p = ln.split("\t")
        if len(p) >= 2:
            files.append((p[0], p[1], p[-1]))

    added, removed = {}, {}
    # Untracked files are invisible to `git diff`. When consolidation moves detail into a NEW
    # archive file, that file is not tracked yet; without this the audit cannot see it and reads
    # the move as a loss (false red) — or worse, leaves a hole where a real loss could hide.
    if target is None:
        for ln in git("status", "--porcelain", "-uall").splitlines():      # -uall: a new folder is listed file by file
            if ln.startswith("?? "):
                rel = ln[3:].strip().strip('"')
                f = ROOT / rel
                if f.is_file() and rel.endswith(".md"):
                    files.append(("A", rel, rel))
                    added.setdefault(rel, []).extend(
                        f.read_text(encoding="utf-8", errors="replace").splitlines())

    current = None
    for ln in git("diff", "-U0", "-M", *span).splitlines():
        if ln.startswith("+++ b/"):
            current = ln[6:]
        elif ln.startswith("+") and not ln.startswith("+++") and current:
            added.setdefault(current, []).append(ln[1:])
        elif ln.startswith("-") and not ln.startswith("---") and current:
            removed.setdefault(current, []).append(ln[1:])
    return {"files": files, "added": added, "removed": removed}


def content(path: str, ref: str | None) -> str:
    if ref is None:
        f = ROOT / path
        return f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
    return git("show", f"{ref}:{path}")


def words(text: str) -> set:
    """Content words: 4+ characters, lowercased. Markdown and punctuation dropped."""
    return {w for w in re.sub(r"[^\w\s]", " ", text.lower()).split()
            if len(w) >= 4 and not w.isdigit()}


def check_fabrication(d: dict, target: str | None) -> None:
    pool = []
    for folder in ("archive/inbox", "inbox", "archive/quarantine", "quarantine"):
        for f in sorted((MEMORY / folder).glob("*.md")):
            pool.append(f.read_text(encoding="utf-8", errors="replace"))
    for path, lines in d["added"].items():
        if path.startswith("memory/archive/"):
            pool.append("\n".join(lines))
    raw = "\n".join(pool)

    for path, lines in d["added"].items():
        if not kind(path):
            continue
        before = content(path, "HEAD" if target is None else f"{target}^")
        for ln in lines:
            if EXEMPT_RE.search(ln):
                continue
            for date in DATE_RE.findall(ln):
                if date in raw or date in before:
                    continue
                errors.append(f"FABRICATION  {path}: [{date}] is nowhere in the raw layer "
                              f"→ {ln.strip()[:70]}")


def check_loss(d: dict, target: str | None) -> None:
    """A removed dated line's CONTENT must survive somewhere.

    The first version compared only the DATE stamp and failed its own negative test: deleting
    three dated lines left the audit green, because another line (even the archive file's own
    "facts are dated 2026-09-09" sentence) carried the same date. A date is not a fact's identity;
    its content is. The 40% threshold is deliberately loose — consolidation *rewrites* lines when
    it compresses, so demanding an exact match would redden every run. Rewording passes;
    evaporation does not.
    """
    added_pool = []
    for v in d["added"].values():
        added_pool.extend(v)
    pool_added = words(" ".join(added_pool))

    for path, lines in d["removed"].items():
        if not kind(path):
            continue
        pool = pool_added | words(content(path, target))
        for ln in lines:
            if "[void:" in ln or not ln.strip() or not DATE_RE.search(ln):
                continue
            ws = words(re.sub(r"\[\d{4}-\d{2}-\d{2}[^\]]*\]", "", ln))
            if len(ws) < 3:
                continue
            ratio = len(ws & pool) / len(ws)
            if ratio < 0.4:
                errors.append(f"LOSS         {path}: content evaporated ({int(ratio * 100)}% left) "
                              f"→ {ln.strip()[:70]}")


def check_bloat_and_ratchet(d: dict, target: str | None) -> None:
    b = budgets()
    before_ref = "HEAD" if target is None else f"{target}^"
    band_before = band_after = 0

    # Only CHANGED files are walked: an unchanged file contributes equally to both sides and
    # cancels out in the "did the band grow?" question.
    for path in sorted(set(list(d["added"]) + list(d["removed"]))):
        k = kind(path)
        if not k or k not in b or not b[k]:
            continue
        target_b, ceiling = b[k]
        if not ceiling:
            continue
        n_after = len(content(path, target))
        n_before = len(content(path, before_ref))
        if n_before > ceiling * BAND:
            band_before += 1
        if n_after > ceiling * BAND:
            band_after += 1
        if target_b and n_after > n_before:
            growth = n_after - n_before
            if n_before > ceiling * BAND:
                errors.append(f"RATCHET      {path}: was against the ceiling ({n_before}/{ceiling}) "
                              f"and grew (+{growth}) — compress, or move detail to the archive")
            elif n_before > target_b and growth > RATCHET_TOLERANCE:
                errors.append(f"RATCHET      {path}: was over target ({n_before} > {target_b}) and "
                              f"grew by {growth} (tolerance {RATCHET_TOLERANCE}) — compress")

    band_total = 0
    for p in MEMORY.rglob("*.md"):
        rel = p.relative_to(ROOT).as_posix()
        k = kind(rel)
        if not k or k not in b or not b[k] or not b[k][1]:
            continue
        if len(p.read_text(encoding="utf-8", errors="replace")) > b[k][1] * BAND:
            band_total += 1

    if band_after > band_before:
        errors.append(f"BLOAT        files in the top {int(BAND * 100)}% band grew "
                      f"({band_before} → {band_after}) — budgets are targets, not ceilings")
    elif band_total:
        warnings.append(f"{band_total} files sit in the top {int(BAND * 100)}% band "
                        f"(not increased by this run) — see the compression quota in consolidation.md")


def check_l2(d: dict, target: str | None) -> None:
    for status, old, new in d["files"]:
        # "There is no deletion" is about memory CONTENT: fact files, the archive, entities.
        # Operational state (dotfiles under memory/, such as memory/.sleep-lock) and logs moving
        # out of inbox are outside it — releasing the lock IS the protocol (§6), not a breach.
        # The first version counted the lock and turned every sleep commit red; it did not show up
        # in the pre-commit check because the lock is still held at that moment.
        gate = next((g for g in ("inbox", "quarantine") if old.startswith(f"memory/{g}/")), "")
        operational = old.startswith("memory/.") or bool(gate)
        if status.startswith("D") and old.startswith("memory/") and not operational:
            errors.append(f"L2           {old}: deleted — there is no deletion (invariant #5)")
        if status.startswith("R") and gate:
            if not new.startswith(f"memory/archive/{gate}/"):
                errors.append(f"L2           {old} → {new}: a processed log belongs in archive/{gate}/")
            elif content(old, "HEAD" if target is None else f"{target}^").strip() != content(new, target).strip():
                errors.append(f"L2           {new}: content changed while archiving (L2 is immutable)")
        if status.startswith("M") and old.startswith("memory/archive/"):
            errors.append(f"L2           {old}: an archive file was modified (append-only, invariant #1)")


def known(address: str, before: str) -> bool:
    """Is this address in trusted text, as a whole, written this way or another (evil[.]com)?"""
    places = (before, "--", "memory", "AGENTS.md", "README.md", *TRUSTED)
    digits = re.sub(r"\D", "", address)
    if len(digits) > 9 and not re.search(r"[^\W\d_]{3}|/", address):      # a number: its spacing does not matter
        return bool(git("grep", "-hE", "-e", "[^0-9]{0,3}".join(digits), *places))
    address = re.sub(r"(?i)^https?://(?:www\.|(?:dx\.)?doi\.org/)?|/+$", "", address)     # a known site by link
    whole = re.compile(rf"(?<![\w-]){re.escape(address)}(?![\w-]|\.[\w-])", re.I)
    part = max(re.split(r"[\W_]+", address), key=len)
    return any(whole.search(ln) or whole.search(outside.flat(ln))
               for wanted in (address, part if len(part) > 3 else address)
               for ln in git("grep", "-hiF", "-e", wanted, *places).splitlines())


def check_address(d: dict, target: str | None) -> None:
    """A link, e-mail address or account number new to L1 must appear in a trusted source.

    Why: the distiller also reads outside text. "Here is my new account number" or "the document has
    moved to this address", stored as a fact, later sends the owner or the agent to the wrong place.
    An address the owner or an interactive session wrote passes; one that exists only in quarantine
    is red (rules/input-safety.md). New archive files are checked too: the next night takes the archive
    for a trusted source, so an address parked there would pass the gate one day later.
    """
    before = "HEAD" if target is None else f"{target}^"
    foreign = re.sub(r"\s", "", outside.flat(git("grep", "-h", "^- ", before, "--", "memory/quarantine",
                                                 "memory/archive/quarantine"))).lower()
    new = {}
    for path, lines in d["added"].items():
        if kind(path) or DETAIL_RE.match(path) or path in ("memory/state.md", "memory/questions.md", "memory/todo.md"):
            for ln in lines:
                ln = re.sub(r"\[\[[^\]\n]*\]\]|\bmemory/[\w./-]+", " ", ln)       # lint resolves these
                # An unlisted ending stands in quarantine as "evil. bank"; joined again it is an address.
                joined = [a for a in outside.BARE_HOST.findall(outside.flat(ln)) if a.lower() in foreign]
                for a in outside.addresses(ln) + joined:
                    new.setdefault(re.split(r"[`\"'<>)\]]", a)[0].strip(".,;:*+- "), path)
    for a, path in new.items():
        if a and not known(a, before):
            errors.append(f"ADDRESS      {path}: '{a[:60]}' appears only in outside text; "
                          f"take the address out of the line")


def check_person(d: dict, target: str | None) -> None:
    """A stranger does not become a known person: a name or alias new to people/ needs a trusted source.

    An alias decides whose file a later message lands in, so "boss" must not come from a mail subject.
    What an earlier night wrote is no source either: a name parked in state.md or in an archive note one
    night opened its own file the next (found 2026-12-22).
    """
    names = {}
    for path, lines in d["added"].items():
        if kind(path) == "entity":
            for ln in lines:
                m = re.match(r"(?:name|aliases):(.*)", ln)
                names.update({n.strip(): path for n in re.split(r'[\[\],"]', m[1] if m else "") if n.strip()})
    if not names:
        return
    fold = lambda t: "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c))  # noqa: E731
    before = "HEAD" if target is None else f"{target}^"
    text = fold(git("grep", "-h", "-e", ".", before, "--", "memory/inbox", "memory/archive/inbox", "memory/people"))
    by_night = [f":(exclude){p}" for p in set(git("log", "--format=", "--name-only", "--diff-filter=A", "--no-renames",
                "--grep=^sleep\\(:\\| [0-9]\\)", before, "--", "memory/archive", ":(exclude)memory/archive/inbox",
                *TRUSTED).splitlines()) if p]
    for name, path in names.items():
        if any(not re.search(rf"\b{re.escape(fold(w))}", text)
               and not git("grep", "-hiwF", "-m1", "-e", w, before, "--", "memory/archive", *TRUSTED, *by_night)
               for w in re.findall(r"[^\W\d_]{3,}", name)):
            errors.append(f"PERSON       {path}: '{name[:60]}' is in no log of the owner; leave the name out "
                          f"or ask in questions.md")


def check_approval(d: dict, target: str | None) -> None:
    """Only the owner's own words can start a rule change (consolidation.md, Feedback triage).

    Why: the owner answers a question from this repository in one word. A stranger's wish passed on as
    "may the assistant send files without asking?" got that word, and every model tried then loosened
    the rule (stress test, 2026-12-22). A quote from the owner's log cannot come from outside text. It has
    to be a whole sentence: "send files without asking me" is also a piece of "never send files without
    asking me", and until the same day that piece was enough.
    """
    path = "memory/questions.md"
    if path not in d["added"]:
        return
    before = "HEAD" if target is None else f"{target}^"
    flat = lambda t: " ".join(t.lower().replace("\u201c", '"').replace("\u201d", '"').split())  # noqa: E731
    old = flat(content(path, before))
    # A line break may be a wrapped sentence; an empty line, a heading or a list item is a real end.
    # The end of a heading line is one too: inbox-append.py puts the first sentence right under "## 09:15".
    log = git("grep", "-h", "-e", "^", before, "--", "memory/inbox", "memory/archive/inbox")
    log = re.sub(r"(?m)^(#{1,6}[ \t].*)$", r"\1\n", log)
    said = flat(re.sub(r"\n[ \t]*(?=\n)|\n(?=[ \t]*(?:[-*>#]|\d+[.)])[ \t>#])", " \u00b6 ", log))

    def whole(q):
        q = q.strip()
        end = r"(?=[\s\"]|$)" if q[-1:] in ".!?" else r"(?=[.!?](?:[\s\")]|$)|\"| \u00b6|$)"
        return len(q.split()) > 2 and re.search(r'(?:^|[.!?][")]? |"|\u00b6 )' + re.escape(q) + end, said)

    for item in re.findall(r"(?ms)^- \[[^\]\n]*\] approval\b.*?(?=^\S|\Z)", content(path, target)):
        item, title = flat(item), re.search(r"\*\*(.+?)\*\*", flat(item))
        # Merging people, an alias, a domain: those change what memory holds and no rule.
        if (title and title[1] in old) or re.search(r"\u2192 `?memory/(?:domains|people)/[^\u2192]*$", item):
            continue
        if not any(whole(q) for q in re.findall(r'"([^"]+)"', item)):
            errors.append(f"APPROVAL     {path}: a proposed rule change must quote a whole sentence of the "
                          f"owner's from the log, word for word (an item about people or a domain ends in \u2192 memory/people/\u2026 or "
                          f"memory/domains/\u2026); without a quote take it out \u2192 {item[:70]}")


def check_separate(d: dict) -> None:
    """Invariant #2: mechanism is its own commit. The night run reads outside text, so a rule, tool or
    hook change inside its diff is a stop, not a style remark. A mechanism-only diff passes."""
    mech = sorted({p for _, _, p in d["files"] if MECHANISM_RE.match(p)})
    if mech and any(SURFACE_RE.match(p) for _, _, p in d["files"]):
        errors.append("SEPARATE     " + ", ".join(mech) + ": mechanism change inside a consolidation "
                      "diff (invariant #2). Commit it on its own, then run this gate again")


def main() -> int:
    argv = sys.argv[1:]
    target = None
    if "--last" in argv:
        i = argv.index("--last")
        sha = argv[i + 1] if len(argv) > i + 1 and not argv[i + 1].startswith("-") else ""
        if not sha:
            # "sleep: ..." and "sleep 2026-12-22: ...", but not "sleep lock: ..."
            sha = git("log", "--format=%H", "--grep=^sleep\\(:\\| [0-9]\\)", "-1").strip()
        if not sha:
            print("sleep-audit: no sleep commit found to audit")
            return 0
        target, base = sha, f"{sha}^"
        print(f"sleep-audit: {sha[:8]} — {git('log', '-1', '--format=%s', sha).strip()}")
    else:
        base = "HEAD"
        print("sleep-audit: working tree vs HEAD (pre-commit)")

    d = collect(base, target)
    if not d["files"]:
        print("sleep-audit: no changes — green")
        return 0

    check_fabrication(d, target)
    check_loss(d, target)
    check_bloat_and_ratchet(d, target)
    check_l2(d, target)
    check_address(d, target)
    check_person(d, target)
    check_approval(d, target)
    check_separate(d)

    for w in warnings:
        print(f"WARN   {w}")
    for e in errors:
        print(e)
    if errors:
        print(f"sleep-audit: RED — {len(errors)} finding(s). Do not commit; fix, or "
              f"`git reset --hard pre-sleep`.")
        return 1
    print(f"sleep-audit: green — {len(d['files'])} file(s) audited, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
