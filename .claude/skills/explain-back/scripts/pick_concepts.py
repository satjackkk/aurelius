"""Choose and print what to explain next, so Claude never reads whole banks or the log.

Usage (<vault root> is the one for the current mode in CLAUDE.md):
  python pick_concepts.py --vault <vault root> COMP2022 [w12] [--count 5] [--session ID]
      The next concepts, each with its checklist and slide text. Prints a session id; pass it
      back with --session for "keep going", which leaves out concepts already done in it.
  python pick_concepts.py --vault <vault root> [COMP2022 [w12]] --list
      Every concept's id and title, to match a topic the user named.
  python pick_concepts.py --vault <vault root> --concept COMP2022_w12_c06 [--session ID]
  python pick_concepts.py --vault <vault root> [COMP2022 [w12]] --summary ID
      The session's results, what to reread, and how many concepts are left.

Order: weak and never explained; last MCQ wrong or last explain-back needed teaching; never
explained; explained longest ago. Within a group, weeks take turns. Tutorial concepts only by --concept.
"""
import argparse
import re
import sys
import uuid
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from explain_lib import (active_concepts, find_concept, lecture_folder, load_banks, load_log,  # noqa: E402
                         load_slides, slides_hash)


def history(log):
    """Per concept: did the last result go badly, and when was it last explained."""
    bad, explained = {}, {}
    for e in log:
        cid = e.get("concept")
        if e.get("type") == "answer":
            bad[cid] = not e.get("correct")
        elif e.get("type") == "explain":
            bad[cid] = e["rating"] == "again"
            explained[cid] = e["ts"]
    return bad, explained


def group(concept, bad, explained):
    cid = concept["id"]
    if cid not in explained:
        return 1 if concept["weak"] else 2 if bad.get(cid) else 3
    return 2 if bad.get(cid) else 4


def ordered(banks, log):
    bad, explained = history(log)
    groups = {1: [], 2: [], 3: [], 4: []}
    for b in banks:
        per_week = {g: [] for g in groups}
        for c in active_concepts(b):
            if c["source"] == "lecture":
                per_week[group(c, bad, explained)].append((b, c))
        for g in groups:
            groups[g].append(per_week[g])
    out = []
    for g in (1, 2, 3):
        out += [x for turn in zip_longest(*groups[g]) for x in turn if x]
    out += sorted((x for week in groups[4] for x in week), key=lambda x: explained[x[1]["id"]])
    return out


def slide_lines(text):
    """Slide text without the repeats of step-by-step builds and the scraps of handwriting."""
    seen, out = set(), []
    for line in (l.strip() for l in text.splitlines()):
        if len(re.findall(r"[A-Za-z0-9]", line)) >= 3 and not re.fullmatch(r"\d+ / \d+", line) and line not in seen:
            seen.add(line)
            out.append(line)
    return out


def show(bank, c, vault):
    cl = c["checklist"]
    print(f"\n######## {c['id']} | {c['title']}{' | weak' if c['weak'] else ''}")
    print("Checklist:")
    for p in cl["points"]:
        print(f"  {p['id']}{' [definition]' if p['id'] in cl['definition_conditions'] else ''}: {p['text']}")
    print("Misconceptions:")
    for m in cl["misconceptions"]:
        print(f"  - {m}")
    folder = lecture_folder(bank, vault)
    if not folder:
        print("Source text: not found on this PC. Teach from the checklist only.")
        return
    if c["source"] == "tutorial":
        t = c["tutorial"]
        file = next(x["file"] for x in bank["tutorials"] if x["id"] == t["id"])
        txt = folder / "tutorials" / (Path(file).stem.lower().replace(" ", "_") + ".txt")
        print(f"Tutorial problem: read {t['question']} in {txt}")
        return
    decks, deck = load_slides(folder), c.get("deck", "")
    if slides_hash(decks, deck, c["slides"]) != c["slides_hash"]:
        print("NOTE: the slides changed since this bank was built; the checklist may be out of date.")
    print("Slide text:")
    for n in c["slides"]:
        print(f"  [p.{n}]")
        for line in slide_lines(decks.get(deck, {}).get(n, "")):
            print(f"    {line}")


def summary(vault, banks, log, session):
    done = [e for e in log if e.get("type") == "explain" and e.get("session") == session]
    if not done:
        print(f"Nothing logged in session {session}.")
        return 1
    every_bank = load_banks(vault)
    print(f"Session {session}: {len(done)} explained, {sum(e['outcome'] == 'passed' for e in done)} passed without teaching")
    for e in done:
        bank, c = find_concept(every_bank, e["concept"])
        title = c["title"] if c else e["concept"]
        n = e["attempts"] - 1
        how = "needed teaching" if e["outcome"] == "taught" else \
            "passed first try" if n == 0 else f"passed after {n} follow-up{'s' if n > 1 else ''}"
        print(f"- {title} ({e['course']} {e['week']}): {how}")
        for p in e["missed"]:
            print(f"    missed: {p['text']} [reread {p['cite']}]")
        for w in e["wrong_claims"]:
            print(f"    wrong claim: {w}")
    _, explained = history(log)
    scope = [c for b in banks for c in active_concepts(b) if c["source"] == "lecture"]
    print(f"Left: {sum(c['id'] not in explained for c in scope)} of {len(scope)} concepts not explained yet "
          f"in {', '.join(b['course'] + ' ' + b['week'] for b in banks if active_concepts(b))}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault", required=True)
    ap.add_argument("course", nargs="?")
    ap.add_argument("week", nargs="?")
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--session")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--concept")
    ap.add_argument("--summary", metavar="ID")
    a = ap.parse_args()

    banks = load_banks(a.vault, a.course and a.course.upper(), a.week and a.week.lower())
    if not banks:
        print(f"No published quiz bank for {a.course or 'any course'} {a.week or ''}".strip()
              + f" in {a.vault}. Published: "
              + (", ".join(f"{b['course']} {b['week']}" for b in load_banks(a.vault)) or "none"))
        return 1
    bare = [f"{b['course']} {b['week']}" for b in banks if not active_concepts(b)]
    if bare:
        print(f"No checklists yet, so left out: {', '.join(bare)} (build-quiz adds them)")
        if len(bare) == len(banks):
            return 1
    log = load_log(a.vault)

    if a.summary:
        return summary(a.vault, banks, log, a.summary)
    if a.list:
        for b in banks:
            for c in active_concepts(b):
                print(f"{c['id']} | {c['title']} | {c['source']}")
        return 0

    session = a.session or "ex" + uuid.uuid4().hex[:8]
    if a.concept:
        chosen = [x for x in [find_concept(banks, a.concept)] if x[1]]
        if not chosen:
            print(f"No active concept {a.concept} with a checklist.")
            return 1
    else:
        done = {e["concept"] for e in log if e.get("type") == "explain" and e.get("session") == session}
        chosen = [x for x in ordered(banks, log) if x[1]["id"] not in done][:a.count]
        if not chosen:
            print("Nothing left to explain in this scope this session.")
            return 0 if done else 1
    print(f"Session: {session}")
    for b, c in chosen:
        show(b, c, a.vault)
    return 0


if __name__ == "__main__":
    sys.exit(main())
