#!/usr/bin/env python3
"""Print notes.json as a compact list for auditing: every claim on one line, then the screenshots.

Usage:
  python extract_claims.py <notes.json>

Leaves out raw_pages (the quotes repeat it) and empty fields. AI claims are listed, marked SKIP,
because they still count as coverage for gaps. Quotes are exact, so they can be copied into audit.json."""
import json, sys

def flags(c):
    out = []
    for f in c.get("flags") or []:
        t = f.get("type")
        if t == "spelling_fixed": continue
        out.append(t + (f"({f['text']})" if f.get("text") else ""))
    return " ".join(out)

def main(path):
    n = json.load(open(path))
    segs = sorted(n["segments"], key=lambda s: s.get("position", 0))
    claims = [s for s in segs if s["type"] == "claim"]
    shots = [s for s in segs if s["type"] == "screenshot"]
    print(f"# {n.get('lecture', '')} notes v{n.get('schema_version')} | {len(claims)} claims, {len(shots)} screenshots, status={n.get('status')}")
    print("# id | source | topic | anchor | format | flags | context || quote")
    topic = None
    for c in claims:
        if c.get("topic") != topic:
            topic = c.get("topic"); print(f"\n## {topic}")
        src = c.get("source") or ("handwritten" if c.get("input") == "handwritten" else "typed")
        skip = " SKIP" if src == "ai" else ""
        bits = [c["id"], src + skip, c.get("anchor") or "-", c.get("format", "text"),
                ("Q " if c.get("is_question") else "") + flags(c), c.get("context") or ""]
        print(" | ".join(b if b else "-" for b in bits) + " || " + c["quote"])
    print("\n## Screenshots (not audited; count as coverage for gaps)")
    for s in shots:
        print(f"{s['id']} | {s.get('kind')} | slide_printed={s.get('slide_printed')} | {s.get('note', '')}")

if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    main(sys.argv[1])
