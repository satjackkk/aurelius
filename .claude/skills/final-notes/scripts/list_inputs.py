#!/usr/bin/env python3
"""List everything final.json has to place, in notes order, with the audit verdicts.

Usage: python list_inputs.py <lecture folder>"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_final import latest_audit

folder = sys.argv[1]
N = json.load(open(os.path.join(folder, "notes.json")))
ap = latest_audit(folder)
A = json.load(open(ap)) if ap else None
verdict = {c: f"{f['id']} {f['verdict'].upper()}" for f in (A or {}).get("findings", []) for c in f["claim_ids"]}
print(f"# {N['lecture']} notes v{N['schema_version']} status={N['status']} | audit: {os.path.basename(ap) if ap else 'NONE'}")
topic = None
for s in N["segments"]:
    if s["topic"] != topic:
        topic = s["topic"]; print(f"\n## {topic}")
    if s["type"] == "screenshot":
        extra = f" continues {s['continues']}" if s.get("continues") else ""
        print(f"{s['id']:8} SHOT {s['kind']}{extra} slide {s.get('slide_printed')}: {s.get('title') or s.get('note')}")
    else:
        v = verdict.get(s["id"], "")
        anchor = f" @{s['anchor']}" if s.get("anchor") else ""
        print(f"{s['id']:8} {s['source'][:4].upper():4}{anchor} [{s['context']}] \"{s['quote']}\" {v}")
if A:
    print("\n## Gaps")
    for g in A.get("gaps", []): print(f"gap {g['rank']}: {', '.join(g['slides'])}: {g['summary']}")
print("\n## Raw text (for prompts and separators)")
for p in N["raw_pages"]:
    for r in p["regions"]: print(f"[p{p['page']} r{r['region']}] {r['text']!r}")
