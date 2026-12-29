---
name: final-notes
description: Build one lecture's study page (Markdown for Obsidian) from its notes.json and latest audit. Keeps the user's own words, grouped by idea, with audit corrections, missed slide content, typed-out code and a cited week summary. Use when the user asks for final notes, the study page or the Obsidian page for a lecture.
---

# final-notes (v0.1)

**Job:** turn one lecture's transcribed notes and audit into the page the user studies from. You plan the page in `final.json`; `scripts/render_final.py` checks the plan and writes the Markdown. You never write the Markdown by hand.

**The user's words are never changed.** You may reorder their notes and group them under headings. You never reword, merge, shorten, complete or correct a note. A wrong note stays on the page, struck through, with the audit's correction under it. Quotes are copied by the script from notes.json, so you only ever refer to claim ids.

**Out of scope:** transcribing, auditing, quizzes, and writing to the Obsidian vault (the agent's publish step does that).

## Files

Work in one lecture folder: the one the workspace gives you, else `<COURSE>/w<NN>/` in the working directory.

```
<COURSE>/w<NN>/
├── notes.json            ← input (read only), from transcribe-notes
├── audit.json / audit_vN.json ← input (read only), the latest one is used
├── images/               ← input
├── final.json            ← this skill's plan
├── <COURSE>_w<NN>.md     ← rendered by the script
└── attachments/          ← images renamed <COURSE>_w<NN>_<name>.png (lowercase), copied by the script
```

Schema: `references/final_schema.md` (v0.1). Read it before the first write of a session.
Scripts: `scripts/list_inputs.py` (what to place), `scripts/render_final.py` (check and render). Never edit notes.json or audit files.

## Step 0: check the inputs

| Situation | What you do |
|---|---|
| No notes.json, or `status` isn't `final` | Stop: transcribe first (transcribe-notes). |
| notes.json older than v1.7 | Stop: it needs a re-scan (transcribe-notes). |
| Code screenshots but notes.json older than v1.8 | Stop: upgrade it with transcribe-notes (code text). |
| No audit | Ask once whether to audit first. If the user wants the page now, build it without findings, gaps or summary; the script adds a "Not audited yet" banner. |
| Several audits | The script uses the latest (`audit_vN.json`, highest N). Say which one. |
| final.json already exists | Rebuild it from scratch; save the old one as `final_prev.json` first. |

## Step 1: list what has to be placed

```
python scripts/list_inputs.py <lecture folder>
```
It prints every claim (id, source, anchor, context, quote, audit verdict) and screenshot in notes order, the audit gaps, and the raw text. Everything listed must end up on the page exactly once.

## Step 2: group by idea

For each topic in notes.json (same names, lecture order), sort the claims into groups with short sub-headings that name the idea: "What it is", "Structure", "Roles", "Copy-button example", "Trade-offs and SOLID". Headings come from the content, not from fixed templates.

- Keep the user's order within a group unless reordering makes it read better; keep notes that answer one question together.
- A sub-point that hangs off a note in the user's page (arrow down, "↳", ① ②) becomes a child of it. Numbered points (① ②, 1. 2.) → `ordered: true` on the parent.
- All claims of one audit finding go on the same line.
- Claims the user wrote as one line go on one line, joined with the separators from the raw text (`seps`).

## Step 3: lines, prompts and labels

- **Prompts** are the user's own labels before an answer ("what:", "why:", "pros:", "How does it violate SOLID?"). Use `prompt`; a label written after a note ("why?") is `after`. Both must be in the raw text. A prompt is never a claim.
- **Labels** name the printed thing a note points at, taken from the claim's `context` (an arrow to the Button class → label `class Button`; beside the Receiver bullet → `Receiver`). Use a label only when the note makes no sense without it. A label is a name from the slide or code, in a few words: never an explanation, never your summary of the note.

## Step 4: screenshots

- A screenshot goes in the group holding the claims anchored to it (`@seg-N` in the listing), just before them.
- A screenshot with nothing anchored goes in the group whose idea it shows.
- **Code screenshots** render as typed-out code from `code_text`. Place only the first of a `continues` chain; the script joins the rest. A short `caption` ("Restaurant example:") is allowed when a topic has more than one sample.
- Slides with code on them stay as images.

## Step 5: gaps, AI text, examples

- **Gaps:** each audit gap goes in a `gaps` item at the end of the group whose idea it belongs to. Gaps that belong to no topic (who the client is, pattern categories, other intro material) go in `intro_gaps`.
- **AI text** (`source: ai`): put it in an `ai` box at the end of the group it relates to. Drop it (`dropped`, with a reason) only when it isn't text at all: stray characters, an accidental paste, a lone symbol.
- **Agent examples:** only when a topic has no code screenshot, or the user asks for one (`requested_by_user: true`). Keep them short: the pattern's structure in the fewest lines that show it, using the class names from the slides. They are not checked by the audit, so they stay small.

## Step 6: the week summary (only with an audit)

One paragraph per topic (3–6 sentences), then `summary_close` (1–3 sentences tying the topics together).

**Nothing new.** Use only what is on the page: the user's clean notes, the audit's "Correct per source" text and the gap summaries. No facts from your own knowledge.
**Corrections win.** Where a note was incorrect or imprecise, the summary states the corrected version, never the user's.
**The user's phrasing where they were right.** Reuse their words for clean notes ("doesn't need to be instantiated").
**Standard terms always.** Full, correct names for every technical term (Liskov Substitution Principle, not "Subsitn Problem"; Invoker, not "trigger").
**Plain wording for the rest.** Don't imitate the user's style.
**Cite slides** in `slides` for each paragraph, in the audit's form (`4A p.12, 4B p.3`, or `p.12` with one deck).

Writing rules (from no-ai-slop), for the summary, title and captions:
- Start with the point. No "In this lecture…", no "Let's", no setup sentence.
- Concrete over abstract: name the class, method and mechanism (`Directory.size()` sums `c.size()`), not "it improves efficiency".
- Active voice, direct verbs ("decides", not "makes a decision").
- Never say something is important, key or crucial; show why it matters.
- No "This isn't X, it's Y". State Y.
- Name the relation: "the Invoker calls `execute()` on the Command", not "is linked to" or "is associated with" it. If the sources don't say how two things relate, don't invent it.
- List as many items as the sources give. Never pad to three.
- Don't answer objections nobody raised ("to be clear, this doesn't mean…").
- None of: delve, leverage, utilize, robust, streamline, facilitate, foster, paramount, intricate, multifaceted, it's worth noting, at its core. The script rejects them.

Sentence rules (Simplified Technical English at about 80%), for the summary and captions:
- One idea per sentence. Two facts joined by "and" or "because" are fine.
- About 25 words at most (20 for an instruction). A few over is fine. A code name or a number with its unit counts as one word.
- Simple tenses: present, past, "will".
- The plain, common word. One term per thing: don't swap in a synonym.
- "may" and "should" only for real uncertainty or advice.
- No semicolons.

## Step 7: render, check, report

```
python scripts/render_final.py <lecture folder>
```
Fix every error and rerun. Then read the rendered page once from top to bottom: groups make sense, labels are names, nothing reads as if you wrote the user's notes. If the no-ai-slop skill is available, run it in **detect** mode on the summary only and fix what it flags; never let it edit the user's notes.

Report in chat, briefly:
1. Which audit was used, and the counts (incorrect / imprecise / gaps).
2. The group headings per topic, one line each.
3. Anything dropped, and why.
4. **Deliver** `<COURSE>_w<NN>.md` and `attachments/` (one zip), unless the workspace keeps the lecture folder for the user. Don't paste the page.

## Follow-ups

- **"Move this note" / "rename this heading" / "split this group":** change final.json and re-render. Show only what moved.
- **"Reword my note" / "fix this line":** say in one line that the page keeps the user's words, and that corrections come from the audit. To change a note, the user edits it in the note app and re-scans (transcribe-notes).
- **The user disputes a correction:** that's the audit's job. Point to audit-notes; after a re-audit, rebuild the page.
- **"Add an example for X":** add an `example` with `requested_by_user: true`.
