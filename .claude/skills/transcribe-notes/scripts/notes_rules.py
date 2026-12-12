"""Validation rules for notes.json (schema v1.4 to v1.8).

Each rule is a small generator that yields error strings. Rules register themselves with
@doc_rule (whole file) or @seg_rule("claim" | "screenshot") and run in the order written,
so errors come out per segment in reading order. validate() is the only entry point."""
import ast, os, re
from dataclasses import dataclass, field

STATUS = {"needs_input", "final"}
FORMAT = {"text", "code", "latex", "diagram"}
KIND = {"slide", "diagram", "code", "external"}
INPUT = {"handwritten", "typed"}
INK = {"orange", "blue", "red", "black", "typed"}
FLAG = {"unclear_word", "uncertain_word", "spelling_fixed", "unmatched_screenshot", "diagram", "code_cut_off", "code_syntax"}
INK_MARK = {"underline", "circle", "box", "highlight", "strike", "tick", "bar", "arrow", "hatching"}
SOURCE = {"handwritten", "ai", "external"}
CODE_KEYS = ("code_text", "language", "continues")
BLOCKING = {"unclear_word"}
ENDINGS = ("s", "es", "d", "ed", "ing")
TOP_LEVEL = ("schema_version", "lecture", "status", "next_id", "next_seg_id", "raw_pages", "segments")
# (segment type, field) -> allowed values; one table instead of a line per field
ALLOWED = {("screenshot", "kind"): KIND, ("claim", "format"): FORMAT, ("claim", "input"): INPUT, ("claim", "ink"): INK}

num = lambda i: int(i.split("-")[1])
flag_types = lambda s: {f.get("type") for f in s.get("flags", [])}
has_flag = lambda s, t: t in flag_types(s)
starts_with_tag = lambda text, tag: text.lstrip().upper().startswith(tag)


@dataclass
class Ctx:
    """Everything the rules need, computed once."""
    doc: dict
    base: str
    slides: set | None
    raw: dict = field(default_factory=dict)
    shots: dict = field(default_factory=dict)
    version: tuple = (0,)
    version_ok: bool = True

    @classmethod
    def build(cls, doc, base, slides=None):
        c = cls(doc, base, slides)
        c.raw = {(p["page"], r["region"]): r["text"] for p in doc["raw_pages"] for r in p["regions"]}
        c.shots = {s["id"]: s for s in doc["segments"] if s["type"] == "screenshot"}
        try: c.version = tuple(int(x) for x in str(doc["schema_version"]).split("."))
        except ValueError: c.version, c.version_ok = (0,), False
        return c

    def since(self, *v): return self.version >= v
    def region_text(self, s): return self.raw.get((s.get("page"), s.get("region")))
    @property
    def final(self): return self.doc["status"] == "final"


DOC_RULES, SEG_RULES = [], {"*": [], "screenshot": [], "claim": []}  # "*" runs on every segment first
def doc_rule(f): DOC_RULES.append(f); return f
def seg_rule(*types):
    def deco(f):
        for t in types: SEG_RULES[t].append(f)
        return f
    return deco


# ---------- whole-file rules ----------

@doc_rule
def status(c):
    if c.doc["status"] not in STATUS: yield "bad status"
    unclear = any(has_flag(s, "unclear_word") for s in c.doc["segments"])
    if c.doc["status"] == "needs_input" and not unclear:
        yield "status is needs_input but nothing is unreadable; set it to final"

@doc_rule
def ids_and_positions(c):
    segs = c.doc["segments"]
    ids = [s["id"] for s in segs]
    retired = set(c.doc.get("retired_ids", []))
    if len(ids) != len(set(ids)): yield "duplicate ids"
    if retired & set(ids): yield f"retired ids in use: {sorted(retired & set(ids))}"
    pos = [s["position"] for s in segs]
    if pos != sorted(set(pos)): yield "positions must be unique and ascending in array order"
    every = ids + list(retired)
    for prefix, key, what in (("claim-", "next_id", "claim"), ("seg-", "next_seg_id", "seg")):
        nums = [num(i) for i in every if i.startswith(prefix)]
        if nums and c.doc[key] <= max(nums): yield f"{key} must exceed every {what} id (incl. retired)"

@doc_rule
def schema_version(c):
    if not c.version_ok: yield "schema_version must look like 1.6"


# ---------- rules for every segment ----------

@seg_rule("*")
def flags(s, c):
    for f in s.get("flags", []):
        if f.get("type") not in FLAG: yield f"{s['id']}: bad flag type {f.get('type')}"
        elif f["type"] != "unmatched_screenshot" and not f.get("note"): yield f"{s['id']}: flag without note"

@seg_rule("*")
def topic(s, c):
    if not s.get("topic"): yield f"{s['id']}: no topic"

@seg_rule("screenshot", "claim")
def allowed_values(s, c):
    for (t, key), allowed in ALLOWED.items():
        if t == s["type"] and s.get(key) not in allowed: yield f"{s['id']}: bad {key}"


# ---------- screenshot rules ----------

@seg_rule("screenshot")
def image_and_slide(s, c):
    i, kind = s["id"], s.get("kind")
    if not os.path.exists(os.path.join(c.base, s.get("image", ""))): yield f"{i}: image missing ({s.get('image')})"
    if kind in ("code", "external") and s.get("slide") is not None: yield f"{i}: {kind} screenshots have no slide"
    if kind == "external" and not s.get("note"): yield f"{i}: external screenshot needs a note naming its source"

@seg_rule("screenshot")
def non_text_ink(s, c):
    i, ink = s["id"], s.get("non_text_ink")
    if ink is None:
        if c.since(1, 5): yield f"{i}: missing non_text_ink (use [] if there is no ink)"
        return
    if not c.since(1, 5): yield f"{i}: non_text_ink needs schema_version 1.5"; return
    if not isinstance(ink, list): yield f"{i}: non_text_ink must be a list"; return
    for n, m in enumerate(ink):
        if not isinstance(m, dict) or set(m) != {"type", "target"}:
            yield f"{i}: non_text_ink[{n}] must have exactly 'type' and 'target' (writing is a claim, not ink)"; continue
        if m["type"] not in INK_MARK: yield f"{i}: non_text_ink[{n}] bad type '{m['type']}'"
        if not str(m["target"]).strip(): yield f"{i}: non_text_ink[{n}] needs a target"

@seg_rule("screenshot")
def code_fields(s, c):
    i = s["id"]
    if s.get("kind") != "code" or not c.since(1, 8):
        present = [k for k in CODE_KEYS if k in s]
        if present: yield f"{i}: {', '.join(present)} only on code screenshots, from schema_version 1.8"
        return
    ct = s.get("code_text")
    if not isinstance(ct, str) or not ct.strip():
        yield f"{i}: code screenshot needs code_text (the code typed out)"
    else:
        lines = [l for l in ct.splitlines() if l.strip()]
        if lines and all(re.match(r"\s*\d+\s", l) or re.fullmatch(r"\s*\d+", l) for l in lines):
            yield f"{i}: code_text still carries the editor's line numbers; strip them"
        if "[unclear]" in ct and not has_flag(s, "unclear_word"):
            yield f"{i}: code_text contains [unclear] but has no unclear_word flag"
    lang = s.get("language")
    if not isinstance(lang, str) or not lang.strip() or lang != lang.lower():
        yield f"{i}: code screenshot needs a lower-case language"
    if "continues" not in s: yield f"{i}: code screenshot needs continues (null if it starts its own code)"

@seg_rule("screenshot")
def screenshot_final_and_slides(s, c):
    i = s["id"]
    if c.final and flag_types(s) & BLOCKING: yield f"{i}: status is final but something in the screenshot is still unreadable"
    if c.slides is not None and s.get("slide") is not None and s["slide"] not in c.slides:
        yield f"{i}: slide {s['slide']} not in slides.json"


# ---------- claim rules ----------

@seg_rule("claim")
def quote_present(s, c):
    if not s.get("quote"): yield f"{s['id']}: empty quote"

def source_error(s, c):
    """The first thing wrong with a claim's source, or None. Order matters: earlier causes explain later ones."""
    src, i = s.get("source"), s["id"]
    if src is None: return f"{i}: missing source (handwritten, ai or external)" if c.since(1, 6) else None
    if not c.since(1, 6): return f"{i}: source needs schema_version 1.6"
    if src not in SOURCE: return f"{i}: bad source '{src}'"
    if (s.get("input") == "handwritten") != (src == "handwritten"):
        return f"{i}: handwritten input must have source handwritten, and typed input must be ai or external"
    region = c.region_text(s) or ""
    for tag, want in (("AI:", "ai"), ("SRC:", "external")):
        if src != want and starts_with_tag(region, tag): return f"{i}: its region starts with the {tag} tag, so source must be {want}"
    return None

@seg_rule("claim")
def source(s, c):
    e = source_error(s, c)
    if e: yield e
    q = s.get("quote", "")
    if c.since(1, 6) and (starts_with_tag(q, "AI:") or starts_with_tag(q, "SRC:")):
        yield f"{s['id']}: the AI:/SRC: tag is a marker, not part of the quote"

@seg_rule("claim")
def quote_in_raw(s, c):
    i, text = s["id"], c.region_text(s)
    as_written = s.get("original", s.get("quote"))
    if text is None: yield f"{i}: page/region not in raw_pages"
    elif as_written and as_written not in text:
        yield f"{i}: {'original' if 'original' in s else 'quote'} is NOT an exact substring of its raw region"
    if "[unclear]" in s.get("quote", "") and not has_flag(s, "unclear_word"):
        yield f"{i}: contains [unclear] but has no unclear_word flag"

@seg_rule("claim")
def spelling(s, c):
    i, ft = s["id"], flag_types(s)
    if "spelling" in s: yield f"{i}: 'spelling' is obsolete (v1.3): put the fix in quote and the as-written text in original"
    if "original" in s:
        if s.get("format") != "text": yield f"{i}: typo fixes only allowed on text claims"
        else: yield from (f"{i}: {e}" for e in spelling_errors(s["original"], s.get("quote", "")))
        if "spelling_fixed" not in ft: yield f"{i}: has original but no spelling_fixed flag"
    elif "spelling_fixed" in ft: yield f"{i}: spelling_fixed flag but no original"

@seg_rule("claim")
def claim_final_diagram_anchor(s, c):
    i = s["id"]
    if c.final and flag_types(s) & BLOCKING: yield f"{i}: status is final but a word is still unreadable"
    if s.get("format") == "diagram" and not has_flag(s, "diagram"): yield f"{i}: diagram claims must carry a diagram flag"
    a = s.get("anchor")
    if a is not None and a not in c.shots: yield f"{i}: anchor {a} is not a screenshot"
    elif s.get("slide_hint") != (c.shots[a]["slide"] if a else None): yield f"{i}: slide_hint must equal its anchor's slide"


# ---------- typo fixes ----------

def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]

def word_fix_error(a, b):
    """Why changing word a to b isn't a plain typo fix, or None."""
    wa, wb = a.strip(".,;:!?\"'"), b.strip(".,;:!?\"'")
    if a.replace(wa, "") != b.replace(wb, ""): return f"'{a}'->'{b}': punctuation changed"
    if not (wa.isalpha() and wb.isalpha()): return f"'{a}'->'{b}': not a plain word (code, name or symbol)"
    if any(ch.isupper() for ch in wa[1:]): return f"'{a}': camelCase/acronym, not an ordinary word"
    lo, hi = sorted((wa.lower(), wb.lower()), key=len)
    if hi.startswith(lo) and hi[len(lo):] in ENDINGS: return f"'{a}'->'{b}': only an ending changed, that's a different word"
    if lev(wa.lower(), wb.lower()) > max(2, len(wa) // 3): return f"'{a}'->'{b}': too different to be a typo"
    return None

def spelling_errors(original, fixed):
    """Why a spelling fix goes beyond an obvious ordinary-word typo, or []."""
    if fixed == original: return ["quote identical to original; drop original"]
    q, s = original.split(), fixed.split()
    if len(q) != len(s): return ["typo fix changes the number of words (only typo fixes allowed)"]
    return [e for a, b in zip(q, s) if a != b for e in [word_fix_error(a, b)] if e]


# ---------- code screenshots joined along `continues` ----------

def chain_link_errors(code, order):
    by_id, taken = {s["id"]: s for s in code}, {}
    for s in code:
        c = s.get("continues")
        if c is None: continue
        if c not in by_id: yield f"{s['id']}: continues {c}, which is not a code screenshot"; continue
        if order[c] >= order[s["id"]]: yield f"{s['id']}: continues {c}, which comes after it"
        if by_id[c].get("language") != s.get("language"): yield f"{s['id']}: continues {c} but the language differs"
        if c in taken: yield f"{s['id']} and {taken[c]} both continue {c}"
        taken[c] = s["id"]

def chains(code):
    nxt = {s["continues"]: s for s in code if s.get("continues")}
    for head in (s for s in code if s.get("continues") is None):
        chain, cur = [head], head
        while cur["id"] in nxt and len(chain) <= len(code): cur = nxt[cur["id"]]; chain.append(cur)
        yield chain

def code_chains(segs):
    """Check continues links, then parse Python code joined along them (ast only; nothing runs)."""
    code = [s for s in segs if s["type"] == "screenshot" and s.get("kind") == "code" and isinstance(s.get("code_text"), str)]
    E = list(chain_link_errors(code, {s["id"]: n for n, s in enumerate(segs)}))
    if E: return E
    for chain in chains(code):
        if chain[0].get("language") != "python": continue
        text = "\n".join(c["code_text"].rstrip("\n") for c in chain) + "\n"
        if "[unclear]" in text: continue
        ids = " + ".join(c["id"] for c in chain)
        flagged = any(has_flag(c, "code_syntax") for c in chain)
        try:
            ast.parse(text)
            if flagged: E.append(f"{ids}: has a code_syntax flag but the code parses; remove the flag")
        except SyntaxError as e:
            if not flagged:
                E.append(f"{ids}: Python doesn't parse (line {e.lineno} of the joined code: {e.msg}). Re-read the image; if the original really has this error, add a code_syntax flag")
    return E


# ---------- entry points ----------

def validate(doc, base, slides=None):
    missing = [f"missing top-level field '{k}'" for k in TOP_LEVEL if k not in doc]
    if missing: return missing
    c = Ctx.build(doc, base, slides)
    E = [e for r in DOC_RULES for e in r(c)]
    for s in doc["segments"]:
        E += [e for r in SEG_RULES["*"] + SEG_RULES.get(s["type"], []) for e in r(s, c)]
        if s["type"] not in SEG_RULES or s["type"] == "*": E.append(f"{s['id']}: unknown type {s.get('type')}")
    if c.since(1, 8): E += code_chains(doc["segments"])
    return E

def check_prev(doc, prev):
    """Append-only ids and no silent status regression, compared with the file before a fix."""
    E = []
    gone = {s["id"] for s in prev["segments"]} - ({s["id"] for s in doc["segments"]} | set(doc.get("retired_ids", [])))
    if gone: E.append(f"ids vanished without being retired: {sorted(gone, key=num)}")
    if doc["next_id"] < prev["next_id"] or doc["next_seg_id"] < prev["next_seg_id"]: E.append("next_id / next_seg_id decreased")
    if prev["status"] == "final" and doc["status"] != "final": E.append("status went final -> needs_input; only a new [unclear] from a re-scan may do that")
    return E
