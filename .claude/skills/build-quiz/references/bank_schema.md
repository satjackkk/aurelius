# quiz_bank.json schema (v0.3)

One bank per lecture week, written by build-quiz into the lecture folder and published to `<vault root>\<COURSE>\quiz_bank\w<NN>.json`. The quiz plugin reads it; it never writes it. Answers live in the plugin's log, keyed by concept and version id, so **ids are forever** and **a version never changes once answered** (fix it by retiring it and adding a new version).

v0.2 (2026-12-16): questions come from the slides and tutorials and test understanding and problem-solving. Concepts are anchored to slides, not study page sections; every version has a `skill`; code answers are executed.

v0.3 (2026-12-28): every active concept has a `checklist`, the bar explain-back judges explanations against. Nothing else changed, so a v0.2 bank only needs checklists added. The quiz plugin reads both and ignores checklists.

```json
{
  "schema_version": "0.3",
  "course": "SOFT2201",
  "week": "w04",
  "page": "w04_composite_and_command",      // vault page name, no .md: links are [[page#Topic#Heading]]
  "built": "2026-12-16",
  "sources": { "audit": "audit.json" },      // the audit used for weak flags
  "skipped_slides": [                         // slides with nothing to test
    { "deck": "", "slides": [1, 2, 3], "hash": "…", "reason": "title, outline and admin" }
  ],
  "tutorials": [
    { "id": "T4", "file": "tut4.pdf", "hash": "…", "has_solutions": true }
  ],
  "concepts": [
    {
      "id": "SOFT2201_w04_c03",
      "title": "Recursive operations in Composite",   // short name shown in summaries
      "status": "active",                     // active | retired
      "source": "lecture",                    // lecture | tutorial
      "deck": "",                             // "" for a one-deck week, else "4A", "4B" (slides_index/<deck>/)
      "slides": [31, 32, 33, 34, 35],         // slide numbers this concept teaches; lecture concepts only
      "slides_hash": "…",                     // bank_status.py prints it; a change means the slides changed
      "link": { "topic": "Composite Pattern", "heading": "Filesystem example" },  // nearest study page heading, or null
      "tutorial": null,                       // tutorial concepts: { "id": "T4", "question": "Q2" }
      "links": [],                            // tutorial concept → the lecture concept ids it practises
      "findings": ["f-7"],                    // audit findings on my notes about this idea
      "gaps": [7],                            // audit gaps (slide points my notes missed) about this idea
      "weak": true,                           // = it has findings or gaps (except cannot_verify)
      "level_reset": null,                    // date: the plugin ignores difficulty history before it
      "checklist": {                          // what a full explanation must cover (explain-back)
        "points": [                           // 2–5, ids p1, p2, … in order
          { "id": "p1", "text": "A directory's size is the sum of its children's sizes", "cite": "p.32" },
          { "id": "p2", "text": "Each child works out its own size, so nested directories need no special code", "cite": "p.33" }
        ],
        "definition_conditions": [],          // point ids that are conditions of a formal definition: all must be stated
        "misconceptions": ["The directory has to check whether each child is a file or a directory"]   // 1–2
      },
      "versions": [
        {
          "id": "SOFT2201_w04_c03_v3",
          "level": "hard",                    // easy | medium | hard (difficulty)
          "skill": "solve",                   // understand | apply | solve | debug (what it tests)
          "status": "active",                 // active | flagged | retired
          "added": "2026-12-16",
          "context": "Directory sums its children's sizes; File returns its own size.",  // setup shown above the stem, or ""
          "stem": "What does this print?",
          "code": { "language": "python", "text": "…", "run": true },   // shown with the question; run: the validator executes it
          "verify": null,                     // hidden Python whose stdout is the answer (for calculations without shown code)
          "options": [
            { "text": "22", "output": "22", "correct": true, "why": "10 + (5 + 7) + 0." },
            { "text": "17", "output": "17", "correct": false, "why": "That skips a.txt …" }
          ],
          "cite": "p.32",                     // slides (p.15, pp.29–30, 4A p.12) or tutorial (T4 Q2)
          "agent_solved": false               // tutorial versions whose key Claude worked out (no solutions)
        }
      ]
    }
  ],
  "retired_ids": []
}
```

## Executed answers

When `code.run` is true (shown code) or `verify` is set (hidden code), the validator runs the Python with the repo's `.venv` (10 s limit, no input). Every option then needs an `output`: the exact stdout it claims, trimmed. Exactly the correct option's `output` must equal the real stdout; every wrong option's must differ. Use it for every question whose answer is a program's output or a calculation Python can do (sizes, traces, undo sequences, sets, counts).

## Rules the validator enforces

- Course, week and page name match the lecture folder; ids follow the patterns and are unique.
- **Slides:** every slide of every deck (except the untitled cover) is in an active lecture concept's `slides` or in `skipped_slides`. Each concept's and skip's `slides_hash` matches the slides now (else: the slides changed; rebuild those).
- **Links:** a `link` names a heading that exists on the study page.
- **Weak:** every audit finding (except `cannot_verify`) and every gap is listed by an active concept; `weak` is true exactly when a concept lists any.
- **Versions per active concept:** lecture ≥1 easy, ≥1 medium, ≥1 hard; weak ≥2 easy, ≥1 medium, ≥1 hard; tutorial ≥1 medium, ≥1 hard and only `solve`/`debug`.
- **Checklist per active concept:** 2–5 different points with ids `p1…` in order, each citing the concept's own slides (or its tutorial question); `definition_conditions` names its own points; 1–2 misconceptions; no mention of slides, notes, lectures or tutorials in the text.
- **Mix:** at least half of the bank's active versions are `solve` or `debug`.
- **No recall questions:** a stem may not ask for a term or name, a slide's statement or wording, or mention notes.
- **Self-contained:** every named thing a stem uses (a language like `L_Diag`, a call like `size()`, a class like `InsertCommand`) is defined in the version's `context` or `code`; neither stem nor context may lean on another question or the slides' example ("continuing", "the same app", "the second proof", "the rule of thumb").
- Each version: a stem, 4 options, exactly 1 correct, no duplicates, a `why` on every option, no "all/none/both of the above".
- Executed answers as above.
- With `--prev`: every earlier concept and version id is still there, earlier versions are unchanged (except `status`), retired concepts stay retired, new concept numbers come after the old ones. With `--log` as well, only versions that appear in the answer log are frozen.

Warnings: a correct option much longer than every wrong one; a version without `cite`.
