#!/usr/bin/env python3
"""Check final.json against notes.json and the latest audit, then render the study page.

Usage:
  python render_final.py <lecture folder> [--final final.json]

Reads <lecture folder>/notes.json, the latest audit (audit.json, audit_v2.json, ...)
and final.json. On any error it prints the errors, writes nothing and exits 1.
Otherwise it writes <COURSE>_w<NN>.md and attachments/ into the lecture folder."""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_io import load, latest_audit
from final_rules import validate
from final_render import render

def main():
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument("folder"); ap.add_argument("--final")
    args = ap.parse_args()
    folder = args.folder
    N = load(os.path.join(folder, "notes.json"))
    apath = latest_audit(folder)
    A = load(apath) if apath else None
    F = load(args.final or os.path.join(folder, "final.json"))
    F["_audit_file"] = os.path.basename(apath) if apath else None
    print(f"notes.json v{N.get('schema_version')} · audit: {os.path.basename(apath) + ' v' + str(A.get('schema_version')) if apath else 'none'}")
    E = validate(F, N, A, folder)
    if E:
        print("ERRORS"); [print(" -", e) for e in E]; sys.exit(1)
    print(f"OK: wrote {render(F, N, A, folder)} and attachments/")

if __name__ == "__main__":
    main()
