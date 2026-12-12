#!/usr/bin/env python3
"""Build notes.json from a compact transcription spec, copy the screenshots, then validate.

Usage:
  python build_notes.py <lecture folder> [--spec spec.json] [--force]

Reads <lecture folder>/spec.json (format: references/spec.md) and prep/prep.json from prepare.py.
Fills in everything that follows from the spec: ids, positions, page, input/ink/source from the
claim's region, slide_hint from its anchor, unmatched_screenshot and diagram flags, next ids, status.
Copies prep/shots/<shot>.<ext> to images/w<NN>_<name>.<ext>. Refuses to overwrite a final
notes.json unless --force (a fresh transcription never replaces a finished one)."""
import json, os, re, shutil, subprocess, sys

NAME = re.compile(r"^[a-z0-9_]+$")

def tag_source(text):
    t = text.lstrip().upper()
    return "ai" if t.startswith("AI:") else "external" if t.startswith("SRC:") else None

def flags_of(it):
    """Shorthand flags: u = uncertain [[text, note]], x = unclear [[text, note]], fix = ['wrong→right'], flags = raw list."""
    F = [{"type": "uncertain_word", "text": t, "note": n} for t, n in it.get("u", [])]
    F += [{"type": "unclear_word", "text": t, "note": n} for t, n in it.get("x", [])]
    F += [{"type": "spelling_fixed", "text": f, "note": "proposed typo fix"} for f in it.get("fix", [])]
    return F + it.get("flags", [])

def build(folder, spec, prep):
    week = int(spec["week"])
    regions = {r["id"]: r for r in spec["regions"]}
    shots_prep = {s["id"]: s for s in prep["shots"]}
    segs, shot_seg, topic, pos, nc, ns = [], {}, None, 0, 0, 0
    os.makedirs(os.path.join(folder, "images"), exist_ok=True)
    for it in spec["items"]:
        if "topic" in it and len(it) == 1: topic = it["topic"]; continue
        pos += 1
        if "shot" in it:
            ns += 1; sid = f"seg-{ns}"
            src = shots_prep[it["shot"]]
            if not NAME.match(it["name"]): raise SystemExit(f"{it['shot']}: name '{it['name']}' must be lowercase with underscores")
            ext = os.path.splitext(src["file"])[1]
            image = f"images/w{week:02d}_{it['name']}{ext}"
            shutil.copyfile(os.path.join(folder, "prep", src["file"]), os.path.join(folder, image))
            kind = it["kind"]
            s = {"id": sid, "type": "screenshot", "page": src["page"], "position": pos, "topic": topic, "kind": kind,
                 "image": image, "slide_printed": it.get("slide_printed"), "slide": it.get("slide"), "title": it.get("title"),
                 "note": it["note"], "non_text_ink": [{"type": t, "target": g} for t, g in it.get("ink", [])], "flags": flags_of(it)}
            if kind in ("slide", "diagram") and s["slide_printed"] is None and s["slide"] is None:
                s["flags"].append({"type": "unmatched_screenshot", "text": "", "note": "No printed slide number"})
            if "deck" in it: s["deck"] = it["deck"]
            if kind == "code":
                s.update(language=it.get("language", "python"), continues=shot_seg.get(it.get("continues")), code_text=it["code"])
            shot_seg[it["shot"]] = sid; segs.append(s)
        else:
            nc += 1
            r = regions[it["r"]]
            handwritten = r.get("input", "handwritten") == "handwritten"
            anchor = shot_seg.get(it["anchor"]) if it.get("anchor") else None
            c = {"id": f"claim-{nc}", "type": "claim", "page": r.get("page", 1), "region": r["id"], "position": pos, "topic": topic,
                 "anchor": anchor, "slide_hint": None, "context": it["ctx"], "format": it.get("fmt", "text"),
                 "input": "handwritten" if handwritten else "typed", "ink": it.get("ink", r["ink"] if handwritten else "typed"),
                 "source": "handwritten" if handwritten else tag_source(r["text"]) or "ai",
                 "is_question": it.get("question", False), "quote": it["q"], "flags": flags_of(it)}
            if anchor: c["slide_hint"] = next(s["slide"] for s in segs if s["id"] == anchor)
            if "orig" in it: c["original"] = it["orig"]
            if c["format"] == "diagram": c["flags"].append({"type": "diagram", "text": "", "note": "hand-drawn diagram"})
            segs.append(c)
    unclear = any(f["type"] == "unclear_word" for s in segs for f in s["flags"])
    return {"schema_version": "1.8", "lecture": f"{spec['course']}-W{week:02d}", "course": spec["course"], "week": week,
            "status": "needs_input" if unclear else "final", "next_id": nc + 1, "next_seg_id": ns + 1, "retired_ids": [],
            "source": spec["source"], "slides_json": None,
            "raw_pages": [{"page": p, "regions": [{"region": r["id"], "ink": r["ink"] if r.get("input", "handwritten") == "handwritten" else "typed",
                                                   "input": r.get("input", "handwritten"), "where": r["where"], "text": r["text"]}
                                                  for r in spec["regions"] if r.get("page", 1) == p]}
                          for p in sorted({r.get("page", 1) for r in spec["regions"]})],
            "segments": segs}

def main():
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(2)
    folder = a[0]
    spec_path = a[a.index("--spec") + 1] if "--spec" in a else os.path.join(folder, "spec.json")
    out = os.path.join(folder, "notes.json")
    if os.path.exists(out) and json.load(open(out, encoding="utf-8")).get("status") == "final" and "--force" not in a:
        raise SystemExit("notes.json is final: fix misreads in it directly, or pass --force for a deliberate fresh transcription")
    spec = json.load(open(spec_path, encoding="utf-8"))
    prep = json.load(open(os.path.join(folder, "prep", "prep.json"), encoding="utf-8"))
    doc = build(folder, spec, prep)
    json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    here = os.path.dirname(os.path.abspath(__file__))
    r = subprocess.run([sys.executable, os.path.join(here, "validate_notes.py"), out, "--md", os.path.join(folder, "notes_review.md")])
    sys.exit(r.returncode)

if __name__ == "__main__":
    main()
