"""Check a lecture folder's quiz_bank.json (v0.3) against the slides, the study page, the latest audit and the schema.

Usage: python validate_bank.py <lecture folder> [--prev quiz_bank_prev.json [--log answers.jsonl]]
With --log, only versions that appear in the answer log are frozen; unanswered ones may still be edited.
Runs executed answers (code.run / verify) with this Python. Exit code 0 when there are no errors.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bank_lib import (BANK_FILE, SCHEMA_VERSION, latest_audit, load_json, load_slides, norm,  # noqa: E402
                      page_file, page_sections, slides_hash)

LEVELS = ("easy", "medium", "hard")
SKILLS = ("understand", "apply", "solve", "debug")
PROBLEM_SKILLS = {"solve", "debug"}
BANNED_OPTION = re.compile(r"\b(all|none|both|neither) of (the )?(above|these|them)\b", re.I)
RECALL_STEM = re.compile(
    r"\bnotes?\b|what is (the )?(term|name|word)\b|which (term|word|name|statement)\b|"
    r"according to the (slides?|lecture)|(on|from|in) the slides?\b|what did the (slides?|lecture) (say|call|name)",
    re.I)
DEPENDENT_STEM = re.compile(
    r"\b(continuing|as before|as above|same (app|example|machine|setup|design)|previous (question|proof|example)|"
    r"(first|second|other) proof|the slides?'s?\b|the naive \w+ design|the rule of thumb|to fix the \w+ problem)",
    re.I)
# named things a stem uses that must be defined in the version's context or code:
# languages (L_Diag), calls (size()), CamelCase classes (InsertCommand)
NAMED = re.compile(r"\bL_[\w-]+|\b[A-Za-z_][\w.]*\(\)|\b[A-Z][a-z]+[A-Z]\w*")
_CITE = r"((\d+[A-Za-z]? )?pp?\.\d+(–\d+)?|T\d+ Q\d+[a-z]?)"
CITE_RE = re.compile(rf"^{_CITE}(, {_CITE})*$")
# checklist points are the subject itself, never where it was taught
COURSE_REF = re.compile(r"\b(slides?|notes?|lectures?|tutorials?|week \d+)\b", re.I)


def cited_slides(cite, deck):
    """Slide numbers a cite names in the given deck ('4A p.12' names deck 4A)."""
    out = set()
    for prefix, a, b in re.findall(r"(?:(\d+[A-Za-z]?) )?pp?\.(\d+)(?:–(\d+))?", cite):
        if prefix.upper() in ("", deck):
            out.update(range(int(a), int(b or a) + 1))
    return out


def check_checklist(c, err):
    """The explain-back checklist: 2-5 cited points, definition conditions, 1-2 misconceptions."""
    cid, cl = c.get("id", "?"), c.get("checklist")
    if not isinstance(cl, dict):
        err(f"{cid}: no checklist (points, definition_conditions, misconceptions)")
        return
    points = cl.get("points") or []
    if not 2 <= len(points) <= 5:
        err(f"{cid}: a checklist needs 2-5 points, has {len(points)}")
    ids = [p.get("id") for p in points]
    if ids != [f"p{i}" for i in range(1, len(points) + 1)]:
        err(f"{cid}: checklist point ids must be p1, p2, ... in order, are {ids}")
    texts = [norm(p.get("text", "")) for p in points]
    if "" in texts or len(set(texts)) != len(texts):
        err(f"{cid}: checklist points must be non-empty and different")
    for p in points:
        cite = p.get("cite", "")
        if not CITE_RE.match(cite):
            err(f"{cid} {p.get('id')}: cite {cite!r} must read like 'p.15', 'pp.29–30', '4A p.12' or 'T12 Q3'")
        elif c.get("source") == "lecture":
            cited = cited_slides(cite, c.get("deck", ""))
            if not cited or not cited <= set(c.get("slides") or []):
                err(f"{cid} {p.get('id')}: cite {cite!r} must be among the concept's slides {c.get('slides')}")
    conditions = cl.get("definition_conditions")
    if not isinstance(conditions, list) or not set(conditions) <= set(ids):
        err(f"{cid}: definition_conditions must be a list of its point ids (empty if there's no formal definition)")
    wrong = cl.get("misconceptions") or []
    if not 1 <= len(wrong) <= 2 or not all(isinstance(m, str) and norm(m) for m in wrong):
        err(f"{cid}: a checklist needs 1-2 misconceptions (strings)")
    for text in texts + [m for m in wrong if isinstance(m, str)]:
        m = COURSE_REF.search(text)
        if m:
            err(f"{cid}: checklist mentions course material ({m.group(0)!r}); state the idea itself")


def run_python(code):
    try:
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=10,
                           encoding="utf-8")
    except subprocess.TimeoutExpired:
        return None, "timed out after 10 s"
    if r.returncode != 0:
        return None, (r.stderr.strip().splitlines() or ["error"])[-1]
    return r.stdout.strip(), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--prev")
    ap.add_argument("--log", help="the quiz answer log; freezes only answered versions")
    args = ap.parse_args()
    folder = Path(args.folder)
    errors, warnings = [], []
    err, warn = errors.append, warnings.append

    bank_path = folder / BANK_FILE
    if not bank_path.exists():
        print(f"ERROR: no {BANK_FILE} in {folder}")
        return 1
    bank = load_json(bank_path)
    page = page_file(folder)
    if not page:
        print("ERROR: no single <COURSE>_w<NN>.md page in the folder")
        return 1
    headings = {(s["topic"], s["heading"]) for s in page_sections(page.read_text(encoding="utf-8"))}
    decks = load_slides(folder)
    if not decks:
        print("ERROR: no slides_index/**/slides_text.txt (run the audit's index_slides.py first)")
        return 1
    audit_path = latest_audit(folder)
    audit = load_json(audit_path) if audit_path else {"findings": [], "gaps": []}

    course, week = page.stem.split("_w")
    week = "w" + week
    if bank.get("schema_version") != SCHEMA_VERSION:
        err(f"schema_version must be {SCHEMA_VERSION}")
    if bank.get("course") != course:
        err(f"course is {bank.get('course')!r}, the page says {course}")
    if bank.get("week") != week:
        err(f"week is {bank.get('week')!r}, the page says {week}")
    if not re.fullmatch(rf"{week}_[a-z0-9_]+", bank.get("page", "")):
        err(f"page {bank.get('page')!r} must look like {week}_<topic> (lowercase, underscores)")

    findings = {f["id"]: f for f in audit.get("findings", []) if f.get("verdict") != "cannot_verify"}
    gap_ranks = {g["rank"] for g in audit.get("gaps", [])}
    tutorials = {t["id"] for t in bank.get("tutorials", [])}
    cid_re = re.compile(rf"{course}_{week}_c(\d+)")

    covered = {deck: set() for deck in decks}
    covered_findings, covered_gaps = set(), set()
    concept_ids, version_ids = set(), set()
    skill_count, problem_count = 0, 0

    def check_slides(owner, deck, numbers, stored_hash):
        if deck not in decks:
            err(f"{owner}: deck {deck!r} has no slides_text.txt (decks: {sorted(decks)})")
            return False
        missing = [n for n in numbers if n not in decks[deck]]
        if missing:
            err(f"{owner}: slides {missing} aren't in deck {deck or '(main)'}")
            return False
        now = slides_hash(decks, deck, numbers)
        if stored_hash != now:
            err(f"{owner}: slides_hash {stored_hash} != {now}: the slides changed (or the hash is wrong); rebuild it")
        return True

    for sk in bank.get("skipped_slides", []):
        nums, deck = sk.get("slides", []), sk.get("deck", "")
        if not norm(sk.get("reason", "")):
            err(f"skipped slides {nums}: needs a reason")
        if check_slides(f"skipped slides {nums}", deck, nums, sk.get("hash")):
            covered[deck].update(nums)

    for c in bank.get("concepts", []):
        cid = c.get("id", "?")
        if not cid_re.fullmatch(cid):
            err(f"{cid}: concept id must be {course}_{week}_cNN")
        if cid in concept_ids:
            err(f"{cid}: duplicate concept id")
        concept_ids.add(cid)
        status, source = c.get("status"), c.get("source")
        if status not in ("active", "retired"):
            err(f"{cid}: status must be active or retired")
        if source not in ("lecture", "tutorial"):
            err(f"{cid}: source must be lecture or tutorial")
        active = status == "active"

        if source == "lecture":
            nums, deck = c.get("slides") or [], c.get("deck", "")
            if not nums:
                err(f"{cid}: a lecture concept needs slides")
            elif active and check_slides(cid, deck, nums, c.get("slides_hash")):
                covered[deck].update(nums)
        else:
            tut = c.get("tutorial")
            if not tut or tut.get("id") not in tutorials:
                err(f"{cid}: tutorial concept must name a tutorial listed in 'tutorials'")
            for link in c.get("links", []):
                if not cid_re.fullmatch(link):
                    err(f"{cid}: link {link} is not a concept id of this week")
        link = c.get("link")
        if link and (link.get("topic"), link.get("heading")) not in headings:
            err(f"{cid}: link {link.get('topic')} > {link.get('heading')} is not a heading on the study page")

        listed = False
        for fid in c.get("findings", []):
            if fid not in findings:
                err(f"{cid}: finding {fid} is not in {audit_path.name if audit_path else 'the audit'} (or is cannot_verify)")
                continue
            listed = True
            if active:
                covered_findings.add(fid)
        for g in c.get("gaps", []):
            if g not in gap_ranks:
                err(f"{cid}: gap rank {g} is not in the audit")
                continue
            listed = True
            if active:
                covered_gaps.add(g)
        if bool(c.get("weak")) != listed:
            err(f"{cid}: weak must be {str(listed).lower()} (from its findings and gaps)")

        if active:
            check_checklist(c, err)

        counts = {lvl: 0 for lvl in LEVELS}
        for v in c.get("versions", []):
            vid = v.get("id", "?")
            if not re.fullmatch(re.escape(cid) + r"_v\d+", vid):
                err(f"{vid}: version id must be {cid}_vN")
            if vid in version_ids:
                err(f"{vid}: duplicate version id")
            version_ids.add(vid)
            if v.get("level") not in LEVELS:
                err(f"{vid}: level must be easy, medium or hard")
            if v.get("skill") not in SKILLS:
                err(f"{vid}: skill must be one of {', '.join(SKILLS)}")
            if v.get("status") not in ("active", "flagged", "retired"):
                err(f"{vid}: status must be active, flagged or retired")
            is_active = active and v.get("status") == "active"
            if is_active:
                if v.get("level") in LEVELS:
                    counts[v["level"]] += 1
                skill_count += 1
                problem_count += v.get("skill") in PROBLEM_SKILLS
            if source == "tutorial" and v.get("skill") not in PROBLEM_SKILLS:
                err(f"{vid}: tutorial versions must be solve or debug")
            stem = v.get("stem", "")
            if not norm(stem):
                err(f"{vid}: empty stem")
            elif RECALL_STEM.search(stem):
                err(f"{vid}: stem looks like a recall question (term, slide wording or notes): {RECALL_STEM.search(stem).group(0)!r}")
            context = v.get("context") or ""
            if not isinstance(context, str):
                err(f"{vid}: context must be a string")
                context = ""
            for text in (stem, context):
                m = DEPENDENT_STEM.search(text)
                if m:
                    err(f"{vid}: depends on something not shown ({m.group(0)!r}); put the setup in 'context'")
            code_text = (v.get("code") or {}).get("text", "") if isinstance(v.get("code"), dict) else ""
            defined = context + "\n" + code_text
            for name in sorted(set(NAMED.findall(stem))):
                base = name.rstrip("()").split(".")[-1]
                if base not in defined:
                    err(f"{vid}: stem uses {name!r}, which isn't defined in its context or code")
            if v.get("agent_solved") and source != "tutorial":
                err(f"{vid}: agent_solved is only for tutorial concepts")
            cite = v.get("cite", "")
            if not cite:
                warn(f"{vid}: no cite")
            elif not CITE_RE.match(cite):
                err(f"{vid}: cite {cite!r} must read like 'p.15', 'pp.29–30', '4A p.12' or 'T12 Q3'")

            opts = v.get("options", [])
            if len(opts) != 4:
                err(f"{vid}: needs exactly 4 options, has {len(opts)}")
            if sum(1 for o in opts if o.get("correct") is True) != 1:
                err(f"{vid}: needs exactly 1 correct option")
            texts = [norm(o.get("text", "")).lower() for o in opts]
            if len(set(texts)) != len(texts) or "" in texts:
                err(f"{vid}: options must be non-empty and different")
            for i, o in enumerate(opts):
                if BANNED_OPTION.search(o.get("text", "")):
                    err(f"{vid}: option {i + 1} uses 'all/none of the above'")
                if not norm(o.get("why", "")):
                    err(f"{vid}: option {i + 1} has no 'why'")

            code, verify = v.get("code"), v.get("verify")
            if code is not None and not (isinstance(code, dict) and code.get("language") and code.get("text")):
                err(f"{vid}: code must be null or {{language, text, run}}")
            to_run = verify or (code.get("text") if isinstance(code, dict) and code.get("run") else None)
            if isinstance(code, dict) and code.get("run") and code.get("language") != "python":
                err(f"{vid}: only Python code can be run")
            if to_run:
                if any("output" not in o for o in opts):
                    err(f"{vid}: an executed answer needs 'output' on every option")
                else:
                    out, problem = run_python(to_run)
                    if problem:
                        err(f"{vid}: the code failed: {problem}")
                    else:
                        for o in opts:
                            match = norm(str(o["output"])) == norm(out)
                            if o.get("correct") and not match:
                                err(f"{vid}: correct option's output {o['output']!r} but the code prints {out!r}")
                            if not o.get("correct") and match:
                                err(f"{vid}: wrong option {o['text']!r} matches the real output")
            right = [len(o.get("text", "")) for o in opts if o.get("correct")]
            wrong = [len(o.get("text", "")) for o in opts if not o.get("correct")]
            if right and wrong and right[0] > 1.5 * max(wrong) and right[0] - max(wrong) > 20:
                warn(f"{vid}: the correct option is much longer than the others (a giveaway)")

        if active:
            if source == "tutorial":
                need = {"easy": 0, "medium": 1, "hard": 1}
            elif listed:
                need = {"easy": 2, "medium": 1, "hard": 1}
            else:
                need = {"easy": 1, "medium": 1, "hard": 1}
            short = [f"{need[l] - counts[l]} {l}" for l in LEVELS if counts[l] < need[l]]
            if short:
                err(f"{cid}: needs {', '.join(short)} more active version(s)")

    for deck, slides in decks.items():
        missing = sorted(set(slides) - covered[deck])
        if missing:
            err(f"deck {deck or '(main)'}: slides {missing} are in no active concept and not skipped")
    for fid in sorted(set(findings) - covered_findings):
        err(f"audit finding {fid} isn't listed by an active concept")
    for g in sorted(gap_ranks - covered_gaps):
        err(f"audit gap {g} isn't listed by an active concept")
    if skill_count and problem_count * 2 < skill_count:
        err(f"only {problem_count} of {skill_count} active versions are solve/debug; at least half must be")

    if args.prev:
        prev = load_json(args.prev)
        frozen = None
        if args.log and Path(args.log).exists():
            import json
            frozen = {json.loads(l).get("version") for l in Path(args.log).read_text(encoding="utf-8").splitlines() if l.strip()}
        cur_concepts = {c["id"]: c for c in bank.get("concepts", [])}
        cur_versions = {v["id"]: v for c in bank.get("concepts", []) for v in c.get("versions", [])}
        prev_ids = {pc["id"] for pc in prev.get("concepts", [])}
        prev_max = max((int(m.group(1)) for m in (cid_re.fullmatch(i) for i in prev_ids) if m), default=0)
        for pc in prev.get("concepts", []):
            cc = cur_concepts.get(pc["id"])
            if not cc:
                err(f"{pc['id']}: was in the previous bank and is gone (retire it, never delete)")
                continue
            if pc.get("status") == "retired" and cc.get("status") != "retired":
                err(f"{pc['id']}: a retired concept can't come back")
            for pv in pc.get("versions", []):
                cv = cur_versions.get(pv["id"])
                if not cv:
                    err(f"{pv['id']}: was in the previous bank and is gone (retire it, never delete)")
                elif (frozen is None or pv["id"] in frozen) and \
                        {k: x for k, x in pv.items() if k != "status"} != {k: x for k, x in cv.items() if k != "status"}:
                    err(f"{pv['id']}: an answered version changed; retire it and write a new version instead")
        for cid in cur_concepts:
            m = cid_re.fullmatch(cid)
            if m and cid not in prev_ids and int(m.group(1)) <= prev_max:
                err(f"{cid}: new concepts must be numbered after c{prev_max:02d}")

    active_c = [c for c in bank.get("concepts", []) if c.get("status") == "active"]
    for w in warnings:
        print("WARN:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"{len(active_c)} active concepts ({sum(1 for c in active_c if c.get('weak'))} weak, "
          f"{sum(1 for c in active_c if c.get('source') == 'tutorial')} tutorial), {skill_count} active versions "
          f"({problem_count} solve/debug); {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
