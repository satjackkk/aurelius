"""Shared helpers for explain-back: published banks, the quiz log, and each week's slide text."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "build-quiz" / "scripts"))
from bank_lib import load_json, load_slides, slides_hash  # noqa: E402,F401

for stream in (sys.stdin, sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8")


def load_banks(vault, course=None, week=None):
    """Published banks under <vault root>/<COURSE>/quiz_bank/, in course and week order."""
    banks = [load_json(p) for p in sorted(Path(vault).glob("*/quiz_bank/w*.json"))]
    return [b for b in banks if (not course or b["course"] == course) and (not week or b["week"] == week)]


def log_path(vault):
    return Path(vault) / "Aurelius" / "log" / "answers.jsonl"


def load_log(vault):
    path = log_path(vault)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def active_concepts(bank):
    return [c for c in bank["concepts"] if c["status"] == "active" and c.get("checklist")]


def find_concept(banks, cid):
    for b in banks:
        for c in active_concepts(b):
            if c["id"] == cid:
                return b, c
    return None, None


def data_root():
    """The main checkout's data folder: it's ignored by git, so a worktree has none of its own."""
    r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       cwd=HERE, capture_output=True, text=True)
    return (Path(r.stdout.strip()).parent if r.returncode == 0 else HERE.parents[3]) / "data"


def lecture_folder(bank, vault):
    """data/<COURSE>/w<NN>, or data/TEST/<COURSE>/w<NN>; the TEST copy wins in test mode."""
    root = data_root()
    places = [root / bank["course"] / bank["week"], root / "TEST" / bank["course"] / bank["week"]]
    if Path(vault).name.lower() == "test":
        places.reverse()
    return next((p for p in places if p.is_dir()), None)
