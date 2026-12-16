---
name: build-quiz
description: Build or update one lecture week's multiple-choice quiz bank (quiz_bank.json) from its study page, latest audit and any tutorial sheets, for the Aurelius quiz plugin's spaced-repetition reviews. Only rebuilds the concepts whose page section changed. Use when the user asks to build, update or refresh a week's quiz, add a tutorial to a quiz, or after a study page is published.
---

# build-quiz (v0.1)

**Job:** turn one published week into concepts with several MCQ versions each, in `quiz_bank.json`. The Obsidian plugin grades, schedules and picks; you only write questions. Design: `docs/quiz_design.md` at the repo root.

**Token economy is part of the job.** Read only what `bank_status.py` says needs work. Never reread slide or notes PDFs: the study page and the audit already hold the checked content.

**Out of scope:** transcribing, auditing, the study page, publishing (the agent's publish step copies the bank to the vault), and the answer log.

## Files

```
<COURSE>/w<NN>/                    ← the lecture folder
├── <COURSE>_w<NN>.md              ← input: the study page (final-notes)
├── audit.json / audit_vN.json     ← input: the latest audit
├── tutorials/<name>.txt           ← extracted tutorial text (extract_tutorial.py)
├── quiz_bank.json                 ← this skill's output
└── quiz_bank_prev.json            ← the previous bank, saved before every change
```

Schema: `references/bank_schema.md` (v0.1). Read it before the first write of a session.
Scripts (run from the repo root with `.venv\Scripts\python`): `scripts/bank_status.py`, `scripts/extract_tutorial.py`, `scripts/validate_bank.py`.

## Step 0: what needs work

```
python scripts/bank_status.py <lecture folder> --tutorials <input week folder>/tutorials --text
```

| Status | What you do |
|---|---|
| No bank | First build: every section is `new`. |
| `unchanged` | Nothing. Don't open those concepts. |
| `new` | Write concepts for it, or add it to `skipped_sections` with a reason. |
| `changed` | Compare with its concepts. Wording only → update the concept's `section.hash`, keep the versions. Meaning changed → retire its versions, write new ones (new version ids, same concept id), set `level_reset` to today. Idea gone → retire the concept. |
| `skipped-changed` | Look again: write concepts, or refresh the skip's hash. |
| `gone` | Retire the concept (`status: retired`, id into `retired_ids`). |
| Tutorial `new`/`changed` | Extract it (below), then write tutorial concepts. Changed: retire the old tutorial versions that no longer match. |

If the bank exists, copy it to `quiz_bank_prev.json` before changing anything.

## Step 1: concepts

A concept is one testable idea: a definition, a distinction, a mechanism, a proof step, a pattern's structure. A section gives 0–3 concepts.

- Take content only from the page: the user's notes, the audit corrections ("Correct per source"), the "From the slides" gap boxes, and the typed-out code. **No facts from your own knowledge.** Don't base an answer key on an "AI notes (not audited)" or "Agent generated" box alone.
- Where the user's note was wrong, the corrected version is the answer, never the user's.
- **Cover every audit finding** (except `cannot_verify`) **and every gap** with at least one concept; list them in `findings` / `gaps`. Those concepts are `weak: true`.
- Skip sections with nothing to test (a lone slide image, the user's own unanswered questions); give the reason.
- New concept ids continue after the highest existing number. Titles are short names ("Decidable languages").

## Step 2: versions

Per concept: **3 versions (easy, medium, hard); weak concepts 4 (2 easy, medium, hard).**

| Level | Tests |
|---|---|
| easy | Recognise: the definition, the right term, which thing has the property |
| medium | Apply or distinguish: this example, which of two similar ideas, what follows |
| hard | Reason: an edge case, combining two ideas, tracing code, spotting the flaw in an argument |

Writing rules:
- The stem stands alone: no "according to the slides", no "as in your notes". It can be answered without seeing the page.
- 4 options, 1 correct. Wrong options are plausible: a common mix-up, a near-miss, the right idea applied to the wrong thing. Same grammar and roughly the same length as the correct one, so length gives nothing away.
- **Use the user's own mistake** as a wrong option where the audit has one, marked `from_finding`.
- No "all/none of the above", no "both A and B". Use "Which is NOT…" rarely, with NOT in capitals.
- Every option gets a one-sentence `why`: why it's right, or exactly what is wrong with it.
- Versions of one concept test it from different angles, not the same question reworded.
- Code: put it in `code` (typed from the page's code blocks), never in the stem. Keep it short.
- `cite` the slides the idea comes from (`p.15`, `4A p.12`), as the page and audit cite them.
- Writing rules from no-ai-slop apply to stems and explanations: plain, concrete, no filler.

## Step 3: tutorials

```
python scripts/extract_tutorial.py <input week folder>/tutorials/<file>.pdf <lecture folder>
```
Read the `.txt` (and any page images it lists). Add the file to `tutorials` with its hash (`bank_status.py` shows it as new until then; use `bank_lib.file_hash`) and `has_solutions`.

- One concept per tutorial question (or per part, if the parts test different ideas): `source: tutorial`, `tutorial: {id, question}`, `links` to the lecture concepts it practises. `section` may be null.
- Open problems become MCQs on their key steps: which approach works, what the next step is, what's wrong with an attempt, what the result is.
- Versions: at least 1 medium and 1 hard.
- With solutions: the answer key comes from them. Without: work it out carefully and set `agent_solved: true` on those versions.
- A tutorial added after the bank exists changes nothing else: no page sections, no other concepts.

## Step 4: validate and report

```
python scripts/validate_bank.py <lecture folder> [--prev <lecture folder>/quiz_bank_prev.json]
```
Fix every error and rerun. Read the warnings; fix giveaways (a correct option much longer than the rest).

Report in one or two lines: `quiz bank: N kept, N updated, N new, N retired` (concepts), the number of weak and tutorial concepts, and any `agent_solved` versions. Don't paste questions.

## Refresh (not built yet)

"Refresh COMP2022 quizzes" will use `refresh_summary.py` on the plugin's answer log (build step 4 in the design). Until then, say it isn't built.
