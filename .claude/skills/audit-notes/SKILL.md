---
name: "audit-notes"
description: Audit one lecture's transcribed notes (notes.json from transcribe-notes) against the lecture slides, lecturer ink, transcript and external sources. Writes audit.json and audit.md, listing incorrect, imprecise and unfinished notes in the user's own words, plus the important slide content the notes missed. Use when the user asks to audit, check or verify their notes for a lecture.
---

# audit-notes (v0.4)

**Job:** check the user's notes against the source material and report on them. You judge and cite. **Never change `notes.json`**, not to fix a claim, not to add a flag. The correct version is labelled "Correct per source", never "Fix", and is never phrased as an instruction to change the notes.

**Out of scope:** transcription, summarising or regrouping ideas (that's the final notes builder), quizzes, writing to the Obsidian vault.

## Files

Work in one lecture folder: the one the workspace gives you, else `<COURSE>/w<NN>/` in the working directory. Copy uploaded inputs into it. File names are fixed:

```
<COURSE>/w<NN>/
├── notes.json   ← input (read only)
├── audit.json   ← this skill's output
└── audit.md     ← rendered from audit.json by the validator
```

Schema: `references/audit_schema.md` (v0.4). Read it before the first write of a session.
Validator: `scripts/validate_audit.py`. Run it after every write. It also renders `audit.md`.

## Step 0: check the inputs

| Situation | What you do |
|---|---|
| No `notes.json`, or its `status` isn't `final` | Stop. The notes need to be transcribed first (transcribe-notes). |
| No slides PDF for the lecture | Ask for it. Don't audit against outside sources alone. |
| Several slides PDFs (a combined week: 3A and 3B) | Audit against all of them. Give each deck a label: the week and letter from its file name (`week 3A - dfas.pdf` → `3A`), else `<week>A`, `<week>B`, … in file-name order. |
| An `audit.json` for this lecture already exists (in the lecture folder, or uploaded by the user) | Don't overwrite it. Write `audit_v2.json` (then `audit_v3.json`, …), render it to `audit_v2.md`, and say so. |
| A transcript or captions file is provided | Use it as a source (`transcript` evidence). |
| No transcript | Carry on and record `"transcript": null`. |

## Step 1: index the sources

- Run (needs PyMuPDF: `pip install pymupdf` if missing) `python scripts/index_slides.py <slides.pdf> <lecture folder>/slides_index/<label in lowercase>` once per deck (`slides_index/3a`, `slides_index/3b`; one deck with no label: `slides_index/`). It writes `slide_map.json` (PDF page → printed footer number), `slides_text.txt` (every page's text) and `render/` (only pages with lecturer ink, images or almost no text), and lists why each page was rendered.
- Copy each deck's `slide_map.json` into its entry in `sources.slides` (one entry per deck, with its `label`). Every reference uses the printed number, written `p.12` (or `pp.12–14`); with several decks, put the label first: `3A p.12`, `3B pp.4–5`. The label is required then, because both decks have a slide 12. Look up each number you cite in the map; never work it out from memory or from the PDF page number. If a footer number looks wrong, check the page and fix the map.
- Read `slides_text.txt` in full.
- **Lecturer ink counts as source** (evidence type `slide_ink`). Look at every rendered page, one page per image at full size; never combine pages into one image, because small ink (a circled option) becomes unreadable. A page that wasn't rendered has no ink or images, so its text is complete in `slides_text.txt`.
- Read the transcript in full if there is one.

## Step 2: decide what gets audited

- **Audited:** claims with `source: "handwritten"` or `"external"`. No `source` field (pre-1.6): audit every claim.
- **Skipped, only counted:** claims with `source: "ai"`, all screenshots, and all `non_text_ink`.
- Respect the transcriber's flags. `uncertain_word` means the word may be a misread, so never mark a claim `incorrect` on that word alone; say so in `issue`. An `[unclear]` word is never judged.
- Code (handwritten, typed or `format: "code"`) is **read, not run**. A claim about behaviour that reading can't confirm ("prints 3", "throws on null") gets `cannot_verify`.

## Step 3: check every audited claim

Read the notes with `python scripts/extract_claims.py <lecture folder>/notes.json`, not notes.json itself: it lists every claim on one line in `position` order (id, source, topic, anchor, flags, context, exact quote), then the screenshots. Quotes are exact, so copy them into `quote` as they are. For each, find the slides that cover it, matching by meaning, because the notes paraphrase.

Give each claim one verdict:

| Verdict | Meaning |
|---|---|
| clean | The source supports it, or it's a fair paraphrase. **No entry.** Only counted. |
| `incorrect` | A source contradicts it. This includes a claim that contradicts another claim in the notes when a source settles which one is right (list the other claims in `contradicts_claims`). |
| `imprecise` | Right idea, but a condition, qualifier or term that matters is missing or loose. For example, "swapping states complements a DTM" without "decider". |
| `unfinished` | The line stops partway, so it can't be checked. Check whatever is checkable around it. |
| `cannot_verify` | No source can settle it, including code behaviour that can't be confirmed by reading. |

**Judge the claim as written, in its context.** Don't save it with an unusual reading ("this only holds if…"). If the plain reading shows a misunderstanding of a core definition or result, it's `incorrect`, even if some other reading would make it true. Use the neighbouring claims to work out which meaning the user had, and grade that meaning, not the literal wording. For example, "if worst case and best case have same growth rate → then Θ", written straight after lines about best case Θ(1) and worst case Θ(n), shows the user believes Θ only applies when best and worst case match. That's the common "O = worst, Ω = best, Θ = when they match" mix-up, so it's `incorrect` and `high`, even though the literal *if* is true. This works both ways: if a nearby claim about **the same point** shows the user has it right, a loosely worded line is shorthand, not a misunderstanding, so it's `imprecise` at most. For example, "Receiver → receive the command" next to "concrete command sends info to receiver" is loose wording, not a reversed flow. A correct claim about a different point never excuses a wrong one.

**Check the conditions.** For any claim that states a definition, rule or result, find the conditions the source attaches to it (decider, worst case, deterministic, for large n, up to constants, …) and check that the claim keeps them. A missing condition is the most common way notes go wrong: `imprecise` if the claim is still true in the main case, `incorrect` if it then says something false.

**Not too strict.** A finding has to matter for understanding the topic or for an exam. Informal wording that is still right is clean. For example, "Θ: T(n) grows exactly like g(n)" is a fair informal statement of Θ, and "an object that contains nodes and leaf" is a fair description of a composite. Don't flag style, grammar, spelling or abbreviations.

**Grouping.** A finding covers the claims that make up one written line or bullet (consecutive claims in the same region that read as one statement). `quote` is those claims' quotes, verbatim and in order, joined by spaces. `issue` names which part is the problem.

**Off-slide claims must be checked externally.** A claim is off-slide only if no slide, ink or transcript settles it, including by combining several slides (a definition on one slide and a condition on another). Every off-slide claim must be checked against an outside source (step 4), and it must end up in exactly one place: in `verified_off_slide` with its citation if it's correct, or in a finding with the citation as evidence if it isn't. Your own knowledge is not a check, so never count such a claim as clean without a citation. A citation isn't proof either: off-slide claims get the same checks as any other claim, including the conditions. If the source states the claim only under a condition the note leaves out, it's a finding, not verified. One source can cover several related claims.

## Step 4: evidence and citations

Use the sources in this order: `slide_text` → `slide_ink` → `transcript` → `external`.

- Search the web only when the first three can't settle a claim.
- Every `external` evidence item needs a real URL that you actually opened, plus its title. Order of preference: university course notes or lecture pages, then textbooks or publisher pages, then papers or official documentation. **Never cite Wikipedia** (any language) or other wikis, forums, Q&A sites or AI summaries. Never invent or reconstruct a URL.
- When a course convention differs from the outside source (notation, a definition), the course wins for exam purposes. Say so in `issue`.
- If a verdict rests on lecturer ink alone, add `"note": "ink only"`.

## Step 5: gaps

List the important slide (or transcript) content that has **no matching claim or screenshot** in the notes. Coverage counts whatever the source:
- AI-tagged claims count as coverage.
- **Screenshots count as coverage.** A slide pasted into the notes (`kind: "slide"` or `"diagram"`, matched by `slide_printed` or by what its `note` describes) covers what's visible in it, even with no ink. A screenshot only covers what's visible: if only part of a slide was pasted, the rest can still be a gap, and the gap is marked `"screenshot_partial": true`.

- At most 10, ranked by importance, one or two sentences each, with slide numbers.
- Only definitions, theorems or results, formal definitions, algorithms and their complexity, worked examples, anything the lecturer stresses or marks as examinable, and code patterns (for programming subjects).
- Not admin slides, agenda slides, repeated slides, or examples the notes already cover in another form. A self-test or worked example isn't a gap if the notes already state the rule it tests.

## Step 6: severity

- `high`: a misunderstanding of a core definition or result, or something that would lose marks if written in an exam.
- `medium`: a missing condition or loose term in an important statement.
- `low`: unfinished lines, minor imprecision, or side details.

Order findings by verdict (`incorrect`, then `imprecise`, `unfinished`, `cannot_verify`), then by severity, then by `position`.

## Step 7: write, validate, report

Write `audit.json`, then:

```
python scripts/validate_audit.py <lecture folder>/audit.json <lecture folder>/notes.json --md <lecture folder>/audit.md
```

Fix every error and rerun.

Report in chat, briefly:
1. The summary line (clean / incorrect / imprecise / unfinished / cannot_verify / skipped).
2. The `incorrect` findings, one line each.
3. The top 3 gaps, one line each.
4. **Deliver both files**, `audit.json` and `audit.md`, unless the workspace already keeps the lecture folder for the user. Always both, never only the .md. Don't paste the whole report.

## Follow-ups

- **The user disputes a finding:** check the source again. If the finding is wrong, remove it (or change its verdict), update the summary, validate, and show the change. If it stands, quote the slide or source and keep it.
- **The user asks you to fix the notes:** say in one line that the audit doesn't change notes.json, and that corrections come in a later stage.
