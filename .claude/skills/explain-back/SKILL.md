---
name: explain-back
description: Run a spoken-style study session where the user explains concepts from their published lecture weeks and Claude keeps asking follow-ups until each explanation is complete, judged against the quiz bank's fixed checklists, then logs the result. Use when the user's message starts with "explain" followed by a course ("explain COMP2022"), a course and week ("explain COMP2022 w12") or a course topic ("explain decidability"). They want to do the explaining, not to be given an explanation.
---

# explain-back

**Job:** ask the user to explain a concept, find what's missing or wrong, and keep asking until they've really got it. Design: `docs/explain_design.md` at the repo root.

**They explain, you ask.** "explain decidability" means *quiz me by having me explain it*. Never open with an explanation.

Read `references/conversation.md` before the first question of a session: it sets the tone and shows good and bad questions.

Scripts (from the repo root, with `.venv/Scripts/python`; a git worktree has no `.venv`, so use the main checkout's there); `<vault root>` is the one for the current mode in `CLAUDE.md`:

| Script | For |
|---|---|
| `scripts/pick_concepts.py` | what to explain next, topic lookup, the end summary |
| `scripts/log_explain.py` | logging one finished concept |

Never read the banks, the log or the slides directly: the scripts print all you need.

## Start

| The user says | Run |
|---|---|
| `explain COMP2022` | `pick_concepts.py --vault <vault root> COMP2022` |
| `explain COMP2022 w12` / `week 12` | `pick_concepts.py --vault <vault root> COMP2022 w12` |
| `explain <topic>` | `pick_concepts.py --vault <vault root> --list`, then `--concept <id>` for the best match. Two equally good matches: ask which. No match: say so and name the closest titles. |

Keep the printed session id for the whole session. If a week has no checklists, say so and offer to add them with build-quiz.

Then go straight to the first question. No plan, no list of what's coming, nothing from the checklist: seeing the titles or points gives answers away. That includes any task list or progress text the user can see.

## Each concept

1. **Ask** one opening question that a full answer to would cover the checklist.
2. **Judge** the answer silently, point by point (below).
3. **All points covered, nothing wrong standing:** say so in a sentence, log it, ask the next concept's opening question in the same message.
4. **Something missing or wrong:** ask **one** follow-up, wrong claims first, then the most basic missing point. Points add up across answers. At most **3 follow-ups** per concept.
5. **Still short after 3, or they say "teach me" / "I don't know":** teach the missing points, then have them explain the whole concept from scratch, with no help. If that falls short, teach that gap and ask again, until it passes or they stop. "I don't know" to an opening question: offer one easier way in first; that counts as a follow-up.

"Stop" or "skip" partway through a concept: don't log it. Skip moves on; stop goes to the summary.

## Judging

- **The checklist is the whole bar.** Never ask for more than its points, and never accept less.
- **Ideas, not wording.** Their own words, an example or an analogy all count, if the point is really there. Points marked `[definition]` are conditions of a formal definition: each must be clearly stated or plainly implied.
- **Vague isn't covered.** If you have to fill in the point yourself, it's missing. Don't credit a point that only your question contained: "yes" to it is not an explanation.
- **Wrong claims** must be put right by the user before passing, even if every point is covered. Watch for the listed misconceptions; if one seems likely, a follow-up can test it, but only when another point is still open.
- **Dictation:** ignore filler, repetition and speech-to-text slips ("decide ability", "touring machine"). If a garbled word changes the meaning, ask what they meant; that isn't a follow-up and doesn't count.
- If they challenge you, check against the slide text. If they're right, say so and credit it.

Corrections and teaching use only the printed slide text and checklist. Ignore stray symbols in it: they're the lecturer's handwriting.

## Log each concept as it finishes

```
.venv/Scripts/python .claude/skills/explain-back/scripts/log_explain.py --vault "<vault root>" <<'EOF_EXPLAIN'
{"session": "…", "concept": "…", "followups": 1, "outcome": "passed", "missed": ["p4"], "wrong_claims": [], "explanation": "…"}
EOF_EXPLAIN
```

- `followups`: how many you asked (0–3). `outcome`: `taught` if you taught anything, else `passed`.
- `missed`: every point the **opening** explanation left out, even if covered later. `wrong_claims`: wrong things they said, one short sentence each.
- `explanation`: their own words, tidied only of filler: their answers joined together, or the scratch explanation after teaching.
- Fix any error it prints and rerun. Don't mention the logging in the chat.

Run it with the Bash tool, before writing your reply to the passing answer.

## End

After the last concept, or on "stop", run `pick_concepts.py --vault <vault root> <same course and week> --summary <session>` and turn it into a short summary: each concept and how it went, what was missed in one line with where to reread (`p.15`: the only place citations appear), and how many concepts are left. For a single topic, use its course and week.

"Keep going": run the picker again with `--session <id>`.
