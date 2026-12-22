#!/usr/bin/env python3
"""fetch.py — READ Calendar + Tasks + Gmail; one line per item lands in quarantine (AGENTS.md §10).

sleep-sandbox.py runs it before the distiller. There are no raw dumps: an event line for the
calendar, due date plus title for tasks, sender plus subject for mail. There is no writing to any
external system here (that lives in write.py, and it asks for approval).

Titles, subjects and sender names are typed by other people. Until 2026-12-22 they were appended to
the inbox as they came: a subject with a line break in it could open a fake `## HH:MM` block there,
in the file that holds the owner's own words. Every value now goes through _outside.py, the sender
is shown by address ("unverified" when Gmail could not confirm its domain), an invitation by somebody
else is an `invite` until the owner accepts it, and the lines go to memory/quarantine/
(memory/rules/input-safety.md).

Usage: python3 fetch.py [--days 14] [--stdout]

  --stdout  print instead of writing. Use this for a look at the start of a session: without it,
            every session would pile another block into quarantine.
"""
import argparse
import datetime as dt
import sys
import time
import urllib.error
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
import _outside as outside  # noqa: E402
from _api import access_token, api, error_message, state_get, state_set  # noqa: E402

TASKS = "https://tasks.googleapis.com/tasks/v1/lists/@default/tasks"


def calendar(tok, days):
    now = dt.datetime.now(dt.timezone.utc)
    r = api("https://www.googleapis.com/calendar/v3/calendars/primary/events", tok, params={
        "timeMin": now.isoformat().replace("+00:00", "Z"),
        "timeMax": (now + dt.timedelta(days=days)).isoformat().replace("+00:00", "Z"),
        "singleEvents": "true", "orderBy": "startTime", "maxResults": 50,
    })
    out = []
    for e in r.get("items", []):
        s, by = e.get("start", {}), e.get("organizer") or {}
        when = s.get("dateTime", s.get("date", "?"))[:16].replace("T", " ")
        answer = next((x.get("responseStatus") for x in e.get("attendees", []) if x.get("self")), "")
        if answer == "declined":
            continue
        # Anybody can put an invitation into this calendar. Only the owner's own entries are theirs.
        kind = "event" if by.get("self") or answer == "accepted" else "invite"
        who = "calendar" if by.get("self") else outside.sender(by.get("email"))
        out.append(outside.line(kind, when, "google", who, e.get("summary", "(untitled)")))
    return out


def tasks(tok, limit=30):
    """Open Google Tasks. If access is missing the tool does not break; Google's own error
    sentence comes back as a line (the cause may be a scope, or a disabled API)."""
    try:
        r = api(TASKS, tok, params={"showCompleted": "false", "maxResults": limit})
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return [outside.line("warning", "", "google", "tasks",
                                 f"could not read Tasks: {error_message(e) or 'permission error'}")]
        raise
    out = []
    for t in r.get("items", []):
        title = (t.get("title") or "").strip()
        if not title:
            continue  # Tasks lists can hold blank rows; noise, keep it out of the summary
        out.append(outside.line("task", (t.get("due") or "")[:10], "google", "tasks", title))
    return sorted(out)


def mail(tok, limit=100):
    """Mail in the primary tab since the last fetch, read or not, newest first. Above the limit the oldest
    are left out, and a line says so: a mail that was skipped in silence would never be looked at again.

    Read mail counts too. People open what matters on their phone, so "unread only" kept exactly the mail
    that mattered out of memory. And the mark is in seconds: Gmail takes a plain date as midnight in
    California, so with one the mail of the hours after a nightly fetch was never seen east of there."""
    since = state_get("gmail_last_fetch")
    q = "category:primary -in:sent -in:chats " + (f"after:{since}" if isinstance(since, int) else "newer_than:2d")
    found, page = [], None
    while len(found) <= limit:
        r = api("https://gmail.googleapis.com/gmail/v1/users/me/messages", tok,
                params={"q": q, "maxResults": limit, **({"pageToken": page} if page else {})})
        found += r.get("messages", []) or []
        page = r.get("nextPageToken")
        if not page:
            break
    out = []
    if len(found) > limit:
        out.append(outside.line("warning", "", "gmail", "tap", f"only the newest {limit} mails were read"))
    for m in found[:limit]:
        d = api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{m['id']}", tok,
                params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Authentication-Results"]})
        heads = [(x["name"], x.get("value") or "") for x in d.get("payload", {}).get("headers", [])]
        who = outside.sender(", ".join(v for k, v in heads if k.lower() == "from"))
        if who != "no-address" and not outside.confirmed(heads, who):
            who += " unverified"
        subject = next((v for k, v in heads if k.lower() == "subject"), "(no subject)")
        out.append(outside.line("mail", "", "gmail", who, subject))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--stdout", action="store_true", help="print instead of writing to quarantine")
    a = ap.parse_args()

    tok = access_token()
    started = int(time.time())          # taken before the search, so nothing falls between two fetches
    events, open_tasks, mails = calendar(tok, a.days), tasks(tok), mail(tok)
    lines = events + open_tasks + mails
    count = f"next {a.days} days: {len(events)} event(s), {len(open_tasks)} task(s), {len(mails)} new mail"
    if a.stdout:
        print("\n".join([f"Google, {count}", *lines]))
        return
    p = outside.quarantine("google", lines)
    state_set("gmail_last_fetch", started)
    print(f"quarantine: {p.name}, {count}")


if __name__ == "__main__":
    main()
