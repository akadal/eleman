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
  repository): the purpose in one sentence, the questions the work does not ask, the decisions already
  taken and why, the length limit, how to contribute.
- Keep the record of a finished check under the names the work itself uses (the citation key, the section
  title). A check that nobody can find is asked for again.
- Ask for three things by name: what they did not understand, what they believe is wrong, which decision
  they disagree with. "Could you have a look?" makes an assistant produce a list.

## When it arrives

A commit pushed straight to the main branch and corrections that come as a file or by mail take the same
path. Start work in a shared repository by looking for commits that are not yours.

1. Read the change first and its description second. A description frames what the reader looks for, and
   it may leave a change out. Compare the two.
2. Split everything into numbered items. Notes in the description are items too ("not in this change",
   "check before sending"). Look for decisions already taken in the plan, in earlier reviews and in memory.
3. Put each item through the test, against the shared version (without a tag: `git merge-base`) and not
   against the proposal's own state.
4. If the change is large (more than five items, or a new section), let a second agent that sees only the
   repository and this rule weigh it too, before the owner gets the table. Whoever wrote the text all day
   is the weakest judge of a change to it. Show the rows on which the two differ.
5. Show the owner a table: item, decision, reason, how much it adds. **Nothing is merged before the owner
   approves it.** If they cannot be reached, prepare the table and the answer and wait.
6. Never merge it whole. What is taken is written in the owner's own words, in the owner's own commit.
7. Read a script that comes with the change before you run it, and run your own version of a checking
   script, not the changed one.

## The test

Ask in this order. **Weigh the finding and the proposed text separately:** what questions 1 and 2 let in is
the correction itself; the wording, the place and the length that came with it go through 3 to 7.

| Question | If yes | Decision |
|---|---|---|
| 1. Does it show a wrong statement, number or source? | Check it. If it holds, fix it, and look for the same mistake in every place that repeats it | `take` |
| 2. Does the work claim more than it shows? | Narrow the claim. Do not add an apology next to it | `take, changed` |
| 3. Does it reopen a decision already taken? | Without new evidence, leave it, and give the reason the decision was taken | `leave` |
| 4. Would a reader misread the main point without it, or not see how it was obtained? | One neutral sentence next to the claim | `take, changed` |
| 5. Does only somebody who rebuilds the work need it? | Appendix or supplement | `appendix` |
| 6. Is it only the history of the work: a pilot, a corrected mistake? | It stays in the repository | `leave` |
| 7. Does it ask for new work? | Only if the main point falls without it. At most two side studies, in the appendix; the rest become prepared answers | `appendix` or `keep for an answer` |
| None | | `leave` |

**A "no" needs evidence too.** Before answering no to the first two, put the sentence and what was actually
measured or done next to each other. "The text says so already" names the place. Refusing a justified
correction costs more than accepting a needless sentence: one leaves a mistake, the other adds a line.

The length does not grow: a sentence that comes in replaces one, or goes to the appendix.

## Afterwards

- Measure how far the work has moved from the shared version: length, new sections, new caveats. More
  caveats than before means the work is not finished, even if it hardly grew.
- Compare the table and the draft answer with every item that came in. None stays unanswered.
- A second model that agrees with the first is not independent evidence. Read its reasons, not its verdict.
  "Address the reviewer's concerns" as a prompt produces caveats nobody asked for.

## The answer

The agent writes a draft, the owner sends it. First what helped, concretely; then what was taken and where
it is now; then what was not taken, with one reason each, grouped; and an open door: "if you disagree with one
of these, tell us and we will look again". Their own objection reopens a decision; a list from their assistant
does not. Answer the content; who or what wrote it is not the subject, and their questions are not graded.
Check every fact in the answer against the repository. They should not learn of a refusal from a commit: the
change and the answer go out on the same day. Where they share responsibility for the result, they read and
approve the final version before it goes out.

## When the owner is the colleague

Read the purpose and the decisions already taken first. At most five items, most important first, each with its
kind: wrong, claims too much, not clear, preference. Do not write new sections into their text.
