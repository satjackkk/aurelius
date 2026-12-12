#!/usr/bin/env python3
"""Validate a transcribe-notes notes.json (schema v1.4 to v1.8) and print the review list.

Usage:
  python validate_notes.py <notes.json> [--slides slides.json] [--prev notes_prev.json] [--md review.md]

Exit code 1 on any schema error. With --prev, also checks append-only IDs and
prints only the changed segments."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from notes_rules import validate, check_prev
from notes_review import review, silent, diff, readable

def load(path): return json.load(open(path, encoding="utf-8"))

def main():
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument("notes"); ap.add_argument("--slides"); ap.add_argument("--prev"); ap.add_argument("--md")
    a = ap.parse_args()
    doc = load(a.notes)
    slides = {s["slide"] for s in load(a.slides)["slides"]} if a.slides else None
    prev = load(a.prev) if a.prev else None
    E = validate(doc, os.path.dirname(os.path.abspath(a.notes)), slides)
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
    if a.md: open(a.md, "w", encoding="utf-8").write(readable(doc))

if __name__ == "__main__":
    main()
