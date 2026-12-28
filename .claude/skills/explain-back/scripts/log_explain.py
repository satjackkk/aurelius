"""Check one finished concept and append it to the quiz log. The only way Aurelius writes to the log.

Usage: python log_explain.py --vault <vault root>   with one JSON object on stdin:
  {"session": "ex1a2b3c4d", "concept": "COMP2022_w12_c06", "followups": 1, "outcome": "passed",
   "missed": ["p4"], "wrong_claims": [], "explanation": "..."}
Everything else (time, course, week, attempts, rating) is filled in here. See references/log_schema.md.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from explain_lib import find_concept, load_banks, load_log, log_path  # noqa: E402

FIELDS = {"session", "concept", "followups", "outcome", "missed", "wrong_claims", "explanation"}
MAX_FOLLOWUPS = 3


def problems(r, concept, log):
    if set(r) != FIELDS:
        return [f"fields must be exactly {sorted(FIELDS)}, got {sorted(r)}"]
    out = []
    n, outcome = r["followups"], r["outcome"]
    if type(n) is not int or not 0 <= n <= MAX_FOLLOWUPS:
        out.append(f"followups must be 0-{MAX_FOLLOWUPS}")
    if outcome not in ("passed", "taught"):
        out.append("outcome must be passed or taught")
    for key in ("missed", "wrong_claims"):
        if not isinstance(r[key], list) or not all(isinstance(x, str) and x.strip() for x in r[key]):
            out.append(f"{key} must be a list of strings")
    for key in ("session", "explanation"):
        if not isinstance(r[key], str) or not r[key].strip():
            out.append(f"{key} must not be empty")
    if not concept:
        out.append(f"{r['concept']!r} is not an active concept with a checklist in a published bank")
    if out:
        return out
    unknown = set(r["missed"]) - {p["id"] for p in concept["checklist"]["points"]}
    if unknown:
        out.append(f"missed names points not in the checklist: {sorted(unknown)}")
    fell_short = bool(r["missed"] or r["wrong_claims"])
    if outcome == "passed" and fell_short != (n > 0):
        out.append("a pass has follow-ups exactly when the opening explanation missed a point or made a wrong claim")
    if outcome == "taught" and not fell_short:
        out.append("a taught concept must say what was missed or wrong")
    if any(e.get("type") == "explain" and e.get("session") == r["session"] and e.get("concept") == r["concept"] for e in log):
        out.append("already logged in this session")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault", required=True)
    a = ap.parse_args()
    try:
        r = json.load(sys.stdin)
    except json.JSONDecodeError as e:
        print(f"ERROR: stdin isn't valid JSON: {e}")
        return 1
    if not isinstance(r, dict):
        print("ERROR: stdin must be one JSON object")
        return 1
    bank, concept = find_concept(load_banks(a.vault), r.get("concept"))
    found = problems(r, concept, load_log(a.vault))
    if found:
        print("\n".join(f"ERROR: {p}" for p in found) + "\nNothing was logged.")
        return 1

    n = r["followups"]
    rating = "again" if r["outcome"] == "taught" else "easy" if n == 0 else "good" if n == 1 else "hard"
    points = {p["id"]: p for p in concept["checklist"]["points"]}
    entry = {
        "type": "explain", "v": 1,
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "session": r["session"], "course": bank["course"], "week": bank["week"], "concept": concept["id"],
        "attempts": n + 1, "outcome": r["outcome"], "rating": rating,
        "missed": [points[i] for i in r["missed"]], "wrong_claims": r["wrong_claims"],
        "explanation": r["explanation"].strip(),
    }
    path = log_path(a.vault)
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if unfinished else "") + json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"Logged {concept['id']}: {r['outcome']}, {rating}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
