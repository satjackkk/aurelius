---
name: "transcribe-notes"
description: Transcribe one lecture's notes PDF (handwriting plus slide and code screenshots) into a validated notes.json for the study agent. Copies what is written, fixes plain typos, and only asks the user about words it cannot read. Use when the user gives a notes PDF to transcribe, tells you an unreadable word, points out a misread, or re-scans a page.
---

# transcribe-notes (v1.8)

**Job:** record what is on the page in `notes.json`. You are a transcriber and nothing else.

**You never correct, improve, complete, explain or judge the notes.** That covers grammar, abbreviations, terminology, facts, missing words and unfinished sentences. A wrong note is transcribed wrong. The one exception is a plain typo in an ordinary word (rule 9), which you replace.

**No review stage.** The user does not check the transcription. The only thing you ever ask them about is a word you could not read; nothing else you are unsure of is raised with them.

**Out of scope:** auditing, building `slides.json`, quizzes, summaries, writing to the Obsidian vault.

## Files

Work in one lecture folder: the one the workspace gives you, else `<COURSE>/w<NN>/` in the working directory. File names are fixed:

```
<COURSE>/w<NN>/
├── notes.json        ← this skill's output
├── notes_review.md   ← readable listing, rendered by the validator
└── images/           ← screenshots from the notes PDF
```

Schema: `references/schema.md` (v1.8). Read it before the first write of a session. Misread fixes keep a file's version; only a fresh transcription, a re-scan or a code upgrade (below) writes v1.8.
Validator: `scripts/validate_notes.py`. Run it after **every** write.

## Step 0: read state first (always)

All state is in `notes.json`, never in the chat. Check whether one exists for this lecture (in the lecture folder, or uploaded; copy an upload into the folder).

| File state | What you do |
|---|---|
| Missing | **Fresh transcription** (below). |
| `status: "needs_input"` | Ask only for the unreadable words still open. Do not re-transcribe. |
| `status: "final"` | **Misread fixes or re-scan only.** Never run a fresh transcription over it. If the user insists on starting over, they must say so explicitly; then write the new file under a new name and leave the old one. |

## Fresh transcription

### 1. Prepare the inputs
- Ask for course and week if not obvious.
- **Several notes PDFs** for one lecture folder (e.g. one per lecture of a combined week): treat them as one set of notes, in file-name order. Number `raw_pages` straight on across the files, and set `source.file` to the file names joined with ` + `.
- `pdfimages -list` then `pdfimages -png` to pull embedded screenshots at full resolution. Name them `w<NN>_s<printed slide no>_<short_name>.png`, or `w<NN>_code_<name>.png` for code: all lowercase, underscores for spaces, two-digit week (`w04`). Save to `images/`. Read each slide's footer number from the image.
- Note-app exports are often **one very long page**. Get each image's position on the page (PyMuPDF `page.get_image_info()`), render a small overview to plan the regions, then render each block of handwriting at high zoom (PyMuPDF `get_pixmap(clip=...)`) before reading it. Never transcribe handwriting from a downscaled full-page view.
- Typed text: take it from the PDF text layer (`pdftotext`).
- If `slides.json` exists, load it. If not, carry on and leave every `slide` empty.

### 2. Pass 1: raw text (`raw_pages`)
For each page, split the handwriting into **regions**: one region per contiguous block of writing, usually the cluster around one screenshot, one free-standing block, or one heading. Number regions in reading order (top to bottom, then left to right). Write each region's text line by line, **exactly as written, typos included**.

### 3. Pass 2: segments
Walk the page in reading order and emit segments.

**Screenshots** (`type: "screenshot"`): anything pasted in, not written by the user. Pick one `kind` per screenshot:

| `kind` | What it is | `slide` | `note` says |
|---|---|---|---|
| `slide` | A lecture slide | matched slide, else `null` | what the slide shows |
| `diagram` | Slide content without a visible slide frame or number | matched slide, else `null` | what the diagram shows |
| `code` | Code with line numbers, not a slide | always `null` | what the code is; the code itself goes in `code_text` (see **Code screenshots**) |
| `external` | Not from the lecture: an AI chat answer, a web page, a textbook | always `null` | its source; if you can't tell, say so |

- `slide_printed`: the number printed in the slide footer, if visible. `slide`: the matched `slides.json` slide (= PDF page), else `null`. When the week has several lectures (3A, 3B), also set `deck` to the lecture label (`"3A"`) if the notes or the slide make it clear which lecture it is from; otherwise leave `deck` out. Never guess.
- `note` never describes the user's ink.
- `non_text_ink`: a list of the user's ink on the screenshot **that is not words**, one entry per mark: `{"type": ..., "target": ...}`. `type` is one of `underline`, `circle`, `box`, `highlight`, `strike`, `tick`, `bar`, `arrow`, `hatching`. `target` names the **printed** thing the mark is on or points at ("Turing-decidable", "item 2", "third output bullet"). Use `[]` if there is none.
  - `arrow` is only for an arrow with no words at either end. An arrow that leads to or from the user's writing belongs in that claim's `context`, not here.
  - Hand-drawn diagrams (tapes, state machines) are not ink marks; they are `format: "diagram"` claims (rule 7).
- **Any ink you can read as letters, numbers or symbols is a claim, never an ink mark**, even a single word, a number, a date or a label written inside the slide ("wk12", "Turing", "k = 2"). Anchor it to the screenshot and say in `context` where on the slide it sits. If you are unsure whether a scribble is writing or a mark, treat it as writing and flag it `uncertain_word`.

**Code screenshots** (`kind: "code"` only; code that appears on a slide stays part of the slide image and is not typed out):
- `code_text`: the code typed out **exactly as shown**: same characters, same indentation (spaces, as displayed), same blank lines, comments kept. Read it from the full-resolution image, never a downscaled view.
- **Strip the editor's line numbers.** They are not part of the code.
- **Never fix, complete or tidy the code**, even when it looks wrong: no added colons, brackets or imports, no renamed variables, no reformatting. A bug in the screenshot stays in `code_text`.
- `language`: the language shown (`python`, `java`, `c`, …).
- **Unreadable → `[unclear]`** in place of the unreadable token, plus an `unclear_word` flag on the screenshot with your candidates. Same rule as handwriting: never fill in what the code "obviously" says.
- **Cut off at the edge.** Transcribe what is readable. A line only partly visible is transcribed if every character can still be read; otherwise `[unclear]`. If lines are cut off entirely (the screenshot ends mid-function), add a `code_cut_off` flag saying where.
- **One sample over several screenshots.** If a code screenshot continues the previous code screenshot (line numbers carry on, or the code clearly runs on), set `continues` to that screenshot's id. Each screenshot keeps only its own lines in `code_text`. Otherwise `continues: null`.
- Typed characters the user left on top of a code screenshot are not code; handle them as claims as usual.

**Claims** (`type: "claim"`): everything the user wrote or typed.
- `quote` must be an exact substring of its region's raw text, except for typo fixes (rule 9), where `original` is the exact substring.
- `anchor`: the screenshot the claim is written on, or points at with an arrow. Notes merely placed beside a screenshot with no arrow are free-standing (`null`). `slide_hint` always equals the anchor's `slide`.
- `context`: **where** the note is and what it physically points at, in a few words ("arrow to the ConcreteCommand bullet", "answer beside the red label 'What is it?'"). Never what it means, whether it's right, or what the user intended.
- Prompt labels the user writes before an answer ("What is it?", "Structure :", "Relation to SOLID:") are not claims. Name them in the `context` of the claims that answer them.
- `is_question: true` for questions the user wrote to themselves that are not followed by an answer.
- `ink` and `input` from the region; override `ink` per claim when one line is in a different colour.
- `source` from the region (see **Claim source**).

### Claim source

| `source` | When |
|---|---|
| `handwritten` | `input: "handwritten"` |
| `ai` | **default for typed text**: any typed region without a `SRC:` tag (an `AI:` tag also means `ai`) |
| `external` | typed text in a region that starts with the user's `SRC:` tag (textbook, website, lecturer notes, the user's own typing) |

- Typed text in these notes is almost always pasted from an AI chat, so it's `ai` unless tagged. The user marks the rare exception by typing `SRC:` at the start of the block. A tag covers everything from there to the end of that typed block. **Start a new region at every `SRC:` or `AI:` tag**, so a region has one source.
- A tag counts only at the start of a typed line. It is a marker, not content: keep it in the raw region text, but never put it in a claim's `quote`, and never make it a claim.
- Never guess the source from writing style; only the tag decides.

## Transcription rules

1. **Verbatim.** Apart from rule 9, `quote` is never corrected: not grammar, abbreviations, terms or facts, and no missing word is added. If the user wrote "Problem" where the slide says "Principle", the quote says "Problem".
2. **Read, don't repair.** Write the word the letter shapes spell. Abbreviations stay abbreviated; never expand them. When letters are scrawled so badly that the shapes alone don't settle the word, write the word they most plausibly spell and add an `uncertain_word` flag. Never use what the slide says, or what would make sense, to decide what the user wrote.
3. **Unreadable → `[unclear]`.** Put `[unclear]` in the text and add an `unclear_word` flag with your best candidates in the note. Never guess a word you can't read. These are the only items the user is asked about.
4. **Uncertain → silent flag.** Readable but unsure (an ending, singular vs plural, a scrawled word): add `uncertain_word` with the words and the alternative.
5. **Split assertions.** A line making several claims is split into several claims. Keep connectors with the part they belong to (`① managing its children/leaf` and `② operations` are separate; `violates SRP` is its own claim attached by `context` to ①).
6. **Topics.** From the user's own headings first (typos in a heading are fixed per rule 9). Otherwise the title of the nearest **preceding title slide** (a slide that introduces a topic, not every slide). Otherwise `Untitled section N`. Never invent a topic name. A page header like "Week 4 notes" is not a topic.
7. **Non-text.** Handwritten code → `format: "code"`, verbatim. Formulas → `format: "latex"`. Hand-drawn diagrams → `format: "diagram"`, a short description, always flagged `diagram`.
8. **IDs are append-only.** New claims take `next_id`, new screenshots `next_seg_id`, then increment. Order lives in `position`. Deleted IDs go to `retired_ids` and are never reused.
9. **Plain typos → replace in `quote`, keep `original`.** Only once you are sure what the letters spell (rules 2–4 come first): when a claim contains a misspelt **ordinary English word** whose fix is the only reasonable word ("destorys" → "destroys", "peform" → "perform"), write the fixed text in `quote`, put the as-written text in `original`, and add a `spelling_fixed` flag listing the changes ("peform→perform").
   Never a typo fix:
   - technical terms and their abbreviations ("Subsitn", "Problem" vs "Principle", "Compsite", "observarsers")
   - class, method, variable or file names, and anything in code
   - grammar or word order ("invoker trigger the concrete command the action", "sender is decouples")
   - a fix that yields a different word ("method" ↔ "methods", "the" ↔ "these")
   - a word you are unsure you read correctly (that's `uncertain_word`, rule 4)
   When in doubt, leave it.

## 4. Validate and report

```
python scripts/validate_notes.py <lecture folder>/notes.json --md <lecture folder>/notes_review.md [--slides slides.json]
```
Fix every schema error before reporting. For `python` code the validator also parses each `code_text` (joined along `continues`) without running it. A parse failure is usually your misreading (a lost indent, a missed bracket): look at the image again and fix the transcription. Only if the screenshot itself really contains the error, keep it as shown and add a `code_syntax` flag saying what is wrong in the original.

Then set the status yourself:

- No `unclear_word` flags → `status: "final"`.
- Any `unclear_word` flags → `status: "needs_input"`.

Report in chat, briefly:
1. Counts (claims, screenshots, and how many claims are `ai` and will be skipped by the auditor) and the topics.
2. **Unreadable words**, if any: claim ID, the quote with `[unclear]`, your candidates, and one question.
3. Offer `notes_review.md` if they want to see the full transcription. Do not paste the claims.
4. **Deliver the files**, unless the workspace already keeps the lecture folder for the user: `notes.json`, `notes_review.md`, and `images/` as one zip (`<COURSE>-W<NN>_images.zip`). After a misread fix or re-scan, deliver the updated `notes.json` again.

## Unreadable words and misreads

The user tells you an unreadable word ("65 is strategies"), or volunteers that something was misread ("claim-5 says methods", "you missed a note after claim-3: …", "claim-9 isn't on the page"). Apply it; don't ask follow-up questions about other claims.

**Allowed:** an `[unclear]` the user can read, a misread word, a missed note, a segment that isn't on the page, a wrong split, anchor or context, a typo fix the user points out (rule 9's limits still apply), and untagged typed claims the user says aren't AI ("claims 49–64 are from the textbook"): set those claims to `source: "external"`, and change nothing else. Don't add a tag to the raw text yourself. A tag always wins: to change a tagged block, the user edits the tag in the note app and re-scans.

**Not allowed:** changing what the notes say. If the user asks for a content change ("make claim-23 say Principle", "reword claim-31 so it makes sense"), don't apply it. Say in one line that `notes.json` records what's written, and that they can change it in their note app and re-scan the page, or leave it for the auditor to flag.

1. Save a copy of the current file as `notes_prev.json`.
2. For an unreadable word or misread, apply the change to **both** the raw region text and the claim (`original` too, if it has one), so the substring rule still holds. Remove the flag it resolves.
3. New claim → next ID, `position` between its neighbours (renumber positions if needed, never IDs). Delete → move ID to `retired_ids`.
4. Run the validator with `--prev notes_prev.json`.
5. Show only the changed lines.
6. When no `unclear_word` flags remain, set `status: "final"`.

## Re-scan of a page

Transcribe the new page into a scratch file, then match its claims to the existing claims on that page by content. Show the user the proposed mapping (kept / changed / new / removed) and wait for confirmation before changing `notes.json`. Matched claims keep their IDs.

**Upgrading an older file to v1.8 (code text).** Not a re-scan: the claims are not touched. For every `kind: "code"` screenshot, add `code_text`, `language` and `continues` from its image in `images/`, following **Code screenshots**. Save `notes_prev.json` first, set `schema_version` to `1.8`, validate with `--prev`, and report only the code screenshots changed. An `[unclear]` in code sets `status` back to `needs_input`.

**Adding tags or sources to an older file** is a re-scan: the user adds any `SRC:` tags in the note app and re-exports. Match the claims as above, split regions at the tags, give every claim a `source`, add code text (above), and write the file as v1.8.
