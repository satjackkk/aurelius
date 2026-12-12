#!/usr/bin/env python3
"""Check final.json against notes.json and the latest audit, then render the study page.

Usage:
  python render_final.py <lecture folder> [--final final.json]

Reads <lecture folder>/notes.json, the latest audit (audit.json, audit_v2.json, ...)
and final.json. On any error it prints the errors, writes nothing and exits 1.
Otherwise it writes <COURSE>_w<NN>.md and attachments/ into the lecture folder."""
import ast, glob, json, os, re, shutil, sys

FINAL_VERSION = "0.1"
MIN_NOTES = (1, 7)
CODE_NOTES = (1, 8)
AUDIT_OK = {"0.3", "0.4"}
CALLOUT = {"incorrect": ("danger", "Incorrect"), "imprecise": ("warning", "Imprecise"),
           "unfinished": ("note", "Unfinished"), "cannot_verify": ("note", "Can't verify")}
ITEM_KINDS = {"line", "screenshot", "gaps", "ai", "example"}
# Patterns from no-ai-slop that have no place in study notes. Checked in generated text only.
BANNED = ["delve", "foster", "leverage", "utilize", "facilitate", "empower", "streamline", "robust",
          "cutting-edge", "paradigm shift", "game changer", "tapestry", "realm", "beacon", "multifaceted",
          "meticulous", "intricate", "paramount", "transformative", "elevate", "embark", "supercharge",
          "harness", "ever-evolving", "it's worth noting", "it is worth noting", "it's important to note",
          "at its core", "in today's world", "the reality is", "in this lecture", "this lecture explored",
          "let's dive", "crucial", "crucially", "key takeaway", "in summary", "in conclusion"]

ver = lambda v: tuple(int(x) for x in str(v).split("."))

def latest_audit(folder):
    best, best_n = None, 0
    for p in glob.glob(os.path.join(folder, "audit*.json")):
        m = re.fullmatch(r"audit(?:[._]v(\d+))?\.json", os.path.basename(p))
        if m and int(m.group(1) or 1) > best_n: best, best_n = p, int(m.group(1) or 1)
    return best

def ref_key(r):
    """Sort key for a slide ref: legacy 'slide 12' / '12', or '4A p.12' / 'p.12'."""
    m = re.match(r"^(?:(\S+)\s+)?pp?\.\s?(\d+)", r)
    if m: return (m.group(1) or "", int(m.group(2)))
    m = re.search(r"\d+", r); return ("", int(m.group()) if m else 0)

def fmt_refs(refs):
    """'Slide 12' / 'Slides 3, 5' for legacy refs; '4A p.12, 4B pp.3–5' as written for page refs."""
    legacy = [re.sub(r"^slides?\s+", "", r) for r in refs if not re.search(r"\bpp?\.", r)]
    pages = [r for r in refs if re.search(r"\bpp?\.", r)]
    parts = []
    if legacy: parts.append(("Slide " if len(legacy) == 1 and not re.search(r"[–-]", legacy[0]) else "Slides ") + ", ".join(legacy))
    if pages: parts.append(", ".join(pages))
    return ", ".join(parts)

def slide_refs(evidence):
    slides, links = [], []
    for e in evidence:
        if e["type"] == "external": links.append(f"[{e['title']}]({e['ref']})")
        elif e["type"] in ("slide_text", "slide_ink"):
            r = e["ref"].strip()
            if r not in slides: slides.append(r)
        elif e["type"] == "transcript": links.append(f"transcript {e['ref']}")
    slides.sort(key=ref_key)
    parts = [fmt_refs(slides)] if slides else []
    return "; ".join(parts + links)

def walk(items, depth=0):
    for it in items:
        yield it, depth
        yield from walk(it.get("children", []), depth + 1)

def validate(F, N, A, folder):
    E = []
    for k in ("schema_version", "lecture", "title", "topics", "summary", "dropped"):
        if k not in F: E.append(f"final.json: missing '{k}'")
    if E: return E
    if F["schema_version"] != FINAL_VERSION: E.append(f"final.json: schema_version must be {FINAL_VERSION}")
    if N.get("status") != "final": E.append("notes.json isn't final; finish the transcription first")
    try: nv = ver(N["schema_version"])
    except Exception: nv = (0,)
    if nv < MIN_NOTES: E.append(f"notes.json is v{N.get('schema_version')}; final-notes needs v1.7 or later (claim sources). Re-scan it with transcribe-notes")
    segs = {s["id"]: s for s in N["segments"]}
    claims = {i: s for i, s in segs.items() if s["type"] == "claim"}
    shots = {i: s for i, s in segs.items() if s["type"] == "screenshot"}
    code_shots = {i for i, s in shots.items() if s.get("kind") == "code"}
    if code_shots and nv < CODE_NOTES: E.append("notes.json has code screenshots but is older than v1.8 (no code_text). Upgrade it with transcribe-notes first")
    if F.get("lecture") != N.get("lecture"): E.append("final.json lecture doesn't match notes.json")
    raw_all = "\n".join(r["text"] for p in N["raw_pages"] for r in p["regions"])

    findings, gaps = [], []
    if A is not None:
        if str(A.get("schema_version")) not in AUDIT_OK: E.append(f"audit is v{A.get('schema_version')}; final-notes reads {sorted(AUDIT_OK)}")
        if A.get("lecture") != N.get("lecture"): E.append("audit lecture doesn't match notes.json")
        try:
            if ver(A.get("notes_schema_version", "0")) > nv: E.append("audit was made on a newer notes.json than this one")
        except Exception: E.append("audit has no readable notes_schema_version")
        findings, gaps = A.get("findings", []), A.get("gaps", [])
        for f in findings:
            for c in f["claim_ids"]:
                if c not in claims: E.append(f"{f['id']}: {c} isn't in notes.json; the notes changed since the audit, so re-audit")
                elif claims[c]["quote"] not in f["quote"]: E.append(f"{f['id']}: quote of {c} has changed since the audit; re-audit")
    elif F["summary"]:
        E.append("no audit: leave summary empty (a summary is only written from audited notes)")

    placed_claims, placed_shots, placed_gaps = {}, {}, {}
    def place(d, key, where):
        if key in d: E.append(f"{key} is placed twice ({d[key]} and {where})")
        else: d[key] = where
    continuation = {s["id"] for s in shots.values() if s.get("continues")}
    topic_names = [t.get("name") for t in F["topics"]]
    if len(set(topic_names)) != len(topic_names): E.append("topic names must be unique")
    for t in F["topics"]:
        where_t = t.get("name", "?")
        if not t.get("groups"): E.append(f"topic '{where_t}' has no groups")
        heads = [g.get("heading") for g in t.get("groups", [])]
        if len(set(heads)) != len(heads) or not all(heads): E.append(f"topic '{where_t}': group headings must be non-empty and unique")
        topic_has_code = any(segs.get(it.get("screenshot"), {}).get("kind") == "code"
                             for g in t.get("groups", []) for it, _ in walk(g.get("items", [])))
        for g in t.get("groups", []):
            where = f"{where_t} > {g.get('heading')}"
            for it, depth in walk(g.get("items", [])):
                kinds = ITEM_KINDS & set(it)
                if len(kinds) != 1: E.append(f"{where}: each item has exactly one of {sorted(ITEM_KINDS)}"); continue
                kind = kinds.pop()
                if it.get("children") and kind != "line": E.append(f"{where}: only line items have children")
                if kind == "line":
                    L = it["line"]
                    ids = L.get("claims", [])
                    if not ids and not L.get("prompt"): E.append(f"{where}: a line needs claims or a prompt")
                    for c in ids:
                        if c not in claims: E.append(f"{where}: {c} isn't a claim"); continue
                        if claims[c].get("source") == "ai": E.append(f"{where}: {c} is AI text; it goes in an ai box, not a line")
                        place(placed_claims, c, where)
                    for k in ("prompt", "after"):
                        if L.get(k) and L[k].strip().rstrip(":?").strip() not in raw_all:
                            E.append(f"{where}: {k} '{L[k]}' isn't in the user's notes; prompts are the user's own labels")
                    if L.get("label") is not None and not str(L["label"]).strip(): E.append(f"{where}: empty label")
                    seps = L.get("seps")
                    if seps is not None and (not isinstance(seps, list) or len(seps) != max(len(ids) - 1, 0)):
                        E.append(f"{where}: seps needs one separator between each pair of claims")
                    for f in findings:
                        inside = [c for c in f["claim_ids"] if c in ids]
                        if inside and len(inside) != len(f["claim_ids"]):
                            E.append(f"{where}: {f['id']} covers {f['claim_ids']}; put them all on one line")
                elif kind == "screenshot":
                    s = it["screenshot"]
                    if s not in shots: E.append(f"{where}: {s} isn't a screenshot"); continue
                    if s in continuation: E.append(f"{where}: {s} continues another code screenshot; place the first one only")
                    place(placed_shots, s, where)
                elif kind == "gaps":
                    for r in it["gaps"]: place(placed_gaps, r, where)
                elif kind == "ai":
                    for c in it["ai"]:
                        if c not in claims: E.append(f"{where}: {c} isn't a claim"); continue
                        if claims[c].get("source") != "ai": E.append(f"{where}: {c} isn't AI text; it belongs on a line")
                        place(placed_claims, c, where)
                elif kind == "example":
                    x = it["example"]
                    for k in ("language", "code", "illustrates"):
                        if not x.get(k): E.append(f"{where}: example needs '{k}'")
                    if topic_has_code and not x.get("requested_by_user"):
                        E.append(f"{where}: this topic already has code from the notes; agent examples only when there is none or the user asked")
                    if x.get("language") == "python" and x.get("code"):
                        try: ast.parse(x["code"])
                        except SyntaxError as e: E.append(f"{where}: example doesn't parse ({e.msg}, line {e.lineno})")
    for r in F.get("intro_gaps", []): place(placed_gaps, r, "intro")
    for d in F["dropped"]:
        c = d.get("id")
        if c not in claims: E.append(f"dropped: {c} isn't a claim"); continue
        if claims[c].get("source") != "ai": E.append(f"dropped: {c} is the user's own note; only junk AI text may be dropped")
        if not d.get("reason"): E.append(f"dropped: {c} needs a reason")
        place(placed_claims, c, "dropped")

    for c in claims:
        if c not in placed_claims: E.append(f"{c} is missing from the page")
    for s in shots:
        if s not in placed_shots and s not in continuation: E.append(f"{s} (screenshot) is missing from the page")
    ranks = {g["rank"] for g in gaps}
    for r in placed_gaps:
        if r not in ranks: E.append(f"gap {r} isn't in the audit")
    for r in ranks:
        if r not in placed_gaps: E.append(f"gap {r} isn't placed")
    for s in shots.values():
        if s.get("kind") != "code" and not os.path.exists(os.path.join(folder, s.get("image", ""))):
            E.append(f"{s['id']}: image missing ({s.get('image')})")

    if A is not None:
        if not F["summary"]: E.append("summary: write one paragraph per topic")
        sum_heads = [p.get("heading") for p in F["summary"]]
        for t in topic_names:
            if t not in sum_heads: E.append(f"summary: no paragraph for topic '{t}'")
        for p in F["summary"]:
            if not p.get("text", "").strip(): E.append(f"summary '{p.get('heading')}': empty text")
            if not re.search(r"\d", str(p.get("slides", ""))): E.append(f"summary '{p.get('heading')}': cite the slides it draws on")
    gen = [p.get("text", "") for p in F["summary"]] + [F.get("summary_close", "")] + [F["title"]]
    for t, it in ((t, it) for t in F["topics"] for g in t.get("groups", []) for it, _ in walk(g.get("items", []))):
        if "screenshot" in it and it.get("caption"): gen.append(it["caption"])
    low = "\n".join(gen).lower()
    for w in BANNED:
        if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", low): E.append(f"generated text uses '{w}' (no-ai-slop); rewrite it")
    if re.search(r"\b(?:is|isn't|it's) not (?:just |only )?\w+[^.]{0,40}[.,;]\s*(?:it's|it is)\b", low):
        E.append("generated text uses a 'not X, it's Y' contrast; state Y directly")
    return E

def code_chain(shots, head):
    chain, cur = [shots[head]], shots[head]
    nxt = {s.get("continues"): s for s in shots.values() if s.get("continues")}
    while cur["id"] in nxt: cur = nxt[cur["id"]]; chain.append(cur)
    return "\n".join(c["code_text"].rstrip("\n") for c in chain), chain[0].get("language", "")

def render(F, N, A, folder):
    segs = {s["id"]: s for s in N["segments"]}
    shots = {i: s for i, s in segs.items() if s["type"] == "screenshot"}
    findings = A.get("findings", []) if A else []
    gaps = {g["rank"]: g for g in (A.get("gaps", []) if A else [])}
    by_claim = {c: f for f in findings for c in f["claim_ids"]}
    course, week = N["course"], int(N["week"])
    prefix = f"{course}_w{week:02d}_"
    attach = os.path.join(folder, "attachments")
    img_name = lambda s: prefix + re.sub(r"[\s-]+", "_", re.sub(r"^w\d+_", "", os.path.basename(s["image"]))).lower()
    heading_of, label_of = {}, {}
    for t in F["topics"]:
        for g in t["groups"]:
            for it, _ in walk(g["items"]):
                for c in it.get("line", {}).get("claims", []):
                    heading_of[c] = g["heading"]; label_of[c] = it["line"].get("label") or it["line"].get("prompt")

    def claim_text(c, strike):
        s = segs[c]; q = s["quote"]
        if s.get("format") == "latex": q = f"${q}$"
        elif s.get("format") == "diagram": q = f"*(diagram)* {q}"
        elif s.get("format") == "code" and "\n" not in q: q = f"`{q}`"  # one-line handwritten code stays inline
        return f"~~{q}~~" if strike else q

    def callout(f, pad):
        kind, title = CALLOUT[f["verdict"]]
        body = [f["issue"]]
        if f.get("correct_per_source"): body.append(f"**Correct per source:** {f['correct_per_source']}")
        refs = slide_refs(f.get("evidence", []))
        text = " ".join(body) + (f" *({refs})*" if refs else "")
        return [f"{pad}> [!{kind}] {title}", f"{pad}> {text}"]

    def gap_box(ranks, pad, title="From the slides (not in your notes)"):
        out = [f"{pad}> [!info]- {title}"]
        for r in ranks:
            g = gaps[r]
            out.append(f"{pad}> - {g['summary']} *({fmt_refs(g['slides'])})*")
        return out

    def items_md(items, depth, ordered=False):
        out, n = [], 0
        pad = "   " * depth if depth else ""
        for it in items:
            if "line" in it:
                L = it["line"]; ids = L.get("claims", []); n += 1
                bullet = f"{n}." if ordered else "-"
                code_claims = [c for c in ids if segs[c].get("format") == "code" and "\n" in segs[c]["quote"]]
                parts = [claim_text(c, by_claim.get(c, {}).get("verdict") == "incorrect") for c in ids if c not in code_claims]
                seps = L.get("seps") or [" "] * max(len(parts) - 1, 0)
                text = parts[0] if parts else ""
                for sep, p in zip(seps, parts[1:]): text += sep + p
                head = ""
                if L.get("label"): head += f"`{L['label']}` → "
                if L.get("prompt"):
                    pr = L["prompt"]; head += (f"**{pr}**" if pr.endswith(":") or not ids else f"*{pr}*") + (" " if text else "")
                inner = pad + (" " * (len(bullet) + 1))
                if L.get("after"): text += f" *{L['after']}*"
                out.append(f"{pad}{bullet} {head}{text}".rstrip())
                for c in code_claims:
                    out += [f"{inner}```", *[f"{inner}{l}" for l in segs[c]["quote"].splitlines()], f"{inner}```"]
                done = set()
                for c in ids:
                    f = by_claim.get(c)
                    if f and f["id"] not in done: done.add(f["id"]); out += callout(f, inner)
                if it.get("children"):
                    out += items_md(it["children"], depth + 1, ordered=bool(L.get("ordered")))
            elif "screenshot" in it:
                s = shots[it["screenshot"]]
                out.append("")
                if it.get("caption"): out += [f"{pad}{it['caption']}", ""]
                if s.get("kind") == "code":
                    code, lang = code_chain(shots, s["id"])
                    out += [f"{pad}```{lang}", *[f"{pad}{l}" if l else "" for l in code.splitlines()], f"{pad}```"]
                else:
                    out.append(f"{pad}![[{img_name(s)}]]")
                out.append("")
            elif "gaps" in it:
                out += [""] + gap_box(it["gaps"], pad) + [""]
            elif "ai" in it:
                out += ["", f"{pad}> [!quote]- AI notes (not audited)"]
                for c in it["ai"]: out.append(f"{pad}> {segs[c]['quote']}")
                out.append("")
            elif "example" in it:
                x = it["example"]
                out += ["", f"{pad}> [!example]- Agent generated (not from lecture): {x['illustrates']}",
                        f"{pad}> ```{x['language']}", *[f"{pad}> {l}" for l in x["code"].rstrip("\n").splitlines()],
                        f"{pad}> ```", ""]
        return out

    S = A["summary"] if A else None
    fm = ["---", f"course: {course}", f"week: {week}", f"lecture: {N['lecture']}",
          f"topics: [{', '.join(t['name'] for t in F['topics'])}]",
          f"sources: [notes.json v{N['schema_version']}" + (f", {F['_audit_file']} v{A['schema_version']}]" if A else "]"),
          f"audited: {'true' if A else 'false'}"]
    if A: fm.append(f"findings: {{ incorrect: {S['incorrect']}, imprecise: {S['imprecise']}, unfinished: {S['unfinished']}, cannot_verify: {S['cannot_verify']}, gaps: {len(gaps)} }}")
    fm += ["generated: final-notes", f"tags: [{course.lower()}]", "---", ""]
    out = fm + [f"# {course} · Week {week}: {F['title']}", ""]
    if A:
        inc = [f for f in findings if f["verdict"] == "incorrect"]
        line = f"**{S['incorrect']} incorrect** · {S['imprecise']} imprecise"
        if S["unfinished"]: line += f" · {S['unfinished']} unfinished"
        if S["cannot_verify"]: line += f" · {S['cannot_verify']} can't verify"
        line += f" · {len(gaps)} slide points missing from your notes"
        out += ["> [!summary] Check before your quiz", f"> {line}"]
        for f in inc:
            q = " ".join(segs[c]["quote"] for c in f["claim_ids"])
            lab = label_of.get(f["claim_ids"][0])
            lab = (f"`{lab}`: " if lab and not lab.endswith(":") else f"**{lab}** " if lab else "")
            out.append(f"> - {lab}~~{q}~~ → [[#{heading_of.get(f['claim_ids'][0], '')}]]")
        out.append("")
    else:
        out += ["> [!warning] Not audited yet", "> These notes haven't been checked against the slides. Run audit-notes, then rebuild this page.", ""]
    if F.get("intro_gaps"):
        out += gap_box(F["intro_gaps"], "", "From the lecture intro (not in your notes)") + [""]
    for t in F["topics"]:
        out += ["---", "", f"## {t['name']}", ""]
        for g in t["groups"]:
            out += [f"### {g['heading']}", ""] + items_md(g["items"], 0) + [""]
    if F["summary"]:
        out += ["---", "", "## Week summary (generated from these notes)", ""]
        for p in F["summary"]:
            out += [f"**{p['heading']}.** {p['text'].strip()} *({p['slides']})*", ""]
        if F.get("summary_close"): out += [f"**Tying the week together.** {F['summary_close'].strip()}", ""]
    md = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"

    os.makedirs(attach, exist_ok=True)
    for s in shots.values():
        if s.get("kind") != "code": shutil.copyfile(os.path.join(folder, s["image"]), os.path.join(attach, img_name(s)))
    page = os.path.join(folder, f"{course}_w{week:02d}.md")
    open(page, "w").write(md)
    return page

if __name__ == "__main__":
    a = sys.argv
    if len(a) < 2: print(__doc__); sys.exit(2)
    folder = a[1]
    fpath = a[a.index("--final") + 1] if "--final" in a else os.path.join(folder, "final.json")
    N = json.load(open(os.path.join(folder, "notes.json")))
    ap = latest_audit(folder)
    A = json.load(open(ap)) if ap else None
    F = json.load(open(fpath))
    F["_audit_file"] = os.path.basename(ap) if ap else None
    print(f"notes.json v{N.get('schema_version')} · audit: {os.path.basename(ap) + ' v' + str(A.get('schema_version')) if ap else 'none'}")
    E = validate(F, N, A, folder)
    if E:
        print("ERRORS"); [print(" -", e) for e in E]; sys.exit(1)
    page = render(F, N, A, folder)
    print(f"OK: wrote {page} and attachments/")
