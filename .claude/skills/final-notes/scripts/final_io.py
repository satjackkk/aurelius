"""Loading the lecture folder's inputs: notes.json, the latest audit, final.json."""
import glob, json, os, re

def load(path): return json.load(open(path, encoding="utf-8"))

def ver(v): return tuple(int(x) for x in str(v).split("."))

def latest_audit(folder):
    """audit.json, audit_v2.json, … (or the older audit.v2.json): the highest version, or None."""
    best, best_n = None, 0
    for p in glob.glob(os.path.join(folder, "audit*.json")):
        m = re.fullmatch(r"audit(?:[._]v(\d+))?\.json", os.path.basename(p))
        if m and int(m.group(1) or 1) > best_n: best, best_n = p, int(m.group(1) or 1)
    return best

def walk(items, depth=0):
    """Every item in a group, depth first, with its nesting depth."""
    for it in items:
        yield it, depth
        yield from walk(it.get("children", []), depth + 1)
