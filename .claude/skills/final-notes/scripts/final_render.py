"""Render a checked final.json as the Obsidian study page. No checks here (that's final_rules.py).

Page = front matter, title, the "check before your quiz" box, intro gaps, topics, week summary.
Group items are rendered by one function per item kind (RENDER_ITEM)."""
import os, re, shutil
from final_io import walk

CALLOUT = {"incorrect": ("danger", "Incorrect"), "imprecise": ("warning", "Imprecise"),
           "unfinished": ("note", "Unfinished"), "cannot_verify": ("note", "Can't verify")}


# ---------- slide references ----------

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
    return "; ".join(([fmt_refs(slides)] if slides else []) + links)


class Page:
    """Everything rendering needs, indexed once."""
    def __init__(self, F, N, A, folder):
        self.F, self.N, self.A, self.folder = F, N, A, folder
        self.segs = {s["id"]: s for s in N["segments"]}
        self.shots = {i: s for i, s in self.segs.items() if s["type"] == "screenshot"}
        self.findings = A.get("findings", []) if A else []
        self.gaps = {g["rank"]: g for g in (A.get("gaps", []) if A else [])}
        self.by_claim = {c: f for f in self.findings for c in f["claim_ids"]}
        self.course, self.week = N["course"], int(N["week"])
        self.heading_of, self.label_of = {}, {}
        for t in F["topics"]:
            for g in t["groups"]:
                for it, _ in walk(g["items"]):
                    for c in it.get("line", {}).get("claims", []):
                        self.heading_of[c] = g["heading"]; self.label_of[c] = it["line"].get("label") or it["line"].get("prompt")

    def img_name(self, s):
        return f"{self.course}_w{self.week:02d}_" + re.sub(r"[\s-]+", "_", re.sub(r"^w\d+_", "", os.path.basename(s["image"]))).lower()

    def code_chain(self, head):
        chain, cur = [self.shots[head]], self.shots[head]
        nxt = {s.get("continues"): s for s in self.shots.values() if s.get("continues")}
        while cur["id"] in nxt: cur = nxt[cur["id"]]; chain.append(cur)
        return "\n".join(c["code_text"].rstrip("\n") for c in chain), chain[0].get("language", "")

    def claim_text(self, c, strike):
        s = self.segs[c]; q = s["quote"]
        fmt = s.get("format")
        if fmt == "latex": q = f"${q}$"
        elif fmt == "diagram": q = f"*(diagram)* {q}"
        elif fmt == "code" and "\n" not in q: q = f"`{q}`"  # one-line handwritten code stays inline
        return f"~~{q}~~" if strike else q

    def callout(self, f, pad):
        kind, title = CALLOUT[f["verdict"]]
        body = [f["issue"]] + ([f"**Correct per source:** {f['correct_per_source']}"] if f.get("correct_per_source") else [])
        refs = slide_refs(f.get("evidence", []))
        return [f"{pad}> [!{kind}] {title}", f"{pad}> " + " ".join(body) + (f" *({refs})*" if refs else "")]

    def gap_box(self, ranks, pad, title="From the slides (not in your notes)"):
        return [f"{pad}> [!info]- {title}"] + [f"{pad}> - {self.gaps[r]['summary']} *({fmt_refs(self.gaps[r]['slides'])})*" for r in ranks]

    def items(self, items, depth, ordered=False):
        out, n, pad = [], 0, "   " * depth
        for it in items:
            kind = next(k for k in RENDER_ITEM if k in it)
            if kind == "line": n += 1
            out += RENDER_ITEM[kind](self, it, pad, depth, f"{n}." if ordered else "-")
        return out


# ---------- one renderer per item kind: (page, item, pad, depth, bullet) -> lines ----------

def line_md(P, it, pad, depth, bullet):
    L = it["line"]; ids = L.get("claims", [])
    code_claims = [c for c in ids if P.segs[c].get("format") == "code" and "\n" in P.segs[c]["quote"]]
    parts = [P.claim_text(c, P.by_claim.get(c, {}).get("verdict") == "incorrect") for c in ids if c not in code_claims]
    seps = L.get("seps") or [" "] * max(len(parts) - 1, 0)
    text = parts[0] if parts else ""
    for sep, p in zip(seps, parts[1:]): text += sep + p
    head = f"`{L['label']}` → " if L.get("label") else ""
    if L.get("prompt"):
        pr = L["prompt"]; head += (f"**{pr}**" if pr.endswith(":") or not ids else f"*{pr}*") + (" " if text else "")
    if L.get("after"): text += f" *{L['after']}*"
    inner = pad + " " * (len(bullet) + 1)
    out = [f"{pad}{bullet} {head}{text}".rstrip()]
    for c in code_claims:
        out += [f"{inner}```", *[f"{inner}{l}" for l in P.segs[c]["quote"].splitlines()], f"{inner}```"]
    done = set()
    for c in ids:
        f = P.by_claim.get(c)
        if f and f["id"] not in done: done.add(f["id"]); out += P.callout(f, inner)
    if it.get("children"): out += P.items(it["children"], depth + 1, ordered=bool(L.get("ordered")))
    return out

def screenshot_md(P, it, pad, depth, bullet):
    s = P.shots[it["screenshot"]]
    out = [""] + ([f"{pad}{it['caption']}", ""] if it.get("caption") else [])
    if s.get("kind") == "code":
        code, lang = P.code_chain(s["id"])
        out += [f"{pad}```{lang}", *[f"{pad}{l}" if l else "" for l in code.splitlines()], f"{pad}```"]
    else:
        out.append(f"{pad}![[{P.img_name(s)}]]")
    return out + [""]

def gaps_md(P, it, pad, depth, bullet):
    return [""] + P.gap_box(it["gaps"], pad) + [""]

def ai_md(P, it, pad, depth, bullet):
    return ["", f"{pad}> [!quote]- AI notes (not audited)"] + [f"{pad}> {P.segs[c]['quote']}" for c in it["ai"]] + [""]

def example_md(P, it, pad, depth, bullet):
    x = it["example"]
    return ["", f"{pad}> [!example]- Agent generated (not from lecture): {x['illustrates']}",
            f"{pad}> ```{x['language']}", *[f"{pad}> {l}" for l in x["code"].rstrip("\n").splitlines()], f"{pad}> ```", ""]

RENDER_ITEM = {"line": line_md, "screenshot": screenshot_md, "gaps": gaps_md, "ai": ai_md, "example": example_md}


# ---------- page sections ----------

def front_matter(P):
    F, N, A = P.F, P.N, P.A
    fm = ["---", f"course: {P.course}", f"week: {P.week}", f"lecture: {N['lecture']}",
          f"topics: [{', '.join(t['name'] for t in F['topics'])}]",
          f"sources: [notes.json v{N['schema_version']}" + (f", {F['_audit_file']} v{A['schema_version']}]" if A else "]"),
          f"audited: {'true' if A else 'false'}"]
    if A:
        S = A["summary"]
        fm.append(f"findings: {{ incorrect: {S['incorrect']}, imprecise: {S['imprecise']}, unfinished: {S['unfinished']}, cannot_verify: {S['cannot_verify']}, gaps: {len(P.gaps)} }}")
    return fm + ["generated: final-notes", f"tags: [{P.course.lower()}]", "---", ""]

def check_box(P):
    if not P.A:
        return ["> [!warning] Not audited yet", "> These notes haven't been checked against the slides. Run audit-notes, then rebuild this page.", ""]
    S = P.A["summary"]
    line = f"**{S['incorrect']} incorrect** · {S['imprecise']} imprecise"
    if S["unfinished"]: line += f" · {S['unfinished']} unfinished"
    if S["cannot_verify"]: line += f" · {S['cannot_verify']} can't verify"
    out = ["> [!summary] Check before your quiz", f"> {line} · {len(P.gaps)} slide points missing from your notes"]
    for f in (f for f in P.findings if f["verdict"] == "incorrect"):
        q = " ".join(P.segs[c]["quote"] for c in f["claim_ids"])
        lab = P.label_of.get(f["claim_ids"][0])
        lab = f"`{lab}`: " if lab and not lab.endswith(":") else f"**{lab}** " if lab else ""
        out.append(f"> - {lab}~~{q}~~ → [[#{P.heading_of.get(f['claim_ids'][0], '')}]]")
    return out + [""]

def body(P):
    out = P.gap_box(P.F["intro_gaps"], "", "From the lecture intro (not in your notes)") + [""] if P.F.get("intro_gaps") else []
    for t in P.F["topics"]:
        out += ["---", "", f"## {t['name']}", ""]
        for g in t["groups"]: out += [f"### {g['heading']}", ""] + P.items(g["items"], 0) + [""]
    return out

def week_summary(P):
    F = P.F
    if not F["summary"]: return []
    out = ["---", "", "## Week summary (generated from these notes)", ""]
    for p in F["summary"]: out += [f"**{p['heading']}.** {p['text'].strip()} *({p['slides']})*", ""]
    if F.get("summary_close"): out += [f"**Tying the week together.** {F['summary_close'].strip()}", ""]
    return out


def render(F, N, A, folder):
    P = Page(F, N, A, folder)
    out = front_matter(P) + [f"# {P.course} · Week {P.week}: {F['title']}", ""] + check_box(P) + body(P) + week_summary(P)
    md = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"
    attach = os.path.join(folder, "attachments")
    os.makedirs(attach, exist_ok=True)
    for s in P.shots.values():
        if s.get("kind") != "code": shutil.copyfile(os.path.join(folder, s["image"]), os.path.join(attach, P.img_name(s)))
    page = os.path.join(folder, f"{P.course}_w{P.week:02d}.md")
    open(page, "w", encoding="utf-8").write(md)
    return page
