"""What the user sees from a notes.json: unreadable words, silent flag counts, a diff after a fix,
and the readable notes_review.md listing. No validation here (that's notes_rules.py)."""
from collections import Counter
from notes_rules import num, flag_types

MARKS = (("ai", " 🤖"), ("question", " ❓"), ("uncertain_word", " ~"), ("spelling_fixed", " ✎"))

def review(doc):
    """Only unreadable words go to the user. Other flags are silent metadata."""
    out = []
    for s in doc["segments"]:
        what = s.get("quote") if s["type"] == "claim" else f"code in {s.get('image')}"
        out += [f"{s['id']}: \"{what}\" ({f.get('note') or 'no candidates'})" for f in s.get("flags", []) if f["type"] == "unclear_word"]
    return out

def silent(doc):
    return Counter(f["type"] for s in doc["segments"] for f in s.get("flags", []) if f["type"] != "unclear_word")

def diff(doc, prev):
    o = {s["id"]: s for s in prev["segments"]}; n = {s["id"]: s for s in doc["segments"]}
    label = lambda s: s.get("quote", s.get("image"))
    out = []
    for i in sorted(set(o) | set(n), key=lambda x: (x.split("-")[0], num(x))):
        if i not in n: out.append(f"- {i} retired: \"{label(o[i])}\"")
        elif i not in o: out.append(f"+ {i} new: \"{label(n[i])}\"")
        elif o[i] != n[i]:
            a, b = o[i].get("quote"), n[i].get("quote")
            out.append(f"~ {i}: \"{a}\" -> \"{b}\"" if a != b else f"~ {i}: metadata changed")
    return out

def screenshot_lines(s):
    lab = f"slide {s['slide']}" if s.get("slide") else f"printed {s['slide_printed']}" if s.get("slide_printed") else s["kind"]
    L = [f"- **{s['id']}** screenshot ({lab}): {s.get('title') or s.get('note') or ''}"]
    if s.get("non_text_ink"):
        L.append("  - ink: " + "; ".join(f"{m['type']} → {m['target']}" for m in s["non_text_ink"]))
    if s.get("code_text"):
        if s.get("continues"): L.append(f"  - continues {s['continues']}")
        L += ["", f"  ```{s.get('language', '')}"] + [f"  {l}" if l else "" for l in s["code_text"].rstrip("\n").splitlines()] + ["  ```", ""]
    return L

def claim_line(s):
    marks = flag_types(s) | ({"ai"} if s.get("source") == "ai" else set()) | ({"question"} if s["is_question"] else set())
    m = "".join(sym for key, sym in MARKS if key in marks)
    orig = f"  (written: \"{s['original']}\")" if s.get("original") else ""
    return [f"  - {s['id']}{m} ({s['ink']}): \"{s['quote']}\"{orig}  _{s['context']}_"]

def readable(doc):
    segs = doc["segments"]
    n_claims = sum(s["type"] == "claim" for s in segs)
    L = [f"# {doc['lecture']} transcription ({doc['status']})", "", "## Unreadable words"]
    L += [f"- {r}" for r in review(doc)] or ["- None"]
    L += ["", "Marks: ~ uncertain reading (not checked by you) · ✎ typo fixed (as written shown after) · ❓ question · 🤖 AI-tagged (auditor skips)"]
    L += ["", f"## All segments ({n_claims} claims, {len(segs) - n_claims} screenshots)"]
    topic = object()
    for s in segs:
        if s["topic"] != topic: topic = s["topic"]; L += ["", f"### {topic}"]
        L += screenshot_lines(s) if s["type"] == "screenshot" else claim_line(s)
    return "\n".join(L)
