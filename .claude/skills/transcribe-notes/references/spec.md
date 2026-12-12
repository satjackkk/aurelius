# spec.json: the transcription in compact form

You write `spec.json`; `scripts/build_notes.py` turns it into notes.json v1.8 (`references/schema.md`) and validates it. Only write what you read from the page: everything derivable is filled in for you.

```json
{
  "course": "SOFT2201", "week": 4,
  "source": { "file": "Week 4 notes.pdf", "header": "Week 4 notes", "timestamp": "17/9/26 8:52 AM", "pages": 1 },
  "regions": [
    { "id": 1, "ink": "orange", "where": "Right of the Composite Pattern slide, arrow from the title",
      "text": "→ useful to use when it requires working with ... hierachy,\nbasically an object that contains nodes and leaf" },
    { "id": 13, "input": "typed", "where": "Yellow-highlighted typed block", "text": "a class needs a defined __init__ method ..." }
  ],
  "items": [
    { "topic": "Composite Pattern" },
    { "shot": "shot01", "name": "s18_composite_pattern", "kind": "slide", "slide_printed": 18,
      "title": "Composite Pattern", "note": "what the slide shows", "ink": [["circle", "c.size() for c in self._children"]] },
    { "r": 1, "q": "useful to use when it requires working with ... hierarchy,", "ctx": "Arrow from the slide title", "anchor": "shot01",
      "orig": "useful to use when it requires working with ... hierachy,", "fix": ["hierachy→hierarchy"],
      "u": [["requires working", "scrawled; could be 'require' / 'work'"]] },
    { "shot": "shot02", "name": "code_composite", "kind": "code", "note": "Python Composite example",
      "code": "from abc import ABC, abstractmethod\n...", "language": "python" },
    { "shot": "shot12", "name": "code_restaurant_2", "kind": "code", "note": "...", "code": "...", "continues": "shot11",
      "flags": [{ "type": "code_cut_off", "text": "", "note": "Ends at line 51 at the page edge" }] }
  ]
}
```

## Regions
`id` (reading order), `ink` (the ink block's colour from prep.md), `where`, `text` (exact, typos kept; a quote must be a substring of it). Typed regions: `"input": "typed"`; no `ink`. `page` only if not 1. A typed region whose text starts with `SRC:` gives its claims `source: external`, `AI:` or no tag gives `ai`.

## Items, in reading order
- `{ "topic": "..." }` starts a topic for the items after it.
- **Screenshot:** `shot` (id from prep.md), `name` (lowercase, underscores; `s<printed no>_<short_name>` or `code_<name>`; saved as `images/w<NN>_<name>.png`), `kind`, `note`; optional `slide_printed`, `slide`, `title`, `deck`, `ink` (`[[type, target], …]` non-text marks only).
  Code: `code` (exact, line numbers stripped), `language`, optional `continues` (an earlier shot id).
- **Claim:** `r` (region id), `q` (quote), `ctx` (where it is / what it points at); optional `anchor` (shot id), `fmt` (`code`, `latex`, `diagram`), `orig` + `fix` (typo fix), `question: true`, `ink` (a line in another colour).
- **Flags shorthand** (any item): `u` uncertain words `[[text, note]]`, `x` unreadable words `[[text, note]]` (put `[unclear]` in the quote), `fix` `["wrong→right"]`, `flags` for any other flag as full objects.

## Filled in for you
Ids (`claim-N`, `seg-N`), positions, page, `input`/`ink`/`source` from the region, `slide_hint` from the anchor, `unmatched_screenshot` (slide or diagram with no number), the `diagram` flag on diagram claims, `next_id`, `next_seg_id`, `status`, and the screenshot files in `images/`.
