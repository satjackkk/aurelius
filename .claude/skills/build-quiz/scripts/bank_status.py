"""What a lecture folder's quiz bank needs, so build-quiz reads only what changed.

Usage:
  python bank_status.py <lecture folder> [--tutorials <input week folder>\\tutorials] [--text]
      Per page section: new / changed / unchanged / skipped / skipped-changed / gone, with concept ids.
      Per tutorial file: new / changed / unchanged.
      --text also prints the text of every section that needs work, and the audit findings and gaps.
  python bank_status.py --scan --data <data root> --access <aurelius_access root>
      Every built bank whose week has a tutorial file not yet in the bank. Reads file dates and hashes only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bank_lib import BANK_FILE, file_hash, latest_audit, load_json, page_file, page_sections  # noqa: E402


def tutorial_status(bank, tut_dir):
    known = {t["file"]: t for t in bank.get("tutorials", [])} if bank else {}
    out = []
    if tut_dir and Path(tut_dir).is_dir():
        for p in sorted(Path(tut_dir).glob("*.pdf")):
            t = known.get(p.name)
            out.append((p.name, "new" if not t else ("unchanged" if t.get("hash") == file_hash(p) else "changed")))
    return out


def scan(data_root, access_root):
    found = 0
    for bank_path in sorted(Path(data_root).rglob(BANK_FILE)):
        bank = load_json(bank_path)
        tut = Path(access_root) / bank.get("course", "") / bank.get("week", "") / "tutorials"
        todo = [f for f, s in tutorial_status(bank, tut) if s != "unchanged"]
        if todo:
            found += 1
            print(f"{bank['course']} {bank['week']}: tutorial not in the quiz yet: {', '.join(todo)}")
    if not found:
        print("No new tutorials.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--tutorials")
    ap.add_argument("--text", action="store_true")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--access")
    a = ap.parse_args()
    if a.scan:
        scan(a.data, a.access)
        return 0

    folder = Path(a.folder)
    page = page_file(folder)
    if not page:
        print("No study page yet: run final-notes first.")
        return 1
    bank_path = folder / BANK_FILE
    bank = load_json(bank_path) if bank_path.exists() else None
    sections = page_sections(page.read_text(encoding="utf-8"))
    print(f"Page: {page.name}   Bank: {'none (first build)' if not bank else BANK_FILE + ', built ' + bank.get('built', '?')}")

    concepts = [c for c in (bank or {}).get("concepts", []) if c.get("status") == "active" and c.get("section")]
    skipped = {(s["topic"], s["heading"]): s for s in (bank or {}).get("skipped_sections", [])}
    todo, seen = [], set()
    print("\nSections:")
    for s in sections:
        key = (s["topic"], s["heading"])
        seen.add(key)
        mine = [c for c in concepts if (c["section"]["topic"], c["section"]["heading"]) == key]
        if mine:
            st = "unchanged" if all(c["section"]["hash"] == s["hash"] for c in mine) else "changed"
        elif key in skipped:
            st = "skipped" if skipped[key].get("hash") == s["hash"] else "skipped-changed"
        else:
            st = "new"
        ids = ", ".join(c["id"] for c in mine)
        print(f"  [{st:15}] {s['hash']}  {s['topic']} > {s['heading']}" + (f"   ({ids})" if ids else ""))
        if st in ("new", "changed", "skipped-changed"):
            todo.append((st, s))
    for c in concepts:
        key = (c["section"]["topic"], c["section"]["heading"])
        if key not in seen:
            print(f"  [gone           ] {c['id']}  {key[0]} > {key[1]}  → retire")

    tuts = tutorial_status(bank, a.tutorials)
    if tuts:
        print("\nTutorials:")
        for name, st in tuts:
            print(f"  [{st:15}] {name}")

    if a.text:
        for st, s in todo:
            print(f"\n=== [{st}] {s['topic']} > {s['heading']}  (hash {s['hash']})\n{s['text']}")
        audit_path = latest_audit(folder)
        if audit_path:
            audit = load_json(audit_path)
            print(f"\n=== Audit: {audit_path.name}")
            for f in audit.get("findings", []):
                ev = ", ".join(e.get("ref", "") for e in f.get("evidence", []))
                print(f"- {f['id']} [{f.get('verdict')}] claims {', '.join(f.get('claim_ids', []))}: \"{f.get('quote', '')}\"")
                print(f"    correct per source: {f.get('correct_per_source', '')}  ({ev})")
            for g in audit.get("gaps", []):
                print(f"- gap {g['rank']} ({', '.join(g.get('slides', []))}): {g.get('summary', '')}")
    print(f"\n{len(todo)} section(s) need work; "
          f"{sum(1 for _, st in tuts if st != 'unchanged')} tutorial file(s) to add.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
