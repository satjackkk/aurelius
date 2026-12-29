# Aurelius quiz: design

Agreed in the 2026-12-16 grilling session. This is the reference for building the quiz; `CLAUDE.md` holds only the rules Aurelius needs during a run.

## Idea

Adaptive MCQ quizzes with spaced repetition, inside Obsidian.

- **Claude writes the questions** (the `build-quiz` skill), once per published week, plus a refresh when I ask.
- **An Obsidian plugin (`aurelius-quiz`) grades, schedules and picks questions** in code. No AI, no tokens, deterministic.
- **Nothing runs on a timer.** Spacing works because the review page shows what's due when I open it.

## Scope

- Only weeks Aurelius has published. Older hand-made notes can be quizzed after a run through Aurelius.
- PC only for v1; the plugin is built so it could run on mobile later (vault sync is deferred).
- Single-answer MCQ, 4 options. Text and code only; no images in questions.

## What questions test (revised 2026-12-16)

Questions test **understanding of the topic and problem-solving**, the way an exam does. They never test memory of my notes, a slide's wording or a term's name. (v0.1 built questions from my study page and audit, and they turned into "what's wrong with this note" and "which statement is on the slide". Dropped.)

- **Content comes only from the slide text** (`data\<COURSE>\w<NN>\slides_index\slides_text.txt`, extracted once by the audit) **and tutorial questions.** No outside facts in answer keys.
- **My notes and audit only steer:** a concept is **weak** when the audit flagged my notes on it (incorrect, imprecise, unfinished, or a gap). Weak concepts get more versions and shorter intervals, and my misconceptions can become wrong options, written as claims about the subject. A question never mentions notes.
- Every version has a **skill**:

| Skill | Asks | Example |
|---|---|---|
| understand | why something works, or what breaks without it | Why can one `Button` class run any command unchanged? |
| apply | use an idea on a new case | Is `Source_M ∈ L_Diag` for a TM that accepts every input? Which pattern fits? |
| solve | several steps: calculate, trace, build or check an argument | `root.size()` of a given tree; text after two undos; which reduction proves L_X undecidable |
| debug | find the flaw in a worked solution or proof (not my notes) | This "proof" that L_Halt is decidable fails at which step? |

- **Levels are difficulty, not type:** easy = one step, medium = a new scenario, hard = several steps.
- **At least half of each bank is solve or debug.** The validator rejects stems that ask for a term, a slide's statement, or mention notes.
- **Code answers are executed:** a Python code question stores the code; the validator runs it and checks the output, so trace answers are never trusted from Claude.

## Concepts and versions

- **Memory is tracked per concept**, not per question. A concept is one idea from the slides (anchored to a slide range, e.g. `p.29–35`) or one tutorial problem. It links to the nearest study page heading for "Source".
- **Coverage:** every teachable slide belongs to a concept; admin, title and outline slides are listed as skipped with a reason.
- Every concept also has a checklist (bank v0.3) for the explain-back mode: see `explain_design.md`.
- Concept ids: `<COURSE>_w<NN>_cNN`, stable for life. Dropped concepts are retired, never reused.
- **Versions:** 3 to start (easy, medium, hard). **Weak** concepts get 4 (2 easy, medium, hard). Refresh adds more only where needed.
- **Distractors:** plausible (common misconceptions, near misses, my own past misconceptions). Never "all/none of the above".
- Every option carries a one-line explanation (why it's right or wrong), shown after answering.
- **Citations:** the slides (`p.15`, `4A p.12`) or tutorial (`T12 Q3`), plus the study page link.

## Answering

- Pick an option, then a confidence: **guess / unsure / sure**.
- The "why" box is optional; it opens by itself (still skippable) after a wrong answer or a guess.
- Grading is code against the answer key. Options are shuffled on every showing.
- **Flag question:** a wrong or ambiguous version is pulled, the answer doesn't count, and the next refresh fixes flagged versions first.
- **Undo last answer:** until moving on. Writes a `void` line; the log is never edited.

## Scheduling (FSRS)

| Answer | FSRS rating |
|---|---|
| Wrong | Again |
| Right, guess | Hard |
| Right, unsure | Good |
| Right, sure | Easy |

- Target: long-term retention (~90%). **Exam mode** (later): an exam date per course caps intervals so nothing falls due after it.
- **Difficulty:** each concept has a current level. Wrong → one level down next time; two "sure" correct answers in a row → one level up. Within a level, the least-seen version.
- **Relearning:** a missed concept returns in the same session, as a different version, after at least 5 other questions, and must be answered right once before the session ends. FSRS still records the first answer as Again.
- **Confident misses** (wrong + sure) go to the top of the session summary and the front of the next refresh.
- **Daily load:** 7 new concepts per course per day, no cap on reviews. Both are plugin settings.
- **Practise now** (ignores due dates): every answer is logged, but only wrong answers change the schedule.

## Vault layout

Under the vault root for the current mode (`Obsidian Vault\Test\` in test mode):

```
<COURSE>\
├── review.md                 the course's review page (an aurelius-review code block)
├── quiz_bank\w12.json        one bank per week; JSON so Obsidian hides it (no spoilers)
└── w12_<topic>.md            study page, ending with a "Quiz this week" block
Aurelius\
└── log\answers.jsonl         every answer, all courses; append only
```

- One review page per course, created the first time a week of that course is published. A global page is just a note with `course: all`.
- `review.md` has a course and week filter and two modes: **Due only** and **Practise now**.
- The "Quiz this week" block on a study page opens the course's review page filtered to that week.
- **The log is the source of truth.** Scheduling state is derived from it and can always be rebuilt.
- Test and live logs are separate; going live starts a fresh log.

## Pipeline

**Build (after publish).** Publishing a week also builds its bank, in the same run. Inputs, for token economy: `slides_text.txt` (already extracted, ~3–4k tokens), the tutorial text, the audit's findings list (for weak marking only) and the study page's headings (for links). Never the PDFs.

**Rebuild.** Questions depend on the slides, not my notes:
- **republish after a notes fix:** only the weak flags and links are updated; no new questions, almost no tokens;
- **slides changed** (new deck): changed slides' concepts get new versions under the **same concept id** and their level resets to medium; new slides get new concepts; removed slides retire theirs.

The run report adds `quiz bank: N kept, N updated, N new, N retired`.

**Validate.** `validate_bank.py` must pass before a bank is copied to the vault.

**Refresh.** "Refresh COMP2022 quizzes" (or one week). `refresh_summary.py` reads the log and the bank and prints a short report of flagged concepts: confident misses, missed 2+ times, all versions seen, or flagged versions. Claude reads only that report and those concepts, then adds versions aimed at the misunderstanding in my "why" text. Existing versions are kept.

## Tutorials

- Optional `tutorials\` folder in the week's input folder, holding tutorial sheets (with solutions if I have them).
- A tutorial goes in the week of the **lecture it practises**, not the week it was held.
- Answer keys come from the solutions. Without solutions Claude works them out; those versions are marked `agent_solved` and show a badge.
- Open problems become MCQs about their key steps ("which reduction works", "what's the next step", "what's wrong with this attempt"). They're concepts with `source: tutorial`, cite `T12 Q3`, start at medium/hard, are all solve or debug, and link to the lecture concept they test.
- Quiz only: tutorials never change the study page.
- **A tutorial added after the bank exists:** running the week ("COMP2022 w12") only adds tutorial concepts. No re-audit, no republish. Tutorial text is extracted once into `data\<COURSE>\w<NN>\tutorials\`.
- **No watcher.** A new tutorial is noticed by (b) a notice on the course's review page with a "copy request" button, and (c) a mention at the start of any Aurelius run, without processing that week.

## Plugin

- Source in this repo at `obsidian_plugin\` (id `aurelius-quiz`), committed; no personal data in it.
- A build script copies the built plugin into the vault's `.obsidian\plugins\aurelius-quiz\`. I turn on community plugins myself.
- The `Test\` folder is inside the real vault, so the plugin is installed vault-wide; in test mode it only reads and writes under `Test\`.
- Entry points: the `aurelius-review` code block, a ribbon icon and a command ("Aurelius: start review").
- Desktop-only file access (Node `fs`) is used only to look for new tutorials in `aurelius_access`, read only.

## Build order

1. Bank format, `build-quiz` and `validate_bank.py`; test on COMP2022 w12 and SOFT2201 w04.
2. Plugin: run a quiz, write the log. Until step 3, each concept asks its least-answered version (ties: longest ago, then medium, easy, hard).
3. FSRS, review pages, difficulty, practise mode, flag and undo.
4. Refresh loop (`refresh_summary.py`), tutorial notice.
5. Weak-spots dashboard, exam mode.

Each step is committed separately.
