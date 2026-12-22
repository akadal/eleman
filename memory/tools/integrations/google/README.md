# Google integration — optional

A read tap for Calendar, Tasks, Gmail and Drive, plus a write path that **cannot send mail**. It is off
until you configure it, and nothing in the memory core depends on it.

Standard library only, like everything else here. It talks to Google's REST APIs directly rather
than going through an MCP server, because this repository has to work from any machine with any
assistant — an MCP server binds you to one harness.

## What it does

| Script | Direction | Notes |
|---|---|---|
| `auth.py` | — | One-time OAuth. A human approves it in a browser. |
| `fetch.py` | read | Upcoming events, open tasks, new mail → one line each in `memory/quarantine/`. The nightly run calls it by itself once `google-token.json` exists. |
| `write.py` | write | Calendar event, Google Task (create / `task-update` / `task-delete`), or a Gmail **draft** (`--update <id>` fixes an existing draft in place). Nothing happens without `--confirm`. |
| `drive.py` | read | Search, list and download files from Drive. Read-only scope, no write call. |

`fetch.py` writes summaries, never raw dumps: an event line for the calendar, due date plus title
for tasks, sender address plus subject for mail. Mail means everything that reached the primary tab since
the last nightly fetch, opened or not: what you read on your phone is usually what matters. Titles,
subjects and names are typed by other people, so they do not go to the inbox, which holds your own
words. `memory/tools/_outside.py` reduces each one to a single clean line and writes it to
`memory/quarantine/` (`memory/rules/input-safety.md`).

## The send guarantee

Google does not offer a "write a draft but never send" scope — `gmail.compose` is allowed to send
too. So the guarantee is not a scope, it is the code: **`write.py` contains no call to
`messages.send` or `drafts.send`**, and none may be added. Sending is left to you, in Gmail.

If you review one file in this directory before trusting it, review that one.

## Setup

1. **Google Cloud Console** → create a project → enable the Calendar API, the Tasks API, the
   Gmail API and, if you want `drive.py`, the Drive API. An API you forget to enable fails later
   with a 403 that names the missing API — that 403 is about the *project*, not about your scopes.
2. **Credentials → OAuth client ID → Desktop app** → download the JSON and save it as
   `memory/secret/google-oauth-client.json`.
3. Authorise once:

   ```bash
   python3 memory/tools/integrations/google/auth.py
   ```

   A browser opens; approve it. The refresh token lands in `memory/secret/google-token.json`.

   If the browser is on another device, or the agent runs in a container, use the two-step
   manual mode: `--manual-start`, then `--manual-finish "<the URL from the address bar>"`.

4. **Publish the app.** On the OAuth consent screen (newer consoles: *Google Auth Platform →
   Audience*), move the publishing status from **Testing** to **In production**.

   This step is not optional for a tap you want to keep. While an app sits in Testing, Google
   revokes its refresh tokens after **seven days** — the integration works all week and then dies
   with `invalid_grant`, which looks like a code bug and is not one. Publishing stops the clock.

   You do not need Google's verification review for your own account: the consent screen will warn
   that the app is unverified, and you click through *Advanced → Go to <app> (unsafe)*. Verification
   is about letting *other people* use the app.

Both credential files live under `memory/secret/`, which is gitignored by default.

A refresh token can still die later — you revoke it, six months pass without use, you change your
account password, or one client accumulates more than 100 tokens for the account. Re-running
`auth.py` is the fix in every case.

## Using it

```bash
# a look at the start of a session — prints, writes nothing
python3 memory/tools/integrations/google/fetch.py --stdout

# what the nightly run does: appends one line per item to today's quarantine file
python3 memory/tools/integrations/google/fetch.py --days 14

# dry run: shows exactly what it would create
python3 memory/tools/integrations/google/write.py event \
  --title "Dentist" --start 2026-09-20T10:00

# and for real
python3 memory/tools/integrations/google/write.py event \
  --title "Dentist" --start 2026-09-20T10:00 --confirm

# a decision changed? realign the trace it left in Tasks instead of leaving a stale one.
# --find must match exactly one task, otherwise the tool refuses to run.
python3 memory/tools/integrations/google/write.py task-update \
  --find "pick a journal" --title "Upload the preprint" --due 2026-10-05 --confirm
```

```bash
# Drive: find a file, then pull it down to a local path
python3 memory/tools/integrations/google/drive.py --search "week01"
python3 memory/tools/integrations/google/drive.py \
  --download "Teaching/Courses/Intro/week01.html" --dest ./week01.html
```

`drive.py` exists because a synced Drive folder is not a reliable path: on macOS the file-access
prompt is granted per process, so one session reads the folder and the next gets *Operation not
permitted*. Going through the API removes the machine from the equation.

`--stdout` matters more than it looks: without it, a look at the start of every session would pile
another block into quarantine, and consolidation would keep re-distilling the same calendar.

## Reminders, and why a phone sometimes stays quiet

An event gets a popup reminder 60 minutes ahead by default (`--remind N`, `0` to turn it off).
Popups are scheduled *locally on the device*: if the reminder time passes before the event has
synced to your phone, the notification is never created, and Google will not fire the backlog
afterwards. The tool warns you under ten minutes. When it genuinely matters, add `--email` — email
reminders are server-side and do not care about sync.

Tasks are day-level by design: the Tasks API discards the time component of a due date, and there
is no reminder field at all. So the assistant picks the place without asking you: a nudge at a specific
minute is an event, something that only has to happen that day is a task, and work without a date goes
on `memory/todo.md`.

## Time zones

Pass `--tz Europe/Berlin`, or set `ASSISTANT_TZ`. With neither, the machine's local zone is used
and Google falls back to your calendar's own default.

## Writing your own tap

Copy the shape, not the code. A tap is a stdlib script that reads an external source, builds one line
per item with `_outside.line()`, hands the list to `_outside.quarantine()` and records where it left
off. Put its command in `memory/.sleep-sources` so the nightly run calls it. It never writes to
`inbox/`, `domains/` or `people/` (`memory/rules/input-safety.md`, "Adding a tap").
