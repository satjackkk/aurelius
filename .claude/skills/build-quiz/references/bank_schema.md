# quiz_bank.json schema (v0.1)

One bank per lecture week, written by build-quiz into the lecture folder and published to `<vault root>\<COURSE>\quiz_bank\w<NN>.json`. The quiz plugin reads it; it never writes it. Answers live in the plugin's log, keyed by concept and version id, so **ids are forever** and **a version never changes once written**.

```json
{
  "schema_version": "0.1",
  "course": "COMP2022",
  "week": "w12",
  "page": "w12_undecidability",              // vault page name, no .md: links are [[page#Topic#Heading]]
  "built": "2026-12-16",                     // date of the last write
  "sources": { "page": "COMP2022_w12.md", "audit": "audit.json", "notes": "notes.json" },
  "skipped_sections": [                      // page sections deliberately without concepts
    { "topic": "Encoding Machines as Inputs", "heading": "Machines as strings", "hash": "3f9a…", "reason": "slide image only, nothing to test" }
  ],
  "tutorials": [
    { "id": "T12", "file": "tut12.pdf", "hash": "…", "has_solutions": true }
  ],
  "concepts": [
    {
      "id": "COMP2022_w12_c03",
      "title": "Decidable languages",          // short name shown in summaries
      "status": "active",                     // active | retired
      "source": "lecture",                    // lecture | tutorial
      "section": { "topic": "Encoding Machines as Inputs", "heading": "Decidable", "hash": "a1b2…" },
      "tutorial": null,                       // tutorial concepts: { "id": "T12", "question": "Q3" }; section may then be null
      "links": [],                            // tutorial concept → lecture concept ids it practises
      "findings": ["f-1"],                    // audit finding ids this concept covers
      "gaps": [],                             // audit gap ranks this concept covers
      "weak": true,                           // true when it covers an incorrect/imprecise/unfinished finding or a gap
      "level_reset": null,                    // date: the plugin ignores difficulty history before it (set on regeneration)
      "versions": [
        {
          "id": "COMP2022_w12_c03_v1",
          "level": "easy",                    // easy | medium | hard
          "status": "active",                 // active | flagged | retired
          "added": "2026-12-16",
          "stem": "Which of these can be decidable?",
          "code": null,                       // or { "language": "python", "text": "…" }
          "options": [
            { "text": "A language", "correct": true, "why": "Decidability is a property of a language: some TM decides membership in it." },
            { "text": "A single string", "correct": false, "why": "A string is in a language or not; it isn't decidable on its own.", "from_finding": "f-1" },
            { "text": "A single run of a TM", "correct": false, "why": "A run halts or not; decidability is about a whole language." },
            { "text": "A transition function", "correct": false, "why": "That's part of a TM, not something decided." }
          ],
          "cite": "p.3, p.15",                 // slides (p.15, 4A p.12) or tutorial (T12 Q3)
          "agent_solved": false               // tutorial versions whose key Claude worked out (no solutions)
        }
      ]
    }
  ],
  "retired_ids": []                          // concept ids retired by rebuilds (also kept in concepts with status retired)
}
```

## Fields

- **Concept ids** `<COURSE>_w<NN>_cNN`, **version ids** `<concept id>_vN`. Numbers only grow; a retired id is never reused.
- **section.hash** is the hash `page_sections.py` prints for that section. It is how a rebuild knows the section changed.
- **from_finding** (wrong options only) marks a distractor taken from my own audited mistake.
- **level_reset**: set to today when a changed section's versions are regenerated; the concept starts again at medium.

## Rules the validator enforces

- Course, week and page name match the lecture folder; ids follow the patterns and are unique.
- Every active concept's section exists on the page, with the hash the page has now (else: rebuild that concept).
- Every page section (except the week summary) is covered by an active concept or listed in `skipped_sections` with its current hash.
- Every audit finding (except `cannot_verify`) and every gap is covered by at least one active concept; covered ones make the concept `weak`.
- Active versions per active concept: lecture concepts ≥1 easy, ≥1 medium, ≥1 hard; weak ones ≥2 easy, ≥1 medium, ≥1 hard; tutorial concepts ≥1 medium, ≥1 hard.
- Each version: a stem, exactly 4 options, exactly 1 correct, no duplicate options, a `why` on every option, no "all/none of the above", `from_finding` only on wrong options and only naming a real finding.
- `agent_solved` only on tutorial concepts; tutorial concepts name a tutorial listed in `tutorials`.
- With `--prev`: every earlier concept and version id is still there, every earlier version is unchanged (except `status`), and retired concepts stay retired.

Warnings (not errors): the correct option is much longer than every wrong one; a version has no `cite`.
