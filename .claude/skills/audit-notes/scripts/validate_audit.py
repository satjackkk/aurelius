#!/usr/bin/env python3
"""Validate an audit-notes audit.json against its notes.json and render audit.md.

Usage:
  python validate_audit.py <audit.json> <notes.json> [--md audit.md]

Exit code 1 on any error."""
import json, re, sys

VERDICT = ["incorrect", "imprecise", "unfinished", "cannot_verify"]
SEVERITY = {"high", "medium", "low"}
EV_TYPE = {"slide_text", "slide_ink", "transcript", "external"}
SLIDE_REF = re.compile(r"^slides? (?P<a>\d+)(?:[–-](?P<b>\d+))?$")  # one deck, legacy form
PAGE_REF = re.compile(r"^(?:(?P<label>\S+)\s+)?pp?\.\s?(?P<a>\d+)(?:[–-](?P<b>\d+))?$")  # "4A p.12", "4B pp.3–5", "p.12"

def claims_of(notes):
    return {s["id"]: s for s in notes["segments"] if s["type"] == "claim"}

def is_ai(c):
    return c.get("source") == "ai"

BANNED = re.compile(r"https?://([a-z0-9-]+\.)*(wikipedia\.org|wikiwand\.com|wikibooks\.org|fandom\.com)\b|https?://[^/]*wiki", re.I)
PRINTED = None  # {deck label or None: set of printed numbers}, from sources.slides

def decks_of(slides):
    """sources.slides is one deck (dict) or a list of decks, each with a label ("4A") and its slide_map."""
    if isinstance(slides, dict): return [slides]
    return slides if isinstance(slides, list) else []

def parse_ref(ref):
    """Return (label, [numbers]) for a slide ref, or None if it isn't one."""
    m = SLIDE_REF.match(ref) or PAGE_REF.match(ref)
    if not m: return None
    label = m.groupdict().get("label")
    return label, [int(x) for x in (m.group("a"), m.group("b")) if x]

def check_slide_ref(where, ref, E):
    p = parse_ref(ref)
    multi = PRINTED is not None and len(PRINTED) > 1
    if not p:
        E.append(f"{where}: slide ref must look like " + ("'4A p.12' (lecture label + printed number)" if multi else "'p.12' or 'slide 12' (printed number)")); return
    label, nums = p
    if PRINTED is None: return
    if multi and label is None: E.append(f"{where}: several slide decks, so name the lecture: '{'/'.join(PRINTED)} p.N'"); return
    key = label if multi else next(iter(PRINTED))
    if label is not None and key not in PRINTED: E.append(f"{where}: no slide deck labelled '{label}' (have {', '.join(str(k) for k in PRINTED)})"); return
    for n in nums:
        if n not in PRINTED[key]: E.append(f"{where}: {label + ' ' if label else ''}p.{n} is not a printed number in that deck's slide_map")

def check_evidence(where, evs, E, allowed=EV_TYPE):
    if not evs: E.append(f"{where}: needs at least one evidence item"); return
    for n, e in enumerate(evs):
        t, ref = e.get("type"), str(e.get("ref", "")).strip()
        w = f"{where}.evidence[{n}]"
        if t not in allowed: E.append(f"{w}: type '{t}' not allowed here ({', '.join(sorted(allowed))})"); continue
        if not ref: E.append(f"{w}: empty ref")
        elif t == "external":
            if not re.match(r"^https?://\S+$", ref): E.append(f"{w}: external evidence needs a real http(s) URL")
            elif BANNED.search(ref): E.append(f"{w}: Wikipedia and other wikis aren't allowed as sources")
            if not str(e.get("title", "")).strip(): E.append(f"{w}: external evidence needs a title")
        elif t in ("slide_text", "slide_ink"): check_slide_ref(w, ref, E)

def check_quote(where, ids, quote, cl, E):
    pos = 0
    for i in ids:
        q = cl[i].get("quote", "")
        k = quote.find(q, pos)
        if k < 0: E.append(f"{where}: quote must contain {i}'s quote verbatim and in order: \"{q}\""); return
        pos = k + len(q)

def validate(a, notes):
    E = []
    for k in ("schema_version", "lecture", "sources", "summary", "findings", "verified_off_slide", "gaps"):
        if k not in a: E.append(f"missing top-level field '{k}'")
    if E: return E
    global PRINTED
    decks = decks_of(a["sources"].get("slides"))
    PRINTED = {}
    if not decks: E.append("sources.slides is missing (one deck, or a list of decks with labels)")
    for d in decks:
        sm = d.get("slide_map")
        if len(decks) > 1 and not str(d.get("label") or "").strip(): E.append(f"slide deck {d.get('file')}: needs a label like '4A'")
        if not isinstance(sm, dict) or not sm: E.append(f"slide deck {d.get('label') or d.get('file')}: slide_map is missing (PDF page -> printed number)")
        else: PRINTED[d.get("label") if len(decks) > 1 else None] = {v for v in sm.values() if isinstance(v, int)}
    if len(decks) > 1 and len(PRINTED) != len(decks): E.append("slide deck labels must be unique")
    if not PRINTED: PRINTED = None
    cl = claims_of(notes)
    seen = {}
    for n, f in enumerate(a["findings"], 1):
        fid = f.get("id", f"findings[{n-1}]")
        if fid != f"f-{n}": E.append(f"{fid}: finding ids must run f-1, f-2, … in order (expected f-{n})")
        if f.get("verdict") not in VERDICT: E.append(f"{fid}: bad verdict '{f.get('verdict')}'")
        if f.get("severity") not in SEVERITY: E.append(f"{fid}: bad severity '{f.get('severity')}'")
        ids = f.get("claim_ids") or []
        if not ids: E.append(f"{fid}: no claim_ids"); continue
        bad = [i for i in ids if i not in cl]
        if bad: E.append(f"{fid}: not claims in notes.json: {bad}"); continue
        for i in ids:
            if is_ai(cl[i]): E.append(f"{fid}: {i} is source ai and must be skipped, not audited")
            if i in seen: E.append(f"{fid}: {i} is already in {seen[i]}")
            seen[i] = fid
        check_quote(fid, ids, f.get("quote", ""), cl, E)
        if not str(f.get("issue", "")).strip(): E.append(f"{fid}: empty issue")
        if f.get("verdict") != "cannot_verify" and not str(f.get("correct_per_source", "")).strip():
            E.append(f"{fid}: needs correct_per_source")
        if re.match(r"^\s*fix\b", str(f.get("correct_per_source", "")), re.I):
            E.append(f"{fid}: correct_per_source states what the source says; it isn't an instruction to fix the notes")
        for c in f.get("contradicts_claims", []):
            if c not in cl: E.append(f"{fid}: contradicts_claims has unknown {c}")
        check_evidence(fid, f.get("evidence"), E)
    for n, v in enumerate(a["verified_off_slide"]):
        w = f"verified_off_slide[{n}]"
        ids = v.get("claim_ids") or []
        bad = [i for i in ids if i not in cl]
        if not ids or bad: E.append(f"{w}: claim_ids missing or unknown {bad}"); continue
        for i in ids:
            if i in seen and seen[i].startswith("f-"): E.append(f"{w}: {i} is also in finding {seen[i]}")
            if is_ai(cl[i]): E.append(f"{w}: {i} is source ai and must be skipped")
        check_quote(w, ids, v.get("quote", ""), cl, E)
        check_evidence(w, v.get("evidence"), E, allowed={"transcript", "external"})
    multi = PRINTED is not None and len(PRINTED) > 1
    pasted = {(x.get("deck") if multi else None, int(x["slide_printed"])) for x in notes["segments"] if x["type"] == "screenshot"
              and x.get("kind") in ("slide", "diagram") and str(x.get("slide_printed") or "").isdigit()}
    g = a["gaps"]
    if len(g) > 10: E.append(f"{len(g)} gaps; at most 10")
    if sorted(x.get("rank") for x in g) != list(range(1, len(g) + 1)): E.append("gap ranks must run 1..n with no repeats")
    for x in g:
        w = f"gap {x.get('rank')}"
        if not x.get("slides"): E.append(f"{w}: name at least one slide")
        for r in x.get("slides", []):
            if x.get("evidence_type") == "transcript": continue
            check_slide_ref(w, r, E)
            p = parse_ref(r)
            if not p: continue
            label = p[0] if multi else None  # a pasted slide with no deck label can't be matched when there are several decks
            for n in p[1]:
                if (label, n) in pasted and not x.get("screenshot_partial"):
                    E.append(f"{w}: {r} is pasted in the notes as a screenshot, so it's covered (set screenshot_partial: true only if part of it is missing)")
        if not str(x.get("summary", "")).strip(): E.append(f"{w}: empty summary")
        if x.get("evidence_type") not in EV_TYPE - {"external"}: E.append(f"{w}: evidence_type must be slide_text, slide_ink or transcript")
    # summary counts
    s, sk = a["summary"], a["summary"].get("skipped", {})
    n_ai = sum(is_ai(c) for c in cl.values())
    shots = [x for x in notes["segments"] if x["type"] == "screenshot"]
    in_findings = {i for i, fid in seen.items()}
    want = {
        "claims_total": len(cl), "claims_audited": len(cl) - n_ai,
        "clean": len(cl) - n_ai - len(in_findings),
        **{v: sum(f.get("verdict") == v for f in a["findings"]) for v in VERDICT},
    }
    for k, v in want.items():
        if s.get(k) != v: E.append(f"summary.{k} is {s.get(k)}, should be {v}")
    want_sk = {"ai_claims": n_ai, "screenshots": len(shots), "non_text_ink": sum(len(x.get("non_text_ink") or []) for x in shots)}
    for k, v in want_sk.items():
        if sk.get(k) != v: E.append(f"summary.skipped.{k} is {sk.get(k)}, should be {v}")
    return E

def ev_txt(evs):
    out = []
    for e in evs:
        t = e["type"].replace("_", " ")
        ref = f"[{e.get('title') or e['ref']}]({e['ref']})" if e["type"] == "external" else e["ref"]
        out.append(f"{t}: {ref}" + (f" ({e['note']})" if e.get("note") else ""))
    return "; ".join(out)

def render(a):
    s, sk = a["summary"], a["summary"]["skipped"]
    tr = a["sources"].get("transcript")
    L = [f"# {a['lecture']} audit", "",
         "Sources: slides " + ", ".join((f"{d['label']} " if d.get("label") else "") + f"`{d['file']}`" for d in decks_of(a["sources"]["slides"]))
         + (", lecturer ink included" if any(d.get("has_lecturer_ink") for d in decks_of(a["sources"]["slides"])) else "")
         + (f"; transcript `{tr['file']}`" if tr else "; no transcript") + ". Slide numbers are the printed ones.",
         "Report only: notes.json is not changed.", "",
         f"**{s['clean']} / {s['claims_audited']} audited claims clean · {s['incorrect']} incorrect · {s['imprecise']} imprecise · "
         f"{s['unfinished']} unfinished · {s['cannot_verify']} can't verify** · skipped: {sk['ai_claims']} AI claims, "
         f"{sk['screenshots']} screenshots, {sk['non_text_ink']} ink marks", ""]
    titles = {"incorrect": "Incorrect", "imprecise": "Imprecise", "unfinished": "Unfinished", "cannot_verify": "Can't verify"}
    for v in VERDICT:
        fs = [f for f in a["findings"] if f["verdict"] == v]
        if not fs: continue
        L += ["---", "", f"## {titles[v]}", ""]
        for f in fs:
            ids = ", ".join(f["claim_ids"])
            L += [f"**{f['id']}** ({ids}) · {f['severity']}", f"> {f['quote']}", "", f"- {f['issue']}"]
            if f.get("correct_per_source"): L.append(f"- Correct per source: *{f['correct_per_source']}*")
            if f.get("contradicts_claims"): L.append(f"- Contradicts: {', '.join(f['contradicts_claims'])}")
            L += [f"- Evidence: {ev_txt(f['evidence'])}", ""]
    if a["verified_off_slide"]:
        L += ["---", "", "## Not in the slides, checked and correct", ""]
        for v in a["verified_off_slide"]:
            L.append(f"- {', '.join(v['claim_ids'])}: \"{v['quote']}\" ({ev_txt(v['evidence'])})")
        L.append("")
    if a["gaps"]:
        L += ["---", "", "## Gaps: important content missing from your notes", ""]
        for g in sorted(a["gaps"], key=lambda x: x["rank"]):
            L.append(f"{g['rank']}. **{', '.join(g['slides'])}**: {g['summary']}")
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    args = sys.argv
    if len(args) < 3: print(__doc__); sys.exit(2)
    a, notes = json.load(open(args[1])), json.load(open(args[2]))
    E = validate(a, notes)
    if E:
        print("AUDIT ERRORS"); [print(" -", e) for e in E]; sys.exit(1)
    s = a["summary"]
    print(f"Audit OK: {s['clean']}/{s['claims_audited']} clean, {s['incorrect']} incorrect, {s['imprecise']} imprecise, "
          f"{s['unfinished']} unfinished, {s['cannot_verify']} can't verify, {len(a['gaps'])} gaps")
    if "--md" in args: open(args[args.index("--md") + 1], "w").write(render(a)); print("Wrote", args[args.index("--md") + 1])
