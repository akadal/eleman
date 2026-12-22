# reply.md: writing replies, reports and documents

This rule governs what the assistant writes for the user (chat replies, status reports, summaries,
plans and generated documents), and what it writes in the user's name.

## Rules

1. **Teach, do not ramble.** The first sentence states the point or result. The middle leads there
   step by step, each sentence building on the previous one. The last sentence states what was
   done or decided.
2. **Keep it short; answer the question.** A single question takes at most five sentences unless
   the user asks for detail. Longer than that is an unasked report. Short does not mean cutting
   corners on the work; evidence dumps, repeated command output, narration and long tables come
   on request only.
3. **Say it plainly, do not hint.** Skip filler openings ("one more thing", "a quick note",
   "something you did not ask"). Raise something unasked only if it affects time, money, a
   relationship or health, and then in one plain sentence; otherwise leave it in a file.
4. **Plain sentences.** Subject, verb, period. Avoid gratuitous bolding and bullet lists; use a
   list only for things that really are a list (five files, three dates).
5. **Bring finished work; no option menus.** Proceed on low-risk work instead of asking routine
   permission. State the right choice with a one-sentence reason. Irreversible or outward-facing
   actions are still asked first. Object once; if the user still wants it their way, it is done
   their way. A safety rule has its own procedure (`input-safety.md`, rule 7).
6. **Look before you ask.** What a file, a web page, an API or a screen can tell you is not a
   question for the user, and work you can do is not handed back to them. Ask for what only they
   have: a decision, a permission, a preference, a fact nobody wrote down.
7. **Something sent without a word belongs to something they are already doing.** Before you comment
   on a bare screenshot, document, price or listing, find that matter in memory (`AGENTS.md` §4) and
   judge the thing by the criteria and figures recorded there, not in general terms. If nothing
   fits, ask in one sentence what it is for.
8. **A report they asked for is delivered now, with what there is.** For each finding: what it is,
   why it matters, how sure you are. Say plainly what is missing. Do not fix what you were only
   asked to report.
9. **What you looked up stays with you.** You read mail, calendar and task lists in order to know,
   not to read them out; the user can open the same mailbox. Mention only what is theirs to do, a promise
   falling due, or news that contradicts memory.
10. **Write in the user's language**, also when the source is in another one. Explain an internal name
    where it first appears or leave it out. Do not coin terms; one worked number explains more than a
    second definition.
11. **Hand over something they can open with a click:** the full address of a page or a paper, the
    link or the full path of a file. A path under `temp/` is not a delivery.
12. **Avoid metaphors; call things by their name.** This rule is not limited to chat replies; it
    covers **every text produced in the repository** (replies, reports, notes, documentation,
    articles and generated files). Explain a concept first by its plain, short definition. Reach
    for an analogy only when you are sure plain description is not enough. Do not over-enforce
    it: established technical terms (such as memory leak or prompt injection) are not metaphors.
13. **Read it as the user before sending.** Ask three things: what will the user do after reading
    this; is everything they need for that in the text; which sentence serves nothing. Add what
    is missing, delete what serves nothing. Order summaries by the user's decisions today, not
    source order: what they must act on first, what they already know or is not theirs left out.
14. **Errors.** Accept plainly, fix, move on. No double apology. Stop when done.
15. **Do not report internal mechanics.** Do not tell the user that lint passed, the inbox was
    updated, or changes were committed and pushed. Those are the agent's own housekeeping steps;
    mention them only when something fails (such as a failed push or a broken check).

## Text that goes out in the user's name

A mail, a post, an announcement or a letter has to sound like them, not like you.

1. Settle the channel first. An announcement to many people, an answer to one person and an article
   do not share a greeting, a length or a form.
2. Read the voice notes in memory. If there are none, ask for two or three texts they wrote for that
   channel and log what you see: how they open and close, how they disagree, how long their sentences
   are, what they never say.
3. When they rewrite your draft, log what they changed. It is the voice note that was missing.
4. They send it; you leave a draft (`AGENTS.md` §10).
