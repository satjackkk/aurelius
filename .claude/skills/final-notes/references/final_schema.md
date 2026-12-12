# final.json schema (v0.1)

final.json is the plan for one lecture's study page. You write it; `scripts/render_final.py` checks it against notes.json and the latest audit and renders `<COURSE>_w<NN>.md`. You never write the markdown yourself.

```json
{
  "schema_version": "0.1",
  "lecture": "SOFT2201-W04",               // must match notes.json
  "title": "Composite and Command",        // after "SOFT2201 · Week 4: "; the lecture's topics, no adjectives
  "intro_gaps": [7, 10],                   // audit gap ranks that belong to no topic (lecture intro, admin-free context)
  "dropped": [                             // junk AI text only, never the user's own notes
    { "id": "claim-49", "reason": "stray typed characters on a code screenshot" }
  ],
  "topics": [
    { "name": "Composite Pattern",         // the topic names from notes.json, in lecture order
      "groups": [
        { "heading": "Why use it",         // a sub-heading by idea; unique within the topic
          "items": [
            { "line": { "prompt": "why:", "claims": ["claim-10", "claim-11"], "seps": [", "] } },
            { "gaps": [1] }
          ] }
      ] }
  ],
  "summary": [                             // one paragraph per topic; empty when there is no audit
    { "heading": "Composite Pattern", "slides": "Slides 18, 29–38", "text": "..." }
  ],
  "summary_close": "..."                   // 1–3 sentences tying the week together, or ""
}
```

## Items

Each item has exactly one of these keys.

| Item | Fields | Renders as |
|---|---|---|
| `line` | `claims` (claim ids, in reading order), optional `prompt`, `after`, `label`, `seps`, `ordered`; optional `children` (items) beside `line` | One bullet. `label` → prompt → the claims' quotes joined by `seps` (default a space) → `after`. Incorrect claims are struck through. Each finding on these claims gets its callout right under the bullet. `ordered: true` numbers the children. |
| `screenshot` | screenshot id, optional `caption` | Slide or diagram: `![[<COURSE>-wNN-<name>.png]]`. Code: a fenced code block from `code_text`, joined along `continues`. |
| `gaps` | list of audit gap ranks | A collapsed "From the slides (not in your notes)" box. |
| `ai` | list of AI claim ids | A collapsed "AI notes (not audited)" box with their quotes. |
| `example` | `language`, `code`, `illustrates` (what it shows, with the slide), optional `requested_by_user` | A collapsed "Agent generated (not from lecture)" box. |

### Line fields

- `claims`: the user's words. Quotes are copied from notes.json by the script, so you never retype them.
- `prompt`: a label the user wrote before an answer ("what:", "pros:", "How does it violate SOLID?"). Shown bold if it ends with ":" or stands alone, else italic. It must appear in the notes' raw text.
- `after`: a label the user wrote after a note ("why?" in "created as an ABC. why?"). Same check.
- `label`: the printed thing a note points at, from the claim's `context` ("class Button", "Receiver", "c.size() for c in self._children"). Shown in code format, then →. Never the user's words and never an explanation.
- `seps`: one separator per pair of claims, taken from how the raw text joins them (", ", " → ", ": ", ". ").

## Rules the script enforces

- notes.json is `final` and at least v1.7; v1.8 if it has code screenshots. The audit is v0.3, for the same lecture, and its quotes still match the notes (otherwise: re-audit).
- Every claim appears exactly once: on a line (handwritten or external), in an `ai` box (AI), or in `dropped` (AI only, with a reason).
- Every screenshot appears exactly once, except code screenshots that continue another one (placing the first shows the whole chain).
- Every audit gap rank is placed exactly once, in a `gaps` item or `intro_gaps`.
- All claims of one finding sit on the same line.
- `prompt` and `after` appear in the user's raw notes.
- An `example` only in a topic with no code screenshot, unless `requested_by_user`; Python examples must parse.
- With an audit: a summary paragraph for every topic, each citing slides. Without an audit: no summary and no gaps.
- Generated text (title, captions, summary) contains none of the no-ai-slop banned words or the "not X, it's Y" pattern.
