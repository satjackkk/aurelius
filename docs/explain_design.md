# Aurelius explain-back: design

Agreed in the December 2026 grilling session. This is the reference for the `explain-back` skill; `CLAUDE.md` holds only the rules Aurelius needs during a run. The multiple-choice quiz is in `quiz_design.md`.

## Idea

Claude asks me to explain a concept, and keeps asking until I've explained it fully (the Feynman technique). The MCQ quiz checks that I can recognise and use an idea; this checks that I can produce it unprompted.

- **A chat skill in Claude Code**, not part of the Obsidian plugin: judging an explanation needs Claude on every turn, and the plugin has no AI.
- **Checklists and results are plain files** (the quiz bank and the answer log), so an app that calls the Claude API could replace the chat later and reuse both.
- **I start every session.** Only weeks with a published quiz bank that has checklists.

## Starting

| I type | Scope |
|---|---|
| `explain COMP2022` | every published week of the course |
| `explain COMP2022 w12` | that week only |
| `explain decidability` | that concept |

Only a message that starts with "explain" starts a session. It never starts the notes pipeline.

## What gets asked

- Topics are the quiz bank's **concepts**, with the same ids, slides and weak flags.
- About **5 concepts** a session. "Keep going" gives more; "stop" ends it.
- Order: (1) weak and never explained, (2) last MCQ was wrong or last explain-back needed teaching, (3) never explained, (4) explained longest ago. Within a group, weeks take turns. Once scheduling (FSRS) is built, due concepts come first.
- **Tutorial problems** only when I ask for them, as a real problem stated in full.

## How it sounds

- A friendly, curious person who doesn't let a vague answer slide.
- Questions are specific and stand alone: "What does it actually mean for a problem to be decidable?" They never mention slides, weeks, tutorials, checklists or points.
- Follow-ups ask for an example, a mini case or a contrast. Never multiple choice, never a question that contains its own answer.
- I may be dictating: filler and speech-to-text errors never count against me.

## The bar: a checklist per concept

Written ahead of time by `build-quiz` from the slides and stored in `quiz_bank.json` (v0.3), so every session uses the same bar: 2–5 must-have points with citations, which of them are conditions of a formal definition, and 1–2 likely misconceptions.

An explanation **passes** when it covers every point and leaves no wrong claim standing. Ideas count, not wording, except that every condition of a formal definition must be there.

## A concept, step by step

1. Opening question, my explanation.
2. Something missing or wrong: **up to 3 follow-ups**, one at a time, wrong claims first. Points I cover add up across answers.
3. Still short, or I say "teach me": Claude **teaches** the missing points from the slides, then I explain the whole concept **again from scratch**. If that falls short, it teaches that gap and asks again, until I pass or say stop.
4. The result is logged as soon as the concept is finished. A concept I stop partway through isn't logged.

Teaching and corrections use only the slide text. Citations appear only in the end-of-session summary, next to the points I missed.

## Results

One `type: "explain"` line per finished concept in `<vault root>\Aurelius\log\answers.jsonl`, next to the plugin's `answer` lines. Append only, and only through `log_explain.py`.

| Outcome | FSRS rating |
|---|---|
| Passed on the opening explanation | easy |
| Passed after 1 follow-up | good |
| Passed after 2–3 follow-ups | hard |
| Needed teaching | again |

The line keeps the points I missed (with their text, so later checklist changes don't matter), wrong claims and my final explanation, not every attempt. FSRS will read both line types for each concept, and a quiz refresh can aim at the missed points.

## Build order

1. This doc and the `CLAUDE.md` rules.
2. Quiz bank v0.3: checklists in the schema, validator and `build-quiz`; the plugin accepts v0.3; COMP2022 w12 back-filled without touching its questions.
3. The `explain-back` skill, then a real session on COMP2022 w12.
