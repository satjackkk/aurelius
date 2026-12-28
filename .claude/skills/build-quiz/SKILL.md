---
name: build-quiz
description: Build or update one lecture week's multiple-choice quiz bank (quiz_bank.json) from the lecture's slide text and tutorial questions, for the Aurelius quiz plugin's spaced-repetition reviews. Questions test understanding and problem-solving, never memory of notes or slide wording. Use when the user asks to build, update or refresh a week's quiz, add a tutorial to a quiz, or after a study page is published.
---

# build-quiz (v0.3)

**Job:** turn one week's slides and tutorials into concepts, each with several MCQ versions and an explain-back checklist, in `quiz_bank.json`. The Obsidian plugin grades, schedules and picks; you only write questions. Design: `docs/quiz_design.md` and `docs/explain_design.md` at the repo root.

**What a good question is:** the kind an exam asks. It makes the user *use* the idea: explain why it works, apply it to a new case, calculate or trace a result, or find the flaw in a worked solution. **Never** ask for a term or name, what a slide says, which statement is "correct per the slides", or anything about the user's notes. A definition is only ever tested by applying it.

**Token economy:** read only what `bank_status.py` prints. Never reread PDFs: the audit already extracted the slide text.

**Out of scope:** transcribing, auditing, the study page, publishing (the agent's publish step copies the bank to the vault), the answer log.

## Files

```
<COURSE>/w<NN>/                         ← the lecture folder
├── slides_index/slides_text.txt        ← input: slide text by slide number (one deck; or slides_index/4a/, 4b/)
├── tutorials/<name>.txt                ← input: extracted tutorial text (extract_tutorial.py)
├── audit.json / audit_vN.json          ← input: which ideas the user got wrong (weak flags only)
├── <COURSE>_w<NN>.md                   ← input: study page headings (links only)
├── quiz_bank.json                      ← this skill's output
└── quiz_bank_prev.json                 ← the previous bank, saved before every change
```

Schema: `references/bank_schema.md` (v0.3). Read it before the first write of a session.
Scripts (from the repo root, with `.venv\Scripts\python`): `scripts/bank_status.py`, `scripts/extract_tutorial.py`, `scripts/validate_bank.py`.

## Step 0: what needs work

```
python scripts/bank_status.py <lecture folder> --tutorials <input week folder>/tutorials --text
```
It prints the slides not yet in a concept (all of them on a first build), concepts whose slides changed, concepts without a checklist, audit items not yet placed, new tutorials, and the study page headings.

| Situation | What you do |
|---|---|
| Bank is v0.2 ("add checklists to SOFT2201 w04") | Write the missing checklists (Step 2b) and set `schema_version` to `0.3`. Touch no version. |
| No bank, or a v0.1 bank | First build: every slide is new. Save any old bank as `quiz_bank_prev.json` only if its ids must carry on. |
| Slides not in any concept | Write concepts for them, or add them to `skipped_slides` with a reason (title, outline, admin, "questions?" slides). |
| A concept's slides changed | Compare: wording only → clear its `slides_hash` and refill. Meaning changed → retire its versions, write new ones (same concept id, new version ids), rewrite its checklist, set `level_reset` to today. |
| Only audit items to place (a republish after a notes fix) | Add them to the right concepts' `findings`/`gaps`, set `weak`, and add versions if a newly weak concept needs 2 easy. No other changes. |
| Tutorial new/changed | Extract it (Step 3), then write tutorial concepts. |

If the bank exists, copy it to `quiz_bank_prev.json` before changing anything. **A version that appears in the answer log is frozen:** to fix it, set its `status` to `retired` and add a corrected copy with the next version number. Unanswered versions may be edited in place.

## Step 1: concepts

A concept is one idea the slides teach that can be tested by using it: a definition in action, a mechanism, a proof technique, a pattern's structure and trade-offs, an algorithm. Usually a run of 2–6 slides.

- **Content comes only from the slide text** (and tutorials). No facts from your own knowledge in answer keys. Distractors may be common misconceptions.
- Give each concept its `slides` (numbers) and `deck`, and a `link` to the nearest study page heading (from the printed list), or `null`.
- **Weak flags:** list in `findings`/`gaps` every audit item about the concept's idea; set `weak: true` for those. Every audit item must be placed. The audit tells you *where the user is shaky*: aim more and harder versions there, and use the misconception as a wrong option, phrased as a claim about the subject. Never quote or mention the user's notes.
- New concept ids continue after the highest existing number.

## Step 2: versions

Per concept: **3 versions (easy, medium, hard); weak concepts 4 (2 easy, medium, hard).** Each version has a **skill**:

| Skill | Asks |
|---|---|
| understand | why it works, what breaks without it, what a change would do |
| apply | use the idea on a new case: is this string in L, which pattern fits, which class changes |
| solve | several steps: calculate, trace code, run an undo sequence, build or complete an argument |
| debug | the flaw in a worked solution, proof or design (yours, not the user's notes) |

- **Every version stands alone, like an exam question.** The user sees one version at a time, in random order, maybe weeks after the lecture. Put in `context` everything an exam paper would give: definitions of named languages and machines (`L_Diag = {Source_M | M is a TM that does not accept Source_M}`), the classes and methods in the scenario, the setup of a case study (what a Django migration and `database_backwards()` are). Don't define core course terms (decider, recogniser, Receiver, Composite): knowing those is what's tested. Never refer to another question ("continuing", "the same app") or to the slides' own example ("the second proof", "the naive design", "the rule of thumb"). The validator checks that every language, call and CamelCase class in a stem is defined in `context` or `code`.
- **Levels are difficulty:** easy = one step; medium = a new scenario; hard = several steps.
- **At least half of the bank's versions are solve or debug.** Prefer new examples over the slides' own: new class names, new strings, new trees.
- **Executed answers:** whenever the answer is a program's output or a calculation Python can do, set `code.run: true` (shown code) or `verify` (hidden code that prints the answer), and give every option an `output`. The validator runs it; only the correct option may match. Keep code short and runnable on its own (define any classes it uses).
- 4 options, 1 correct. **Every wrong option is one a student who half-understands might pick**: a common mix-up, an off-by-one, the right step with the wrong reason, the right idea applied to the wrong part, a reversed direction. No throwaways ("drawn on paper", "a different alphabet", "alphabetically anyway"): a throwaway turns the question into a two-way guess. Similar length and grammar to the correct one.
- One question per stem: not "what does X need, and what's wrong with that?" unless every option answers both parts.
- No "all/none of the above", no "both A and B".
- Every option gets a one-sentence `why`: why it's right, or exactly what's wrong.
- Versions of one concept come at it from different angles, not the same question reworded.
- `cite` the slides (`p.15`, `pp.29–30`, `4A p.12`).
- Plain, concrete wording (no-ai-slop): no filler, no "it is important to note".

## Step 2b: checklists

Each active concept gets a `checklist`: the bar explain-back holds a spoken explanation to. Write it from the concept's slides only.

- **2–5 points: what someone who truly understands this would have to say.** The core idea, how or why it works, and what it rules out. Leave out examples, history and side remarks. If you'd accept an explanation without it, it isn't a point.
- **One idea per point**, as a plain full statement of the subject ("A decider halts on every input"), never a heading ("halting") or a reference to where it was taught.
- `definition_conditions`: the points that are conditions of a formal definition, where dropping one makes it a different thing. Usually empty for mechanisms and proofs.
- `misconceptions`: 1–2 wrong beliefs worth probing, stated as the student would believe them. For weak concepts, use the one behind the audit finding.
- Tutorial concepts: the points are the key steps and why each works, citing `T12 Q3`.
- If a slide has a slip, write the correct statement and cite a slide that supports it.

## Step 3: tutorials

```
python scripts/extract_tutorial.py <input week folder>/tutorials/<file>.pdf <lecture folder>
```
Read the `.txt` (and any page images it lists). Add the file to `tutorials` with its hash (`bank_lib.file_hash`) and `has_solutions`.

- One concept per tutorial question (or per part, if the parts test different ideas): `source: tutorial`, `tutorial: {id, question}`, `links` to the lecture concepts it practises, `slides: []`.
- Versions are all `solve` or `debug`, at least 1 medium and 1 hard: which approach works, the next step, the result, the flaw in an attempt.
- With solutions: the key comes from them. Without: work it out carefully and set `agent_solved: true`.
- A tutorial added after the bank exists changes nothing else.

## Step 4: hashes, validate, report

```
python scripts/bank_status.py <lecture folder> --fill-hashes
python scripts/validate_bank.py <lecture folder> [--prev <lecture folder>/quiz_bank_prev.json --log <vault root>/Aurelius/log/answers.jsonl]
```
Fix every error and rerun. Fix giveaway warnings.

Report in one or two lines: `quiz bank: N kept, N updated, N new, N retired` (concepts), checklists added, the skill mix (solve/debug share), weak and tutorial counts, any `agent_solved` versions. Don't paste questions.

## Refresh (not built yet)

"Refresh COMP2022 quizzes" will use `refresh_summary.py` on the plugin's answer log (build step 4 in the design). Until then, say it isn't built.
