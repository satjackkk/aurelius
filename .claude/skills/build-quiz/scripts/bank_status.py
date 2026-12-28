"""What a lecture folder's quiz bank needs, so build-quiz reads only what changed.

Usage:
  python bank_status.py <lecture folder> [--tutorials <input week folder>\\tutorials] [--text]
      Slides: which are new (in no concept), changed (concept hash differs), or fine.
      Weak flags: audit findings and gaps not yet listed by a concept.
      Checklists: active concepts without one (every concept of a v0.2 bank).
      Tutorials: new / changed / unchanged files.
      --text also prints the text of the slides that need work or a checklist, the audit items (for weak flags only)
      and the study page headings (for links).
  python bank_status.py <lecture folder> --fill-hashes
      Write slides_hash / hash into concepts and skipped_slides that don't have one yet.
  python bank_status.py --scan --data <data root> --access <aurelius_access root>
      Every built bank whose week has a tutorial file not yet in the bank. Reads file dates and hashes only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bank_lib import (BANK_FILE, SCHEMA_VERSION, file_hash, latest_audit, load_json, load_slides, page_file,  # noqa: E402
                      page_sections, save_json, slides_hash)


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


def fill_hashes(folder):
    path = folder / BANK_FILE
    bank, decks = load_json(path), load_slides(folder)
    n = 0
    for c in bank.get("concepts", []):
        if c.get("source") == "lecture" and c.get("slides") and not c.get("slides_hash"):
            c["slides_hash"] = slides_hash(decks, c.get("deck", ""), c["slides"])
            n += 1
    for s in bank.get("skipped_slides", []):
        if not s.get("hash"):
            s["hash"] = slides_hash(decks, s.get("deck", ""), s.get("slides", []))
            n += 1
    save_json(path, bank)
    print(f"Filled {n} hash(es).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--tutorials")
    ap.add_argument("--text", action="store_true")
    ap.add_argument("--fill-hashes", action="store_true")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--access")
    a = ap.parse_args()
    if a.scan:
        scan(a.data, a.access)
        return 0
    folder = Path(a.folder)
    if a.fill_hashes:
        fill_hashes(folder)
        return 0

    decks = load_slides(folder)
    if not decks:
        print("No slides_index/**/slides_text.txt: the audit's slide index is missing.")
        return 1
    bank_path = folder / BANK_FILE
    bank = load_json(bank_path) if bank_path.exists() else None
    if bank and bank.get("schema_version") == "0.2":
        print(f"Bank is schema 0.2: only add checklists and set schema_version to {SCHEMA_VERSION}; keep every version.")
    elif bank and bank.get("schema_version") != SCHEMA_VERSION:
        print(f"Bank is schema {bank.get('schema_version')}: rebuild it from scratch as v{SCHEMA_VERSION}.")
        bank = None
    print(f"Bank: {'none (first build)' if not bank else BANK_FILE + ', built ' + bank.get('built', '?')}")

    concepts = [c for c in (bank or {}).get("concepts", []) if c.get("status") == "active" and c.get("source") == "lecture"]
    covered = {d: set() for d in decks}
    changed = []
    for c in concepts:
        d = c.get("deck", "")
        covered.setdefault(d, set()).update(c.get("slides", []))
        if c.get("slides_hash") != slides_hash(decks, d, c.get("slides", [])):
            changed.append(c)
    for s in (bank or {}).get("skipped_slides", []):
        d = s.get("deck", "")
        covered.setdefault(d, set()).update(s.get("slides", []))
        if s.get("hash") != slides_hash(decks, d, s.get("slides", [])):
            print(f"  skipped slides {s.get('slides')} changed: look again")
    todo = {d: sorted(set(sl) - covered[d]) for d, sl in decks.items()}

    print("\nSlides:")
    for d, sl in decks.items():
        name = d or "(main deck)"
        print(f"  {name}: {len(sl)} slides, {len(todo[d])} not in any concept or skip"
              + (f": {todo[d]}" if todo[d] and bank else ""))
    for c in changed:
        print(f"  [changed] {c['id']} {c['title']} (slides {c['slides']}): rebuild its versions")

    bare = [c for c in (bank or {}).get("concepts", []) if c.get("status") == "active" and not c.get("checklist")]
    print(f"\nChecklists: {len(bare)} active concept(s) without one")
    for c in bare:
        where = f"slides {c['slides']}" if c.get("slides") else f"tutorial {c.get('tutorial')}"
        print(f"  [no checklist] {c['id']} {c['title']} ({where})")

    audit_path = latest_audit(folder)
    audit = load_json(audit_path) if audit_path else {"findings": [], "gaps": []}
    listed_f = {f for c in concepts for f in c.get("findings", [])}
    listed_g = {g for c in concepts for g in c.get("gaps", [])}
    open_f = [f for f in audit.get("findings", []) if f.get("verdict") != "cannot_verify" and f["id"] not in listed_f]
    open_g = [g for g in audit.get("gaps", []) if g["rank"] not in listed_g]
    print(f"\nWeak flags: {len(open_f)} finding(s) and {len(open_g)} gap(s) not listed by a concept"
          + (f" (audit: {audit_path.name})" if audit_path else " (no audit)"))

    tuts = tutorial_status(bank, a.tutorials)
    if tuts:
        print("\nTutorials:")
        for name, st in tuts:
            print(f"  [{st:9}] {name}")

    if a.text:
        for d, sl in decks.items():
            need = set(todo[d]) | {n for c in changed + bare if c.get("deck", "") == d for n in c.get("slides", [])}
            for n in sorted(need):
                print(f"\n=== slide {(d + ' ') if d else ''}{n}\n{sl[n]}")
        if open_f or open_g:
            print("\n=== Audit items (for weak flags only; never question content)")
            for f in open_f:
                ev = ", ".join(e.get("ref", "") for e in f.get("evidence", []) if e.get("ref", "").startswith("p"))
                print(f"- {f['id']} [{f.get('verdict')}] ({ev}): {f.get('correct_per_source', '')}")
            for g in open_g:
                print(f"- gap {g['rank']} ({', '.join(g.get('slides', []))}): {g.get('summary', '')}")
        page = page_file(folder)
        if page:
            print("\n=== Study page headings (for links)")
            for s in page_sections(page.read_text(encoding="utf-8")):
                print(f"- {s['topic']} > {s['heading']}")
    total = sum(len(v) for v in todo.values()) + sum(len(c.get("slides", [])) for c in changed)
    print(f"\n{total} slide(s) need work; {len(bare)} checklist(s) to write; {len(open_f) + len(open_g)} weak flag(s) to place; "
          f"{sum(1 for _, st in tuts if st != 'unchanged')} tutorial file(s) to add.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
