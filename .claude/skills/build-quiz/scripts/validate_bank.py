"""Check a lecture folder's quiz_bank.json against the study page, the latest audit and the schema.

Usage: python validate_bank.py <lecture folder> [--prev quiz_bank_prev.json]
Exit code 0 when there are no errors. Warnings never fail the check.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bank_lib import BANK_FILE, SCHEMA_VERSION, latest_audit, load_json, norm, page_file, page_sections  # noqa: E402

LEVELS = ("easy", "medium", "hard")
WEAK_VERDICTS = {"incorrect", "imprecise", "unfinished"}
BANNED = re.compile(r"\b(all|none|both|neither) of (the )?(above|these|them)\b", re.I)
CITE_RE = re.compile(r"^((\d+[A-Za-z]? )?p\.\d+(–\d+)?|T\d+ Q\d+[a-z]?)(, ((\d+[A-Za-z]? )?p\.\d+(–\d+)?|T\d+ Q\d+[a-z]?))*$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--prev")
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
    sections = page_sections(page.read_text(encoding="utf-8"))
    sec_by_key = {(s["topic"], s["heading"]): s for s in sections}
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

    findings = {f["id"]: f for f in audit.get("findings", [])}
    gap_ranks = {g["rank"] for g in audit.get("gaps", [])}
    tutorials = {t["id"] for t in bank.get("tutorials", [])}
    cid_re = re.compile(rf"{course}_{week}_c(\d+)")

    covered_sections, covered_findings, covered_gaps = set(), set(), set()
    concept_ids, version_ids = set(), set()

    for c in bank.get("concepts", []):
        cid = c.get("id", "?")
        if not cid_re.fullmatch(cid):
            err(f"{cid}: concept id must be {course}_{week}_cNN")
        if cid in concept_ids:
            err(f"{cid}: duplicate concept id")
        concept_ids.add(cid)
        status = c.get("status")
        if status not in ("active", "retired"):
            err(f"{cid}: status must be active or retired")
        source = c.get("source")
        if source not in ("lecture", "tutorial"):
            err(f"{cid}: source must be lecture or tutorial")
        active = status == "active"

        sec = c.get("section")
        if sec:
            key = (sec.get("topic"), sec.get("heading"))
            cur = sec_by_key.get(key)
            if active:
                if not cur:
                    err(f"{cid}: section {key} is not on the page (retire the concept or fix the heading)")
                elif cur["hash"] != sec.get("hash"):
                    err(f"{cid}: section {key} changed (hash {sec.get('hash')} → {cur['hash']}); rebuild this concept")
                else:
                    covered_sections.add(key)
        elif source == "lecture":
            err(f"{cid}: a lecture concept needs a section")

        tut = c.get("tutorial")
        if source == "tutorial":
            if not tut or tut.get("id") not in tutorials:
                err(f"{cid}: tutorial concept must name a tutorial listed in 'tutorials'")
            for link in c.get("links", []):
                if not cid_re.fullmatch(link):
                    err(f"{cid}: link {link} is not a concept id of this week")

        weak_needed = False
        for fid in c.get("findings", []):
            if fid not in findings:
                err(f"{cid}: finding {fid} is not in {audit_path.name if audit_path else 'the audit'}")
                continue
            if active:
                covered_findings.add(fid)
            if findings[fid].get("verdict") in WEAK_VERDICTS:
                weak_needed = True
        for g in c.get("gaps", []):
            if g not in gap_ranks:
                err(f"{cid}: gap rank {g} is not in the audit")
                continue
            if active:
                covered_gaps.add(g)
            weak_needed = True
        if bool(c.get("weak")) != weak_needed:
            err(f"{cid}: weak must be {str(weak_needed).lower()} (from its findings and gaps)")

        counts = {lvl: 0 for lvl in LEVELS}
        vnums = []
        for v in c.get("versions", []):
            vid = v.get("id", "?")
            m = re.fullmatch(re.escape(cid) + r"_v(\d+)", vid)
            if not m:
                err(f"{vid}: version id must be {cid}_vN")
            else:
                vnums.append(int(m.group(1)))
            if vid in version_ids:
                err(f"{vid}: duplicate version id")
            version_ids.add(vid)
            if v.get("level") not in LEVELS:
                err(f"{vid}: level must be easy, medium or hard")
            if v.get("status") not in ("active", "flagged", "retired"):
                err(f"{vid}: status must be active, flagged or retired")
            if v.get("status") == "active" and v.get("level") in LEVELS:
                counts[v["level"]] += 1
            if not norm(v.get("stem", "")):
                err(f"{vid}: empty stem")
            code = v.get("code")
            if code is not None and not (isinstance(code, dict) and code.get("language") and code.get("text")):
                err(f"{vid}: code must be null or {{language, text}}")
            if v.get("agent_solved") and source != "tutorial":
                err(f"{vid}: agent_solved is only for tutorial concepts")
            cite = v.get("cite", "")
            if not cite:
                warn(f"{vid}: no cite")
            elif not CITE_RE.match(cite):
                err(f"{vid}: cite {cite!r} must read like 'p.15', '4A p.12' or 'T12 Q3', comma separated")
            opts = v.get("options", [])
            if len(opts) != 4:
                err(f"{vid}: needs exactly 4 options, has {len(opts)}")
            if sum(1 for o in opts if o.get("correct") is True) != 1:
                err(f"{vid}: needs exactly 1 correct option")
            texts = [norm(o.get("text", "")).lower() for o in opts]
            if len(set(texts)) != len(texts) or "" in texts:
                err(f"{vid}: options must be non-empty and different")
            for i, o in enumerate(opts):
                if BANNED.search(o.get("text", "")):
                    err(f"{vid}: option {i + 1} uses 'all/none of the above'")
                if not norm(o.get("why", "")):
                    err(f"{vid}: option {i + 1} has no 'why'")
                ff = o.get("from_finding")
                if ff is not None:
                    if o.get("correct"):
                        err(f"{vid}: from_finding on the correct option")
                    if ff not in findings:
                        err(f"{vid}: from_finding {ff} is not in the audit")
            right = [len(o.get("text", "")) for o in opts if o.get("correct")]
            wrong = [len(o.get("text", "")) for o in opts if not o.get("correct")]
            if right and wrong and right[0] > 1.5 * max(wrong) and right[0] - max(wrong) > 20:
                warn(f"{vid}: the correct option is much longer than the others (a giveaway)")
        if sorted(vnums) != list(range(1, len(vnums) + 1)) and vnums:
            warn(f"{cid}: version numbers aren't 1..{len(vnums)}; fine after retirements, check nothing was deleted")

        if active:
            if source == "tutorial":
                need = {"easy": 0, "medium": 1, "hard": 1}
            elif weak_needed:
                need = {"easy": 2, "medium": 1, "hard": 1}
            else:
                need = {"easy": 1, "medium": 1, "hard": 1}
            short = [f"{need[l] - counts[l]} {l}" for l in LEVELS if counts[l] < need[l]]
            if short:
                err(f"{cid}: needs {', '.join(short)} more active version(s)")

    for s in sections:
        key = (s["topic"], s["heading"])
        if key in covered_sections:
            continue
        skip = next((k for k in bank.get("skipped_sections", []) if (k.get("topic"), k.get("heading")) == key), None)
        if not skip:
            err(f"section {key} has no active concept and isn't in skipped_sections")
        elif skip.get("hash") != s["hash"]:
            err(f"skipped section {key} changed since it was skipped (hash {skip.get('hash')} → {s['hash']}); look at it again")
        elif not norm(skip.get("reason", "")):
            err(f"skipped section {key} needs a reason")

    for fid, f in findings.items():
        if f.get("verdict") != "cannot_verify" and fid not in covered_findings:
            err(f"audit finding {fid} ({f.get('verdict')}) isn't covered by an active concept")
    for g in sorted(gap_ranks - covered_gaps):
        err(f"audit gap {g} isn't covered by an active concept")

    if args.prev:
        prev = load_json(args.prev)
        cur_concepts = {c["id"]: c for c in bank.get("concepts", [])}
        cur_versions = {v["id"]: v for c in bank.get("concepts", []) for v in c.get("versions", [])}
        prev_max = 0
        for pc in prev.get("concepts", []):
            m = cid_re.fullmatch(pc["id"])
            if m:
                prev_max = max(prev_max, int(m.group(1)))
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
                    continue
                a = {k: v for k, v in pv.items() if k != "status"}
                b = {k: v for k, v in cv.items() if k != "status"}
                if a != b:
                    err(f"{pv['id']}: an existing version changed; write a new version instead")
        for cid in cur_concepts:
            m = cid_re.fullmatch(cid)
            if m and cid not in {pc["id"] for pc in prev.get("concepts", [])} and int(m.group(1)) <= prev_max:
                err(f"{cid}: new concepts must be numbered after c{prev_max:02d}")

    active_c = [c for c in bank.get("concepts", []) if c.get("status") == "active"]
    active_v = sum(1 for c in active_c for v in c.get("versions", []) if v.get("status") == "active")
    for w in warnings:
        print("WARN:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"{len(active_c)} active concepts ({sum(1 for c in active_c if c.get('weak'))} weak, "
          f"{sum(1 for c in active_c if c.get('source') == 'tutorial')} tutorial), {active_v} active versions; "
          f"{len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
