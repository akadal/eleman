# Claude Code hooks (optional)

Hooks that turn written rules into mechanics, for owners who run the memory under Claude Code. Other
harnesses keep the prose rules; nothing here is required.

- **Session start** (AGENTS.md §0.3): `memory/tools/session-start.sh` runs by itself when a session opens,
  and what it prints is in the context before your first message. After a compaction only the reply rules
  come back: in the reference deployment they were the first thing a long session forgot.
- **Session capture** (`memory/tools/session-capture.py`, off until the owner says yes) needs no hook of
  its own: the session start above copies what was said in earlier sessions of this repository.
- `autoMemoryEnabled: false` is not a hook but belongs here: Claude Code keeps notes of its own outside the
  repository, and with them switched off there is one memory, the one you can read.
- `read-path-guard.py` (PreToolUse on `Read`): a read of a non-existent path inside `memory/` is
  sent back with the file the model most likely meant, or the nearest existing directory.
- `abstention-guard.py` (Stop): a short "that isn't in my memory" answer given without any search
  in the turn is sent back once with a reminder to search first. If your memory abstains in
  another language, set `ASSISTANT_ABSTAIN_PATTERN` to a regex for your phrase.

The two guards are stdlib Python, exit silently on any error, and never block a session twice in a row.
On a 50-question benchmark they never cost a correct answer; for a weak model they cut early
abstentions by more than half.

## Enable

Add to `.claude/settings.json` in the repository root (use `python` instead of `python3` on
Windows, where `python3` is often a Microsoft Store stub):

```json
{
  "autoMemoryEnabled": false,
  "hooks": {
    "SessionStart": [
      {"matcher": "startup|resume|clear", "hooks": [{"type": "command", "timeout": 60,
        "command": "sh \"$CLAUDE_PROJECT_DIR/memory/tools/session-start.sh\""}]},
      {"matcher": "compact", "hooks": [{"type": "command", "timeout": 10,
        "command": "cat \"$CLAUDE_PROJECT_DIR/memory/rules/reply.md\""}]}
    ],
    "PreToolUse": [
      {"matcher": "Read", "hooks": [{"type": "command", "timeout": 10,
        "command": "python3 \"$CLAUDE_PROJECT_DIR/memory/tools/integrations/claude-code/read-path-guard.py\""}]}
    ],
    "Stop": [
      {"hooks": [{"type": "command", "timeout": 10,
        "command": "python3 \"$CLAUDE_PROJECT_DIR/memory/tools/integrations/claude-code/abstention-guard.py\""}]}
    ]
  }
}
```

Each Read then costs one short Python start (about 0.3 s on Windows).
