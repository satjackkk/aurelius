"""Checks on final.json against notes.json and the latest audit, before anything is rendered.

validate() runs the sections in order: inputs (versions, lecture, audit still matching the notes),
placement (every item, checked by a handler per item kind), completeness (everything placed
exactly once), then the generated text. Each section is a generator of error strings."""
import ast, os, re
from final_io import ver, walk

FINAL_VERSION = "0.1"
MIN_NOTES, CODE_NOTES = (1, 7), (1, 8)
AUDIT_OK = {"0.3", "0.4"}
ITEM_KINDS = {"line", "screenshot", "gaps", "ai", "example"}
TOP_LEVEL = ("schema_version", "lecture", "title", "topics", "summary", "dropped")
# Patterns from no-ai-slop that have no place in study notes. Checked in generated text only.
BANNED = ["delve", "foster", "leverage", "utilize", "facilitate", "empower", "streamline", "robust",
          "cutting-edge", "paradigm shift", "game changer", "tapestry", "realm", "beacon", "multifaceted",
          "meticulous", "intricate", "paramount", "transformative", "elevate", "embark", "supercharge",
          "harness", "ever-evolving", "it's worth noting", "it is worth noting", "it's important to note",
          "at its core", "in today's world", "the reality is", "in this lecture", "this lecture explored",
          "let's dive", "crucial", "crucially", "key takeaway", "in summary", "in conclusion"]
NOT_X_ITS_Y = re.compile(r"\b(?:is|isn't|it's) not (?:just |only )?\w+[^.]{0,40}[.,;]\s*(?:it's|it is)\b")


class Ctx:
    """The three inputs, indexed once, plus what has been placed so far."""
    def __init__(self, F, N, A, folder):
        self.F, self.N, self.A, self.folder = F, N, A, folder
        self.segs = {s["id"]: s for s in N["segments"]}
        self.claims = {i: s for i, s in self.segs.items() if s["type"] == "claim"}
        self.shots = {i: s for i, s in self.segs.items() if s["type"] == "screenshot"}
        self.continuation = {s["id"] for s in self.shots.values() if s.get("continues")}
        self.raw_all = "\n".join(r["text"] for p in N["raw_pages"] for r in p["regions"])
        self.findings = A.get("findings", []) if A is not None else []
        self.gaps = A.get("gaps", []) if A is not None else []
        try: self.nv = ver(N["schema_version"])
        except Exception: self.nv = (0,)
        self.placed_claims, self.placed_shots, self.placed_gaps = {}, {}, {}

    def place(self, d, key, where):
        if key in d: return f"{key} is placed twice ({d[key]} and {where})"
        d[key] = where


# ---------- inputs ----------

def inputs(c):
    F, N, A = c.F, c.N, c.A
    if F["schema_version"] != FINAL_VERSION: yield f"final.json: schema_version must be {FINAL_VERSION}"
    if N.get("status") != "final": yield "notes.json isn't final; finish the transcription first"
    if c.nv < MIN_NOTES: yield f"notes.json is v{N.get('schema_version')}; final-notes needs v1.7 or later (claim sources). Re-scan it with transcribe-notes"
    if any(s.get("kind") == "code" for s in c.shots.values()) and c.nv < CODE_NOTES:
        yield "notes.json has code screenshots but is older than v1.8 (no code_text). Upgrade it with transcribe-notes first"
    if F.get("lecture") != N.get("lecture"): yield "final.json lecture doesn't match notes.json"
    if A is None:
        if F["summary"]: yield "no audit: leave summary empty (a summary is only written from audited notes)"
        return
    if str(A.get("schema_version")) not in AUDIT_OK: yield f"audit is v{A.get('schema_version')}; final-notes reads {sorted(AUDIT_OK)}"
    if A.get("lecture") != N.get("lecture"): yield "audit lecture doesn't match notes.json"
    try:
        if ver(A.get("notes_schema_version", "0")) > c.nv: yield "audit was made on a newer notes.json than this one"
    except Exception: yield "audit has no readable notes_schema_version"
    for f in c.findings:   # the audit must still describe these notes
        for i in f["claim_ids"]:
            if i not in c.claims: yield f"{f['id']}: {i} isn't in notes.json; the notes changed since the audit, so re-audit"
            elif c.claims[i]["quote"] not in f["quote"]: yield f"{f['id']}: quote of {i} has changed since the audit; re-audit"


# ---------- one handler per item kind ----------

def check_line(c, it, where, topic_has_code):
    L = it["line"]; ids = L.get("claims", [])
    if not ids and not L.get("prompt"): yield f"{where}: a line needs claims or a prompt"
    for i in ids:
        if i not in c.claims: yield f"{where}: {i} isn't a claim"; continue
        if c.claims[i].get("source") == "ai": yield f"{where}: {i} is AI text; it goes in an ai box, not a line"
        e = c.place(c.placed_claims, i, where)
        if e: yield e
    for k in ("prompt", "after"):
        if L.get(k) and L[k].strip().rstrip(":?").strip() not in c.raw_all:
            yield f"{where}: {k} '{L[k]}' isn't in the user's notes; prompts are the user's own labels"
    if L.get("label") is not None and not str(L["label"]).strip(): yield f"{where}: empty label"
    seps = L.get("seps")
    if seps is not None and (not isinstance(seps, list) or len(seps) != max(len(ids) - 1, 0)):
        yield f"{where}: seps needs one separator between each pair of claims"
    for f in c.findings:
        inside = [x for x in f["claim_ids"] if x in ids]
        if inside and len(inside) != len(f["claim_ids"]): yield f"{where}: {f['id']} covers {f['claim_ids']}; put them all on one line"

def check_screenshot(c, it, where, topic_has_code):
    s = it["screenshot"]
    if s not in c.shots: yield f"{where}: {s} isn't a screenshot"; return
    if s in c.continuation: yield f"{where}: {s} continues another code screenshot; place the first one only"
    e = c.place(c.placed_shots, s, where)
    if e: yield e

def check_gaps(c, it, where, topic_has_code):
    for r in it["gaps"]:
        e = c.place(c.placed_gaps, r, where)
        if e: yield e

def check_ai(c, it, where, topic_has_code):
    for i in it["ai"]:
        if i not in c.claims: yield f"{where}: {i} isn't a claim"; continue
        if c.claims[i].get("source") != "ai": yield f"{where}: {i} isn't AI text; it belongs on a line"
        e = c.place(c.placed_claims, i, where)
        if e: yield e

def check_example(c, it, where, topic_has_code):
    x = it["example"]
    for k in ("language", "code", "illustrates"):
        if not x.get(k): yield f"{where}: example needs '{k}'"
    if topic_has_code and not x.get("requested_by_user"):
        yield f"{where}: this topic already has code from the notes; agent examples only when there is none or the user asked"
    if x.get("language") == "python" and x.get("code"):
        try: ast.parse(x["code"])
        except SyntaxError as e: yield f"{where}: example doesn't parse ({e.msg}, line {e.lineno})"

CHECK_ITEM = {"line": check_line, "screenshot": check_screenshot, "gaps": check_gaps, "ai": check_ai, "example": check_example}


# ---------- placement and completeness ----------

def placement(c):
    names = [t.get("name") for t in c.F["topics"]]
    if len(set(names)) != len(names): yield "topic names must be unique"
    for t in c.F["topics"]:
        tname = t.get("name", "?")
        if not t.get("groups"): yield f"topic '{tname}' has no groups"
        heads = [g.get("heading") for g in t.get("groups", [])]
        if len(set(heads)) != len(heads) or not all(heads): yield f"topic '{tname}': group headings must be non-empty and unique"
        topic_has_code = any(c.segs.get(it.get("screenshot"), {}).get("kind") == "code"
                             for g in t.get("groups", []) for it, _ in walk(g.get("items", [])))
        for g in t.get("groups", []):
            where = f"{tname} > {g.get('heading')}"
            for it, _ in walk(g.get("items", [])):
                kinds = ITEM_KINDS & set(it)
                if len(kinds) != 1: yield f"{where}: each item has exactly one of {sorted(ITEM_KINDS)}"; continue
                kind = kinds.pop()
                if it.get("children") and kind != "line": yield f"{where}: only line items have children"
                yield from CHECK_ITEM[kind](c, it, where, topic_has_code)
    for r in c.F.get("intro_gaps", []):
        e = c.place(c.placed_gaps, r, "intro")
        if e: yield e
    for d in c.F["dropped"]:
        i = d.get("id")
        if i not in c.claims: yield f"dropped: {i} isn't a claim"; continue
        if c.claims[i].get("source") != "ai": yield f"dropped: {i} is the user's own note; only junk AI text may be dropped"
        if not d.get("reason"): yield f"dropped: {i} needs a reason"
        e = c.place(c.placed_claims, i, "dropped")
        if e: yield e

def completeness(c):
    for i in c.claims:
        if i not in c.placed_claims: yield f"{i} is missing from the page"
    for s in c.shots:
        if s not in c.placed_shots and s not in c.continuation: yield f"{s} (screenshot) is missing from the page"
    ranks = {g["rank"] for g in c.gaps}
    for r in c.placed_gaps:
        if r not in ranks: yield f"gap {r} isn't in the audit"
    for r in ranks:
        if r not in c.placed_gaps: yield f"gap {r} isn't placed"
    for s in c.shots.values():
        if s.get("kind") != "code" and not os.path.exists(os.path.join(c.folder, s.get("image", ""))):
            yield f"{s['id']}: image missing ({s.get('image')})"


# ---------- the generated text ----------

def summary(c):
    if c.A is None: return
    F = c.F
    if not F["summary"]: yield "summary: write one paragraph per topic"
    heads = [p.get("heading") for p in F["summary"]]
    for t in (t.get("name") for t in F["topics"]):
        if t not in heads: yield f"summary: no paragraph for topic '{t}'"
    for p in F["summary"]:
        if not p.get("text", "").strip(): yield f"summary '{p.get('heading')}': empty text"
        if not re.search(r"\d", str(p.get("slides", ""))): yield f"summary '{p.get('heading')}': cite the slides it draws on"

def generated_text(c):
    F = c.F
    gen = [p.get("text", "") for p in F["summary"]] + [F.get("summary_close", "")] + [F["title"]]
    gen += [it["caption"] for t in F["topics"] for g in t.get("groups", []) for it, _ in walk(g.get("items", []))
            if "screenshot" in it and it.get("caption")]
    low = "\n".join(gen).lower()
    for w in BANNED:
        if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", low): yield f"generated text uses '{w}' (no-ai-slop); rewrite it"
    if NOT_X_ITS_Y.search(low): yield "generated text uses a 'not X, it's Y' contrast; state Y directly"


def validate(F, N, A, folder):
    missing = [f"final.json: missing '{k}'" for k in TOP_LEVEL if k not in F]
    if missing: return missing
    c = Ctx(F, N, A, folder)
    return [e for section in (inputs, placement, completeness, summary, generated_text) for e in section(c)]
