"""Render a validated audit.json as audit.md. No checks here (that's audit_rules.py)."""
from audit_rules import VERDICT, decks_of

TITLES = {"incorrect": "Incorrect", "imprecise": "Imprecise", "unfinished": "Unfinished", "cannot_verify": "Can't verify"}

def ev_txt(evs):
    def one(e):
        ref = f"[{e.get('title') or e['ref']}]({e['ref']})" if e["type"] == "external" else e["ref"]
        return f"{e['type'].replace('_', ' ')}: {ref}" + (f" ({e['note']})" if e.get("note") else "")
    return "; ".join(one(e) for e in evs)

def header(a):
    s, sk = a["summary"], a["summary"]["skipped"]
    decks, tr = decks_of(a["sources"]["slides"]), a["sources"].get("transcript")
    sources = ("Sources: slides " + ", ".join((f"{d['label']} " if d.get("label") else "") + f"`{d['file']}`" for d in decks)
               + (", lecturer ink included" if any(d.get("has_lecturer_ink") for d in decks) else "")
               + (f"; transcript `{tr['file']}`" if tr else "; no transcript") + ". Slide numbers are the printed ones.")
    counts = (f"**{s['clean']} / {s['claims_audited']} audited claims clean · {s['incorrect']} incorrect · {s['imprecise']} imprecise · "
              f"{s['unfinished']} unfinished · {s['cannot_verify']} can't verify** · skipped: {sk['ai_claims']} AI claims, "
              f"{sk['screenshots']} screenshots, {sk['non_text_ink']} ink marks")
    return [f"# {a['lecture']} audit", "", sources, "Report only: notes.json is not changed.", "", counts, ""]

def finding_lines(f):
    L = [f"**{f['id']}** ({', '.join(f['claim_ids'])}) · {f['severity']}", f"> {f['quote']}", "", f"- {f['issue']}"]
    if f.get("correct_per_source"): L.append(f"- Correct per source: *{f['correct_per_source']}*")
    if f.get("contradicts_claims"): L.append(f"- Contradicts: {', '.join(f['contradicts_claims'])}")
    return L + [f"- Evidence: {ev_txt(f['evidence'])}", ""]

def render(a):
    L = header(a)
    for v in VERDICT:
        fs = [f for f in a["findings"] if f["verdict"] == v]
        if fs: L += ["---", "", f"## {TITLES[v]}", ""] + [line for f in fs for line in finding_lines(f)]
    if a["verified_off_slide"]:
        L += ["---", "", "## Not in the slides, checked and correct", ""]
        L += [f"- {', '.join(v['claim_ids'])}: \"{v['quote']}\" ({ev_txt(v['evidence'])})" for v in a["verified_off_slide"]] + [""]
    if a["gaps"]:
        L += ["---", "", "## Gaps: important content missing from your notes", ""]
        L += [f"{g['rank']}. **{', '.join(g['slides'])}**: {g['summary']}" for g in sorted(a["gaps"], key=lambda x: x["rank"])]
    return "\n".join(L) + "\n"
