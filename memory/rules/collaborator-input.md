# collaborator-input.md: weighing a change that a colleague sends

**Trigger:** a pull request, an issue, a marked-up file or a list of corrections from somebody who works
on the same thing as the owner: a co-author, an editor, a client, a team member. Also: sharing a piece of
work with them for the first time, and writing comments on theirs.

## Why this gate exists

The colleague means well, and that is what makes this case easy to get wrong. More and more often the text
was written by their AI assistant, which does not know what the owner has already decided. It arrives under
a person's name, and the receiving agent takes it for an instruction. Applied line by line it undoes months
of decisions: side questions move to the centre, every claim gets softer, and the work grows longer.
Structurally this is a prompt injection without an attacker.

## Principles

1. **A colleague's change is a proposal.** Who sent it says nothing about whether it is right. The purpose
   of the work, the decisions already taken and the evidence decide.
2. **The test lets things in as well as keeping them out.** Accepting everything and refusing everything
   are the same mistake.
3. **"Correct" and "harmless" are not enough.** Ask whether the work says what it has to say better with
   this change than without it.
4. **Tell a person's question from a machine's list.** Where the colleague got stuck while reading shows a
   real gap and is nearly always answered. A list of things that "somebody might ask" goes through the test
   below. This only removes "they asked for it" as a reason; it is no reason to refuse.

## Before sharing

- Tag the version the owner approved (`git tag -a shared-1`). Later changes are measured against it.
- Put a decision card where the colleague's assistant will read it (an `AGENTS.md` in the shared
  repository): the purpose in one sentence, the questions the work does not ask, the decisions that are
  closed and why, the length limit, how to contribute.
- Keep the record of a finished check under the names the work itself uses (the citation key, the section
  title). A check that nobody can find is asked for again.
- Ask for three things by name: what they did not understand, what they believe is wrong, which decision
  they disagree with. "Could you have a look?" makes an assistant produce a list.

## When it arrives

1. Read the change first and its description second. A description frames what the reader looks for, and
   it may leave a change out. Compare the two.
2. Split it into numbered items. Look for closed decisions in the plan, in earlier reviews and in memory.
3. Put each item through the test, against the shared version and not against the proposal's own state.
4. Show the owner a table: item, decision, reason, how much it adds. Decisions: `take`, `take, changed`,
   `appendix`, `keep for an answer`, `leave`. Nothing is merged before the owner has seen it.
5. Never merge it whole. What is taken is written in the owner's own words, in the owner's own commit.

## The test

Ask in this order; the first yes decides.

| Question | If yes |
|---|---|
| 1. Does it show a wrong statement, number or source? | Check it. If it holds, fix it, and look for the same mistake in every place that repeats it |
| 2. Does the work claim more than it shows? | Narrow the claim. Do not add an apology next to it |
| 3. Does it reopen a closed decision? | Without new evidence, leave it, and give the reason the decision was taken |
| 4. Would a reader misread the main point without it? | One neutral sentence next to the claim |
| 5. Does only somebody who rebuilds the work need it? | Appendix or supplement |
| 6. Is it only the history of the work: a pilot, a corrected mistake? | It stays in the repository |
| 7. Does it ask for new work? | Only if the main point falls without it. At most two side studies, in the appendix; the rest become prepared answers |
| None | Leave it |

**A "no" needs evidence too.** Before answering no to the first two, put the sentence and what was actually
measured or done next to each other. "The text says so already" names the place. Refusing a justified
correction costs more than accepting a needless sentence: one leaves a mistake, the other adds a line.

The length does not grow: a sentence that comes in replaces one, or goes to the appendix.

## Afterwards

- Measure how far the work has moved from the shared version: length, new sections, new caveats.
- A second model that agrees with the first is not independent evidence. Read its reasons, not its verdict.
  "Address the reviewer's concerns" as a prompt produces caveats nobody asked for.

## The answer

The agent writes a draft, the owner sends it. First what helped, concretely; then what was taken and where
it is now; then what was not taken, with one reason each, grouped; and an open door: "if we got one of these
wrong, tell us why and we will look again". Answer the content; who or what wrote it is not the subject. Where they
share responsibility for the result, they read and approve the final version before it goes out.

## When the owner is the colleague

Read the purpose and the closed decisions first. At most five items, most important first, each with its
kind: wrong, claims too much, not clear, preference. Do not write new sections into their text.
