# notes.json schema (v1.8)

```json
{
  "schema_version": "1.8",
  "lecture": "SOFT2201-W04",
  "course": "SOFT2201",
  "week": 4,
  "status": "needs_input",             // or "final"; needs_input only while a word is unreadable
  "next_id": 45,                        // next claim number
  "next_seg_id": 13,                    // next screenshot number
  "retired_ids": [],                    // deleted ids, never reused
  "source": { "file": "Week_4_notes.pdf", "header": "Week 4 notes",
              "timestamp": "17/9/26 8:52 AM", "pages": 1 },
  "slides_json": null,                  // path once slides.json exists
  "raw_pages": [
    { "page": 1, "regions": [
      { "region": 2, "ink": "orange", "input": "handwritten",
        "where": "Around and under the Composite UML diagram",
        "text": "created as an ABC. why?\ndoesn't need to be instantiated. only leaf and composite will implement methods\n..." }
    ]}
  ],
  "segments": [
    { "id": "seg-3", "type": "screenshot", "page": 1, "position": 5,
      "topic": "Composite Pattern", "kind": "diagram",
      "image": "images/w4_composite_uml_diagram.png",
      "slide_printed": null, "slide": null, "title": null,
      "note": "Composite UML (Client, Component, Leaf, Composite); no footer visible",
      "non_text_ink": [
        { "type": "circle",    "target": "Composite class" },
        { "type": "underline", "target": "operation() in Leaf" }
      ],
      "flags": [{ "type": "unmatched_screenshot", "text": "", "note": "No printed slide number" }] },

    { "id": "seg-4", "type": "screenshot", "page": 1, "position": 7,
      "topic": "Composite Pattern", "kind": "code",
      "image": "images/w4_code_composite.png",
      "slide_printed": null, "slide": null, "title": null,
      "note": "Python Composite example with example usage",
      "non_text_ink": [],
      "language": "python",                // from v1.8, code screenshots only
      "continues": null,                   // or the id of the code screenshot this one continues
      "code_text": "from abc import ABC, abstractmethod\n\nclass Component(ABC):\n    @abstractmethod\n    def operation(self): ...\n",
      "flags": [] },

    { "id": "claim-5", "type": "claim", "page": 1, "region": 2, "position": 8,
      "topic": "Composite Pattern", "anchor": "seg-3", "slide_hint": null,
      "context": "Continues the answer under 'created as an ABC. why?'",
      "format": "text", "input": "handwritten", "ink": "orange", "source": "handwritten",
      "is_question": false,
      "quote": "only leaf and composite will implement methods",
      "flags": [{ "type": "uncertain_word", "text": "methods", "note": "could be 'method'" }] },

    { "id": "claim-26", "type": "claim", "page": 1, "region": 5, "position": 31,
      "topic": "Composite Pattern", "anchor": null, "slide_hint": null,
      "context": "Answer to the red question", "format": "text",
      "input": "handwritten", "ink": "blue", "source": "handwritten", "is_question": false,
      "quote": "This destroys the main purpose of having client uniformity",
      "original": "This destorys the main purpose of having client uniformity",
      "flags": [{ "type": "spelling_fixed", "text": "destorys→destroys", "note": "proposed typo fix" }] },

    { "id": "claim-27", "type": "claim", "page": 1, "region": 6, "position": 32,
      "topic": "Composite Pattern", "anchor": null, "slide_hint": null,
      "context": "First sentence of the untagged typed block under the red question",
      "format": "text", "input": "typed", "ink": "typed", "source": "ai",
      "is_question": false,
      "quote": "The Composite pattern lets clients treat leaves and composites uniformly.",
      "flags": [] }
  ]
}
```

## Allowed values

| Field | Values |
|---|---|
| `status` | `needs_input`, `final` |
| `type` | `screenshot`, `claim` |
| `kind` (screenshot) | `slide`, `diagram`, `code`, `external` (not lecture material; `note` names the source) |
| `note` (screenshot) | what the screenshot shows; never the user's ink |
| `non_text_ink[].type` (screenshot) | `underline`, `circle`, `box`, `highlight`, `strike`, `tick`, `bar`, `arrow` (only an arrow with no words at either end), `hatching` |
| `non_text_ink[].target` (screenshot) | the printed thing the mark is on or points at |
| `format` (claim) | `text`, `code`, `latex`, `diagram` |
| `input` | `handwritten`, `typed` |
| `ink` | `orange`, `blue`, `red`, `black`, `typed` (extend as needed) |
| `source` (claim, from v1.6) | `handwritten` (handwriting), `ai` (typed; from v1.7 the default for untagged typed text), `external` (typed, in a region that starts with the user's `SRC:` tag, or the user said so). In v1.6 files the default was the other way round: untagged typed = `external`, `AI:` tag = `ai`. |
| `flags[].type` | `unclear_word`, `uncertain_word`, `spelling_fixed`, `unmatched_screenshot`, `diagram`, `code_cut_off` (from v1.8: lines cut off at the screenshot edge), `code_syntax` (from v1.8: the original code itself doesn't parse) |
| `code_text` (code screenshot, from v1.8) | the code exactly as shown, line numbers stripped, `[unclear]` for unreadable tokens |
| `language` (code screenshot, from v1.8) | lower-case language name: `python`, `java`, `c`, `javascript`, … |
| `continues` (code screenshot, from v1.8) | `null`, or the id of an earlier code screenshot this one continues |
| `original` (claim, optional) | the claim as written, present only when `quote` has a typo fix |

## Invariants (checked by the validator)

- IDs unique; `next_id` / `next_seg_id` exceed every existing number; no id in `retired_ids` is in use.
- `position` unique and ascending in array order.
- Every claim's as-written text (`original` if present, else `quote`) is an exact substring of its `(page, region)` raw text.
- `original` (if present) differs from `quote`, has the same number of words, and every changed word is a plain alphabetic word (no `_ . ( )` digits or camelCase), changed by a small edit and not by just adding or removing an ending (s, es, d, ed, ing). It never appears on `code`/`latex`/`diagram` claims. `original` and a `spelling_fixed` flag always go together.
- `status: "final"` has no `unclear_word` flags; `needs_input` has at least one. `uncertain_word` and `spelling_fixed` are silent metadata and never block.
- A quote containing `[unclear]` has an `unclear_word` flag; every flag except `unmatched_screenshot` has a note.
- `anchor` (if set) is a screenshot id, and `slide_hint` equals that screenshot's `slide`.
- Code and external screenshots have `slide: null`; external ones have a `note`. With `--slides`, every non-null `slide` exists in slides.json.
- Every segment has a topic; every image file exists.
- From v1.5: every screenshot has `non_text_ink` (a list, possibly empty). Each entry has exactly `type` (from the list above) and a non-empty `target`, and nothing else. Writing never goes here: readable ink is a claim anchored to the screenshot.
- From v1.8: every `kind: "code"` screenshot has a non-empty `code_text`, a `language` and `continues`; no other screenshot has them. `code_text` doesn't carry editor line numbers (not every non-empty line starts with a number). `continues` names an earlier code screenshot with the same `language`, and no two screenshots continue the same one. `[unclear]` in `code_text` needs an `unclear_word` flag on the screenshot. Python code (joined along `continues`) must parse, unless the chain carries a `code_syntax` flag; code with `[unclear]` is not parsed.
- From v1.6: every claim has a `source`. `input: "handwritten"` ⇔ `source: "handwritten"`; typed claims are `ai` or `external`. Every claim in a region whose raw text starts with `AI:` is `ai`; every claim in a region starting with `SRC:` is `external`. No `quote` starts with either tag.
- With `--prev`: no id that existed before has vanished without being retired; `next_id` never decreases; `status` doesn't go `final` → `pending_review` silently.
