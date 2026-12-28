"""Shared helpers for build-quiz: lecture folder files, page sections and their hashes."""
import hashlib
import json
import re
from pathlib import Path

SCHEMA_VERSION = "0.3"
SLIDE_HEADER = re.compile(r"^===== PDF page \d+ \| slide (\S+) =====\s*$")


def load_slides(folder):
    """Slide text per deck: {deck: {slide number: text}}. deck is "" for slides_index/slides_text.txt,
    else the upper-cased subfolder name (slides_index/4a/slides_text.txt -> "4A"). Untitled pages
    (slide "-") are dropped; several PDF pages of one slide are joined."""
    root = Path(folder) / "slides_index"
    decks = {}
    for path in sorted(root.rglob("slides_text.txt")):
        deck = "" if path.parent == root else path.parent.name.upper()
        slides, current = {}, None
        for line in path.read_text(encoding="utf-8").splitlines():
            m = SLIDE_HEADER.match(line)
            if m:
                current = int(m.group(1)) if m.group(1).isdigit() else None
                if current is not None:
                    slides.setdefault(current, [])
            elif current is not None:
                slides[current].append(line)
        decks[deck] = {n: "\n".join(lines).strip() for n, lines in slides.items()}
    return decks


def slides_hash(decks, deck, numbers):
    """Hash of the given slides' text, for change detection."""
    text = "\n".join(decks.get(deck, {}).get(n, "") for n in sorted(numbers))
    return section_hash(text)
BANK_FILE = "quiz_bank.json"
SUMMARY_PREFIX = "Week summary"


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def latest_audit(folder):
    """audit_vN.json with the highest N, else audit.json, else None."""
    folder = Path(folder)
    best, best_n = None, 0
    for p in folder.glob("audit*.json"):
        m = re.fullmatch(r"audit(?:_v(\d+))?\.json", p.name)
        if not m:
            continue
        n = int(m.group(1) or 1)
        if n >= best_n:
            best, best_n = p, n
    return best


def page_file(folder):
    """The rendered study page: <COURSE>_w<NN>.md."""
    pages = [p for p in Path(folder).glob("*_w[0-9][0-9].md")]
    return pages[0] if len(pages) == 1 else None


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def section_hash(text):
    return hashlib.sha1(norm(text).encode("utf-8")).hexdigest()[:10]


def page_sections(md_text):
    """Split the page into (topic, heading) sections at ## and ### headings.

    Returns a list of dicts: topic, heading, text, hash. Text under a ## topic before its first
    ### becomes a section with heading None (skipped when empty). The week summary is excluded.
    """
    lines = md_text.splitlines()
    if lines and lines[0].strip() == "---":  # front matter
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                lines = lines[i + 1:]
                break
    sections, topic, heading, buf = [], None, None, []

    def flush():
        body = "\n".join(l for l in buf if l.strip() != "---").strip()
        if topic and not topic.startswith(SUMMARY_PREFIX) and (heading or body):
            if body:
                sections.append({"topic": topic, "heading": heading, "text": body, "hash": section_hash(body)})

    for line in lines:
        if line.startswith("## "):
            flush()
            topic, heading, buf = line[3:].strip(), None, []
        elif line.startswith("### "):
            flush()
            heading, buf = line[4:].strip(), []
        elif line.startswith("# "):
            continue
        else:
            buf.append(line)
    flush()
    return sections


def file_hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:10]
