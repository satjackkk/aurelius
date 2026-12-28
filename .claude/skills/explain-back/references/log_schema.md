# Explain lines in answers.jsonl

One line per finished concept, in the same file as the plugin's `answer` lines. Written only by `log_explain.py`; never edited.

```json
{"type": "explain", "v": 1, "ts": "2026-12-28T03:10:00.000Z", "session": "ex1a2b3c4d",
 "course": "COMP2022", "week": "w12", "concept": "COMP2022_w12_c06",
 "attempts": 2, "outcome": "passed", "rating": "good",
 "missed": [{"id": "p4", "text": "Flipping works because D always halts with an answer", "cite": "p.15"}],
 "wrong_claims": [], "explanation": "..."}
```

| Field | Meaning |
|---|---|
| `attempts` | opening explanation + follow-ups (1–4); the scratch explanation after teaching isn't counted |
| `outcome` | `passed` (without teaching) or `taught` (needed teaching, then explained it from scratch) |
| `rating` | the FSRS rating: passed with 0 follow-ups `easy`, 1 `good`, 2–3 `hard`; taught `again` |
| `missed` | points the opening explanation left out, copied in full so later checklist changes don't matter |
| `wrong_claims` | wrong things the user said, one short sentence each |
| `explanation` | the explanation that passed: their answers joined together, or the scratch explanation after teaching |
