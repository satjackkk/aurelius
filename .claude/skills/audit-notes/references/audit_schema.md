# audit.json schema (v0.4)

v0.4 adds several slide decks per audit (a combined week) and the `p.N` reference form. A v0.3 file (one deck as an object, `slide N` refs) still validates.

```json
{
  "schema_version": "0.4",
  "lecture": "COMP2022-W11",
  "course": "COMP2022",
  "week": 11,
  "notes_file": "notes.json",
  "notes_schema_version": "1.5",          // copied from notes.json

  "sources": {
    "slides": [                            // one entry per deck; a single deck may also be a plain object without label
      { "label": "11A", "file": "week 11A -- Computational NTMS.pdf", "numbering": "printed", "has_lecturer_ink": true,
        "slide_map": { "1": null, "2": 1, "3": 2, "…": "…", "37": 32 } },   // PDF page -> printed number
      { "label": "11B", "file": "week 11B -- Complexity classes.pdf", "numbering": "printed", "has_lecturer_ink": false,
        "slide_map": { "1": 1, "…": "…" } }
    ],
    "transcript": null                     // or { "file": "..." }
  },

  "summary": {
    "claims_total": 138,                   // claims in notes.json
    "claims_audited": 138,                 // claims_total minus ai claims
    "clean": 122,                          // audited claims that appear in no finding
    "incorrect": 4,                        // number of findings with each verdict
    "imprecise": 7,
    "unfinished": 2,
    "cannot_verify": 0,
    "skipped": { "ai_claims": 0, "screenshots": 13, "non_text_ink": 0 }
  },

  "findings": [
    {
      "id": "f-1",
      "claim_ids": ["claim-34", "claim-35", "claim-36"],
      "quote": "Upper bound (O): T(n) never grows faster than g(n). → g(n) grows faster → at most",
      "verdict": "incorrect",
      "severity": "high",
      "issue": "\"g(n) grows faster\" is wrong. O allows the same growth rate (3n = O(n)).",
      "correct_per_source": "T(n) = O(g(n)) means T grows no faster than g, up to a constant factor.",
      "evidence": [
        { "type": "external", "ref": "https://...", "title": "..." }
      ],
      "contradicts_claims": []
    }
  ],

  "verified_off_slide": [
    {
      "claim_ids": ["claim-75", "claim-76", "claim-77", "claim-78"],
      "quote": "computation tree has at most depth t(n) …",
      "evidence": [ { "type": "external", "ref": "https://...", "title": "..." } ]
    }
  ],

  "gaps": [
    { "rank": 1, "slides": ["11A p.29"], "summary": "P ⊆ NP ⊆ EXP …", "evidence_type": "slide_text" }
  ]
}
```

## Allowed values

| Field | Values |
|---|---|
| `findings[].verdict` | `incorrect`, `imprecise`, `unfinished`, `cannot_verify` |
| `findings[].severity` | `high`, `medium`, `low` |
| `evidence[].type`, `gaps[].evidence_type` | `slide_text`, `slide_ink`, `transcript`, `external` |
| `evidence[].ref` | for slide types: `"<label> p.N"` or `"<label> pp.N–M"` (printed numbers) with several decks, `"p.N"` (or legacy `"slide N"`) with one; the file and a timestamp or line for `transcript`; an `http(s)` URL for `external` |
| `evidence[].title` | required for `external` |
| `evidence[].note` | optional, e.g. `"ink only"`, `"lecturer circled option 4"` |

## Invariants (checked by the validator)

- Every `claim_ids` entry is a claim in notes.json and is not `source: "ai"`. Each claim is in at most one finding and never in both a finding and `verified_off_slide`.
- `quote` contains each of its claims' quotes verbatim, in `claim_ids` order.
- Every finding has a non-empty `issue`, `correct_per_source` (except `cannot_verify`) and at least one evidence item. `contradicts_claims` lists only claims that exist.
- `external` evidence has an `http(s)` URL and a title, and the URL is not Wikipedia or another wiki. `slide_text`/`slide_ink` refs look like `3A p.N` / `3A pp.N–M` (label required with several decks; `p.N` or `slide N` with one), the label is a deck in `sources.slides`, and N (and M) are printed numbers in that deck's `slide_map`. Deck labels are unique. The same check applies to gap slide refs.
- `verified_off_slide` evidence is `transcript` or `external` only. If it were on a slide, it wouldn't be off-slide.
- A gap can't name a slide that's pasted into the notes as a `slide`/`diagram` screenshot (by `slide_printed`, and by the screenshot's `deck` when there are several decks), unless it has `"screenshot_partial": true` (only part of the slide was pasted, and the gap is the missing part).
- At most 10 gaps; ranks run 1..n with no repeats; each gap names at least one slide (or a transcript ref) and has a summary.
- The summary counts match notes.json and the findings: `claims_total`, `skipped.ai_claims`, `skipped.screenshots`, `skipped.non_text_ink` (total ink marks), `claims_audited`, `clean`, and the per-verdict counts.
- Finding ids are `f-1`, `f-2`, … in order, with no repeats.
