"""Validation rules for audit.json (schema v0.3/v0.4) against its notes.json.

The audit is checked section by section, in the order of the file: sources, findings,
verified_off_slide, gaps, summary. Slide references go through one Refs object built from
sources.slides, so the deck logic lives in one place. validate() is the only entry point."""
import re
from dataclasses import dataclass

VERDICT = ["incorrect", "imprecise", "unfinished", "cannot_verify"]
SEVERITY = {"high", "medium", "low"}
EV_TYPE = {"slide_text", "slide_ink", "transcript", "external"}
TOP_LEVEL = ("schema_version", "lecture", "sources", "summary", "findings", "verified_off_slide", "gaps")
SLIDE_REF = re.compile(r"^slides? (?P<a>\d+)(?:[–-](?P<b>\d+))?$")  # one deck, legacy form
PAGE_REF = re.compile(r"^(?:(?P<label>\S+)\s+)?pp?\.\s?(?P<a>\d+)(?:[–-](?P<b>\d+))?$")  # "4A p.12", "4B pp.3–5", "p.12"
BANNED = re.compile(r"https?://([a-z0-9-]+\.)*(wikipedia\.org|wikiwand\.com|wikibooks\.org|fandom\.com)\b|https?://[^/]*wiki", re.I)

is_ai = lambda c: c.get("source") == "ai"

def claims_of(notes):
    return {s["id"]: s for s in notes["segments"] if s["type"] == "claim"}

def decks_of(slides):
    """sources.slides is one deck (dict) or a list of decks, each with a label ("4A") and its slide_map."""
    if isinstance(slides, dict): return [slides]
    return slides if isinstance(slides, list) else []

def parse_ref(ref):
    """Return (label, [numbers]) for a slide ref, or None if it isn't one."""
    m = SLIDE_REF.match(ref) or PAGE_REF.match(ref)
    if not m: return None
    return m.groupdict().get("label"), [int(x) for x in (m.group("a"), m.group("b")) if x]


class Refs:
    """The printed slide numbers of each deck, and the checks on a slide reference."""
    def __init__(self, decks):
        self.errors, printed = [], {}
        if not decks: self.errors.append("sources.slides is missing (one deck, or a list of decks with labels)")
        for d in decks:
            sm = d.get("slide_map")
            if len(decks) > 1 and not str(d.get("label") or "").strip(): self.errors.append(f"slide deck {d.get('file')}: needs a label like '4A'")
            if not isinstance(sm, dict) or not sm: self.errors.append(f"slide deck {d.get('label') or d.get('file')}: slide_map is missing (PDF page -> printed number)")
            else: printed[d.get("label") if len(decks) > 1 else None] = {v for v in sm.values() if isinstance(v, int)}
        if len(decks) > 1 and len(printed) != len(decks): self.errors.append("slide deck labels must be unique")
        self.printed = printed or None   # {label or None: set of printed numbers}; None when unknown

    @property
    def multi(self): return self.printed is not None and len(self.printed) > 1

    def check(self, where, ref):
        p = parse_ref(ref)
        if not p:
            want = "'4A p.12' (lecture label + printed number)" if self.multi else "'p.12' or 'slide 12' (printed number)"
            yield f"{where}: slide ref must look like {want}"; return
        label, nums = p
        if self.printed is None: return
        if self.multi and label is None: yield f"{where}: several slide decks, so name the lecture: '{'/'.join(self.printed)} p.N'"; return
        key = label if self.multi else next(iter(self.printed))
        if label is not None and key not in self.printed:
            yield f"{where}: no slide deck labelled '{label}' (have {', '.join(str(k) for k in self.printed)})"; return
        for n in nums:
            if n not in self.printed[key]: yield f"{where}: {label + ' ' if label else ''}p.{n} is not a printed number in that deck's slide_map"


@dataclass
class Ctx:
    audit: dict
    notes: dict
    claims: dict
    refs: Refs
    seen: dict   # claim id -> the finding it's in


# ---------- shared checks ----------

def check_evidence(c, where, evs, allowed=EV_TYPE):
    if not evs: yield f"{where}: needs at least one evidence item"; return
    for n, e in enumerate(evs):
        t, ref, w = e.get("type"), str(e.get("ref", "")).strip(), f"{where}.evidence[{n}]"
        if t not in allowed: yield f"{w}: type '{t}' not allowed here ({', '.join(sorted(allowed))})"; continue
        if not ref: yield f"{w}: empty ref"
        elif t == "external":
            if not re.match(r"^https?://\S+$", ref): yield f"{w}: external evidence needs a real http(s) URL"
            elif BANNED.search(ref): yield f"{w}: Wikipedia and other wikis aren't allowed as sources"
            if not str(e.get("title", "")).strip(): yield f"{w}: external evidence needs a title"
        elif t in ("slide_text", "slide_ink"): yield from c.refs.check(w, ref)

def check_quote(c, where, ids, quote):
    pos = 0
    for i in ids:
        q = c.claims[i].get("quote", "")
        k = quote.find(q, pos)
        if k < 0: yield f"{where}: quote must contain {i}'s quote verbatim and in order: \"{q}\""; return
        pos = k + len(q)


# ---------- sections ----------

def finding(c, n, f):
    fid = f.get("id", f"findings[{n-1}]")
    if fid != f"f-{n}": yield f"{fid}: finding ids must run f-1, f-2, … in order (expected f-{n})"
    if f.get("verdict") not in VERDICT: yield f"{fid}: bad verdict '{f.get('verdict')}'"
    if f.get("severity") not in SEVERITY: yield f"{fid}: bad severity '{f.get('severity')}'"
    ids = f.get("claim_ids") or []
    if not ids: yield f"{fid}: no claim_ids"; return
    bad = [i for i in ids if i not in c.claims]
    if bad: yield f"{fid}: not claims in notes.json: {bad}"; return
    for i in ids:
        if is_ai(c.claims[i]): yield f"{fid}: {i} is source ai and must be skipped, not audited"
        if i in c.seen: yield f"{fid}: {i} is already in {c.seen[i]}"
        c.seen[i] = fid
    yield from check_quote(c, fid, ids, f.get("quote", ""))
    if not str(f.get("issue", "")).strip(): yield f"{fid}: empty issue"
    cps = str(f.get("correct_per_source", ""))
    if f.get("verdict") != "cannot_verify" and not cps.strip(): yield f"{fid}: needs correct_per_source"
    if re.match(r"^\s*fix\b", cps, re.I): yield f"{fid}: correct_per_source states what the source says; it isn't an instruction to fix the notes"
    for x in f.get("contradicts_claims", []):
        if x not in c.claims: yield f"{fid}: contradicts_claims has unknown {x}"
    yield from check_evidence(c, fid, f.get("evidence"))

def verified(c, n, v):
    w, ids = f"verified_off_slide[{n}]", v.get("claim_ids") or []
    bad = [i for i in ids if i not in c.claims]
    if not ids or bad: yield f"{w}: claim_ids missing or unknown {bad}"; return
    for i in ids:
        if i in c.seen and c.seen[i].startswith("f-"): yield f"{w}: {i} is also in finding {c.seen[i]}"
        if is_ai(c.claims[i]): yield f"{w}: {i} is source ai and must be skipped"
    yield from check_quote(c, w, ids, v.get("quote", ""))
    yield from check_evidence(c, w, v.get("evidence"), allowed={"transcript", "external"})

def pasted_slides(c):
    """(deck or None, printed number) of every slide/diagram pasted into the notes as a screenshot."""
    multi = c.refs.multi
    return {(x.get("deck") if multi else None, int(x["slide_printed"])) for x in c.notes["segments"]
            if x["type"] == "screenshot" and x.get("kind") in ("slide", "diagram") and str(x.get("slide_printed") or "").isdigit()}

def gaps(c):
    g = c.audit["gaps"]
    if len(g) > 10: yield f"{len(g)} gaps; at most 10"
    if sorted(x.get("rank") for x in g) != list(range(1, len(g) + 1)): yield "gap ranks must run 1..n with no repeats"
    pasted = pasted_slides(c)
    for x in g:
        w = f"gap {x.get('rank')}"
        if not x.get("slides"): yield f"{w}: name at least one slide"
        for r in x.get("slides", []):
            if x.get("evidence_type") == "transcript": continue
            yield from c.refs.check(w, r)
            p = parse_ref(r)
            if not p: continue
            label = p[0] if c.refs.multi else None  # a pasted slide with no deck label can't be matched when there are several decks
            for num in p[1]:
                if (label, num) in pasted and not x.get("screenshot_partial"):
                    yield f"{w}: {r} is pasted in the notes as a screenshot, so it's covered (set screenshot_partial: true only if part of it is missing)"
        if not str(x.get("summary", "")).strip(): yield f"{w}: empty summary"
        if x.get("evidence_type") not in EV_TYPE - {"external"}: yield f"{w}: evidence_type must be slide_text, slide_ink or transcript"

def summary_counts(c):
    s, sk = c.audit["summary"], c.audit["summary"].get("skipped", {})
    n_ai = sum(is_ai(x) for x in c.claims.values())
    shots = [x for x in c.notes["segments"] if x["type"] == "screenshot"]
    findings = c.audit["findings"]
    want = {"claims_total": len(c.claims), "claims_audited": len(c.claims) - n_ai, "clean": len(c.claims) - n_ai - len(c.seen),
            **{v: sum(f.get("verdict") == v for f in findings) for v in VERDICT}}
    for k, v in want.items():
        if s.get(k) != v: yield f"summary.{k} is {s.get(k)}, should be {v}"
    want_sk = {"ai_claims": n_ai, "screenshots": len(shots), "non_text_ink": sum(len(x.get("non_text_ink") or []) for x in shots)}
    for k, v in want_sk.items():
        if sk.get(k) != v: yield f"summary.skipped.{k} is {sk.get(k)}, should be {v}"


def validate(a, notes):
    missing = [f"missing top-level field '{k}'" for k in TOP_LEVEL if k not in a]
    if missing: return missing
    c = Ctx(a, notes, claims_of(notes), Refs(decks_of(a["sources"].get("slides"))), {})
    E = list(c.refs.errors)
    for n, f in enumerate(a["findings"], 1): E += finding(c, n, f)
    for n, v in enumerate(a["verified_off_slide"]): E += verified(c, n, v)
    E += gaps(c)
    E += summary_counts(c)
    return E
