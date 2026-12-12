#!/usr/bin/env python3
"""Validate a transcribe-notes notes.json (schema v1.4 to v1.8) and print the review list.

Usage:
  python validate_notes.py <notes.json> [--slides slides.json] [--prev notes_prev.json] [--md review.md]

Exit code 1 on any schema error. With --prev, also checks append-only IDs and
prints only the changed segments."""
import ast, json, os, re, sys

STATUS = {"needs_input", "final"}
FORMAT = {"text", "code", "latex", "diagram"}
KIND = {"slide", "diagram", "code", "external"}
INPUT = {"handwritten", "typed"}
INK = {"orange", "blue", "red", "black", "typed"}
FLAG = {"unclear_word", "uncertain_word", "spelling_fixed", "unmatched_screenshot", "diagram", "code_cut_off", "code_syntax"}
CODE_KEYS = ("code_text", "language", "continues")
INK_MARK = {"underline", "circle", "box", "highlight", "strike", "tick", "bar", "arrow", "hatching"}
SOURCE = {"handwritten", "ai", "external"}
BLOCKING = {"unclear_word"}
ENDINGS = ("s", "es", "d", "ed", "ing")

def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]

def spelling_errors(original, fixed):
    """Return why a spelling fix goes beyond an obvious ordinary-word typo, or []."""
    E = []
    if fixed == original: return ["quote identical to original; drop original"]
    q, s = original.split(), fixed.split()
    if len(q) != len(s): return ["typo fix changes the number of words (only typo fixes allowed)"]
    for a, b in zip(q, s):
        if a == b: continue
        wa, wb = a.strip(".,;:!?\"'"), b.strip(".,;:!?\"'")
        if a.replace(wa, "") != b.replace(wb, ""): E.append(f"'{a}'->'{b}': punctuation changed"); continue
        if not (wa.isalpha() and wb.isalpha()): E.append(f"'{a}'->'{b}': not a plain word (code, name or symbol)"); continue
        if any(c.isupper() for c in wa[1:]): E.append(f"'{a}': camelCase/acronym, not an ordinary word"); continue
        lo, hi = sorted((wa.lower(), wb.lower()), key=len)
        if hi.startswith(lo) and hi[len(lo):] in ENDINGS: E.append(f"'{a}'->'{b}': only an ending changed, that's a different word"); continue
        if lev(wa.lower(), wb.lower()) > max(2, len(wa) // 3): E.append(f"'{a}'->'{b}': too different to be a typo")
    return E
num = lambda i: int(i.split("-")[1])

def validate(doc, base, slides=None):
    E = []
    for k in ("schema_version", "lecture", "status", "next_id", "next_seg_id", "raw_pages", "segments"):
        if k not in doc: E.append(f"missing top-level field '{k}'")
    if E: return E
    if doc["status"] not in STATUS: E.append("bad status")
    has_unclear = any(f.get("type") == "unclear_word" for s in doc["segments"] for f in s.get("flags", []))
    if doc["status"] == "needs_input" and not has_unclear: E.append("status is needs_input but nothing is unreadable; set it to final")
    raw = {(p["page"], r["region"]): r["text"] for p in doc["raw_pages"] for r in p["regions"]}
    segs = doc["segments"]
    ids = [s["id"] for s in segs]
    if len(ids) != len(set(ids)): E.append("duplicate ids")
    retired = set(doc.get("retired_ids", []))
    if retired & set(ids): E.append(f"retired ids in use: {sorted(retired & set(ids))}")
    pos = [s["position"] for s in segs]
    if pos != sorted(set(pos)): E.append("positions must be unique and ascending in array order")
    cl = [num(i) for i in ids + list(retired) if i.startswith("claim-")]
    sg = [num(i) for i in ids + list(retired) if i.startswith("seg-")]
    if cl and doc["next_id"] <= max(cl): E.append("next_id must exceed every claim id (incl. retired)")
    if sg and doc["next_seg_id"] <= max(sg): E.append("next_seg_id must exceed every seg id (incl. retired)")
    shots = {s["id"]: s for s in segs if s["type"] == "screenshot"}
    try: ver = tuple(int(x) for x in str(doc["schema_version"]).split("."))
    except ValueError: ver = (0,); E.append("schema_version must look like 1.6")
    v15, v16, v18 = ver >= (1, 5), ver >= (1, 6), ver >= (1, 8)
    ai_tag = lambda t: t.lstrip().upper().startswith("AI:")
    src_tag = lambda t: t.lstrip().upper().startswith("SRC:")
    for s in segs:
        i = s["id"]
        for f in s.get("flags", []):
            if f.get("type") not in FLAG: E.append(f"{i}: bad flag type {f.get('type')}")
            elif f["type"] != "unmatched_screenshot" and not f.get("note"): E.append(f"{i}: flag without note")
        if not s.get("topic"): E.append(f"{i}: no topic")
        if s["type"] == "screenshot":
            if s.get("kind") not in KIND: E.append(f"{i}: bad kind")
            if not os.path.exists(os.path.join(base, s.get("image", ""))): E.append(f"{i}: image missing ({s.get('image')})")
            if s.get("kind") in ("code", "external") and s.get("slide") is not None: E.append(f"{i}: {s['kind']} screenshots have no slide")
            if s.get("kind") == "external" and not s.get("note"): E.append(f"{i}: external screenshot needs a note naming its source")
            ink = s.get("non_text_ink")
            if ink is None:
                if v15: E.append(f"{i}: missing non_text_ink (use [] if there is no ink)")
            elif not v15: E.append(f"{i}: non_text_ink needs schema_version 1.5")
            elif not isinstance(ink, list): E.append(f"{i}: non_text_ink must be a list")
            else:
                for n, m in enumerate(ink):
                    if not isinstance(m, dict) or set(m) != {"type", "target"}:
                        E.append(f"{i}: non_text_ink[{n}] must have exactly 'type' and 'target' (writing is a claim, not ink)"); continue
                    if m["type"] not in INK_MARK: E.append(f"{i}: non_text_ink[{n}] bad type '{m['type']}'")
                    if not str(m["target"]).strip(): E.append(f"{i}: non_text_ink[{n}] needs a target")
            has_code = [k for k in CODE_KEYS if k in s]
            if s.get("kind") == "code" and v18:
                ct = s.get("code_text")
                if not isinstance(ct, str) or not ct.strip(): E.append(f"{i}: code screenshot needs code_text (the code typed out)")
                else:
                    lines = [l for l in ct.splitlines() if l.strip()]
                    if lines and all(re.match(r"\s*\d+\s", l) or re.fullmatch(r"\s*\d+", l) for l in lines):
                        E.append(f"{i}: code_text still carries the editor's line numbers; strip them")
                    if "[unclear]" in ct and not any(f.get("type") == "unclear_word" for f in s.get("flags", [])):
                        E.append(f"{i}: code_text contains [unclear] but has no unclear_word flag")
                if not isinstance(s.get("language"), str) or not s.get("language", "").strip() or s["language"] != s["language"].lower():
                    E.append(f"{i}: code screenshot needs a lower-case language")
                if "continues" not in s: E.append(f"{i}: code screenshot needs continues (null if it starts its own code)")
            elif has_code and (s.get("kind") != "code" or not v18):
                E.append(f"{i}: {', '.join(has_code)} only on code screenshots, from schema_version 1.8")
            if doc["status"] == "final" and any(f.get("type") in BLOCKING for f in s.get("flags", [])):
                E.append(f"{i}: status is final but something in the screenshot is still unreadable")
            if slides is not None and s.get("slide") is not None and s["slide"] not in slides:
                E.append(f"{i}: slide {s['slide']} not in slides.json")
        elif s["type"] == "claim":
            if s.get("format") not in FORMAT: E.append(f"{i}: bad format")
            if s.get("input") not in INPUT: E.append(f"{i}: bad input")
            if s.get("ink") not in INK: E.append(f"{i}: bad ink")
            if not s.get("quote"): E.append(f"{i}: empty quote")
            src = s.get("source")
            if src is None:
                if v16: E.append(f"{i}: missing source (handwritten, ai or external)")
            elif not v16: E.append(f"{i}: source needs schema_version 1.6")
            elif src not in SOURCE: E.append(f"{i}: bad source '{src}'")
            elif (s.get("input") == "handwritten") != (src == "handwritten"):
                E.append(f"{i}: handwritten input must have source handwritten, and typed input must be ai or external")
            elif src != "ai" and ai_tag(raw.get((s.get("page"), s.get("region")), "")):
                E.append(f"{i}: its region starts with the AI: tag, so source must be ai")
            elif src != "external" and src_tag(raw.get((s.get("page"), s.get("region")), "")):
                E.append(f"{i}: its region starts with the SRC: tag, so source must be external")
            if v16 and (ai_tag(s.get("quote", "")) or src_tag(s.get("quote", ""))):
                E.append(f"{i}: the AI:/SRC: tag is a marker, not part of the quote")
            text = raw.get((s.get("page"), s.get("region")))
            as_written = s.get("original", s.get("quote"))
            if text is None: E.append(f"{i}: page/region not in raw_pages")
            elif as_written and as_written not in text:
                E.append(f"{i}: {'original' if 'original' in s else 'quote'} is NOT an exact substring of its raw region")
            if "[unclear]" in s.get("quote", "") and not any(f["type"] == "unclear_word" for f in s.get("flags", [])):
                E.append(f"{i}: contains [unclear] but has no unclear_word flag")
            ftypes = {f["type"] for f in s.get("flags", [])}
            if "spelling" in s: E.append(f"{i}: 'spelling' is obsolete (v1.3): put the fix in quote and the as-written text in original")
            if "original" in s:
                if s.get("format") != "text": E.append(f"{i}: typo fixes only allowed on text claims")
                else: E += [f"{i}: {e}" for e in spelling_errors(s["original"], s.get("quote", ""))]
                if "spelling_fixed" not in ftypes: E.append(f"{i}: has original but no spelling_fixed flag")
            elif "spelling_fixed" in ftypes: E.append(f"{i}: spelling_fixed flag but no original")
            if doc["status"] == "final" and ftypes & BLOCKING: E.append(f"{i}: status is final but a word is still unreadable")
            if s.get("format") == "diagram" and not any(f["type"] == "diagram" for f in s.get("flags", [])):
                E.append(f"{i}: diagram claims must carry a diagram flag")
            a = s.get("anchor")
            if a is not None and a not in shots: E.append(f"{i}: anchor {a} is not a screenshot")
            elif s.get("slide_hint") != (shots[a]["slide"] if a else None): E.append(f"{i}: slide_hint must equal its anchor's slide")
        else:
            E.append(f"{i}: unknown type {s.get('type')}")
    if v18: E += code_chains(segs)
    return E

def code_chains(segs):
    """Check continues links, then parse Python code joined along them (ast only; nothing runs)."""
    E, code = [], [s for s in segs if s["type"] == "screenshot" and s.get("kind") == "code" and isinstance(s.get("code_text"), str)]
    order = {s["id"]: n for n, s in enumerate(segs)}
    by_id = {s["id"]: s for s in code}
    taken = {}
    for s in code:
        c = s.get("continues")
        if c is None: continue
        if c not in by_id: E.append(f"{s['id']}: continues {c}, which is not a code screenshot"); continue
        if order[c] >= order[s["id"]]: E.append(f"{s['id']}: continues {c}, which comes after it")
        if by_id[c].get("language") != s.get("language"): E.append(f"{s['id']}: continues {c} but the language differs")
        if c in taken: E.append(f"{s['id']} and {taken[c]} both continue {c}")
        taken[c] = s["id"]
    if E: return E
    nxt = {s["continues"]: s for s in code if s.get("continues")}
    for head in (s for s in code if s.get("continues") is None):
        chain, cur = [head], head
        while cur["id"] in nxt and len(chain) <= len(code): cur = nxt[cur["id"]]; chain.append(cur)
        ids = " + ".join(c["id"] for c in chain)
        if head.get("language") != "python": continue
        text = "\n".join(c["code_text"].rstrip("\n") for c in chain) + "\n"
        if "[unclear]" in text: continue
        flagged = any(f.get("type") == "code_syntax" for c in chain for f in c.get("flags", []))
        try:
            ast.parse(text)
            if flagged: E.append(f"{ids}: has a code_syntax flag but the code parses; remove the flag")
        except SyntaxError as e:
            if not flagged:
                E.append(f"{ids}: Python doesn't parse (line {e.lineno} of the joined code: {e.msg}). Re-read the image; if the original really has this error, add a code_syntax flag")
    return E

def check_prev(doc, prev):
    E = []
    old = {s["id"] for s in prev["segments"]}
    now = {s["id"] for s in doc["segments"]} | set(doc.get("retired_ids", []))
    gone = old - now
    if gone: E.append(f"ids vanished without being retired: {sorted(gone, key=num)}")
    if doc["next_id"] < prev["next_id"] or doc["next_seg_id"] < prev["next_seg_id"]: E.append("next_id / next_seg_id decreased")
    if prev["status"] == "final" and doc["status"] != "final": E.append("status went final -> needs_input; only a new [unclear] from a re-scan may do that")
    return E

def diff(doc, prev):
    o = {s["id"]: s for s in prev["segments"]}; n = {s["id"]: s for s in doc["segments"]}
    out = []
    for i in sorted(set(o) | set(n), key=lambda x: (x.split("-")[0], num(x))):
        if i not in n: out.append(f"- {i} retired: \"{o[i].get('quote', o[i].get('image'))}\"")
        elif i not in o: out.append(f"+ {i} new: \"{n[i].get('quote', n[i].get('image'))}\"")
        elif o[i] != n[i]:
            a, b = o[i].get("quote"), n[i].get("quote")
            out.append(f"~ {i}: \"{a}\" -> \"{b}\"" if a != b else f"~ {i}: metadata changed")
    return out

def review(doc):
    """Only unreadable words go to the user. Other flags are silent metadata."""
    out = []
    for s in doc["segments"]:
        for f in s.get("flags", []):
            if f["type"] == "unclear_word":
                what = s.get("quote") if s["type"] == "claim" else f"code in {s.get('image')}"
                out.append(f"{s['id']}: \"{what}\" ({f.get('note') or 'no candidates'})")
    return out

def silent(doc):
    from collections import Counter
    return Counter(f["type"] for s in doc["segments"] for f in s.get("flags", []) if f["type"] != "unclear_word")

def readable(doc):
    segs = doc["segments"]
    L = [f"# {doc['lecture']} transcription ({doc['status']})", "", "## Unreadable words"]
    L += [f"- {r}" for r in review(doc)] or ["- None"]
    L += ["", "Marks: ~ uncertain reading (not checked by you) · ✎ typo fixed (as written shown after) · ❓ question · 🤖 AI-tagged (auditor skips)"]
    L += ["", f"## All segments ({sum(s['type']=='claim' for s in segs)} claims, {sum(s['type']=='screenshot' for s in segs)} screenshots)"]
    topic = object()
    for s in segs:
        if s["topic"] != topic: topic = s["topic"]; L += ["", f"### {topic}"]
        if s["type"] == "screenshot":
            lab = f"slide {s['slide']}" if s.get("slide") else f"printed {s['slide_printed']}" if s.get("slide_printed") else s["kind"]
            L.append(f"- **{s['id']}** screenshot ({lab}): {s.get('title') or s.get('note') or ''}")
            if s.get("non_text_ink"):
                L.append("  - ink: " + "; ".join(f"{m['type']} → {m['target']}" for m in s["non_text_ink"]))
            if s.get("code_text"):
                if s.get("continues"): L.append(f"  - continues {s['continues']}")
                L += ["", f"  ```{s.get('language', '')}"] + [f"  {l}" if l else "" for l in s["code_text"].rstrip("\n").splitlines()] + ["  ```", ""]
        else:
            ft = {f["type"] for f in s.get("flags", [])}
            m = (" 🤖" if s.get("source") == "ai" else "") + (" ❓" if s["is_question"] else "") + (" ~" if "uncertain_word" in ft else "") + (" ✎" if "spelling_fixed" in ft else "")
            orig = f"  (written: \"{s['original']}\")" if s.get("original") else ""
            L.append(f"  - {s['id']}{m} ({s['ink']}): \"{s['quote']}\"{orig}  _{s['context']}_")
    return "\n".join(L)

if __name__ == "__main__":
    a = sys.argv
    if len(a) < 2: print(__doc__); sys.exit(2)
    path = a[1]; doc = json.load(open(path))
    arg = lambda k: a[a.index(k) + 1] if k in a else None
    slides = {s["slide"] for s in json.load(open(arg("--slides")))["slides"]} if arg("--slides") else None
    E = validate(doc, os.path.dirname(os.path.abspath(path)), slides)
    prev = json.load(open(arg("--prev"))) if arg("--prev") else None
    if prev and not E: E += check_prev(doc, prev)
    if E:
        print("SCHEMA ERRORS"); [print(" -", e) for e in E]; sys.exit(1)
    segs = doc["segments"]
    n_ai = sum(s.get("source") == "ai" for s in segs)
    ai_txt = f" ({n_ai} ai, skipped by the auditor)" if any("source" in s for s in segs) else " (no source field: pre-1.6)"
    print(f"Schema OK: {sum(s['type']=='claim' for s in segs)} claims{ai_txt}, {sum(s['type']=='screenshot' for s in segs)} screenshots, status={doc['status']}")
    if prev:
        print("\nChanged:"); [print(" ", d) for d in diff(doc, prev) or ["(nothing)"]]
    print("\nUnreadable (ask the user):"); [print(" -", r) for r in review(doc) or ["None"]]
    print("Silent flags (not shown to the user):", dict(silent(doc)) or "none")
    if arg("--md"): open(arg("--md"), "w").write(readable(doc))
