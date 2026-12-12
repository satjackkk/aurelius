#!/usr/bin/env python3
"""Validate an audit-notes audit.json against its notes.json and render audit.md.

Usage:
  python validate_audit.py <audit.json> <notes.json> [--md audit.md]

Exit code 1 on any error."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_rules import validate
from render_audit import render

def load(path): return json.load(open(path, encoding="utf-8"))

def main():
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument("audit"); ap.add_argument("notes"); ap.add_argument("--md")
    args = ap.parse_args()
    a = load(args.audit)
    E = validate(a, load(args.notes))
    if E:
        print("AUDIT ERRORS"); [print(" -", e) for e in E]; sys.exit(1)
    s = a["summary"]
    print(f"Audit OK: {s['clean']}/{s['claims_audited']} clean, {s['incorrect']} incorrect, {s['imprecise']} imprecise, "
          f"{s['unfinished']} unfinished, {s['cannot_verify']} can't verify, {len(a['gaps'])} gaps")
    if args.md: open(args.md, "w", encoding="utf-8").write(render(a)); print("Wrote", args.md)

if __name__ == "__main__":
    main()
