"""Extract a tutorial PDF's text once, so later builds never reread the PDF.

Usage: python extract_tutorial.py <tutorial.pdf> <lecture folder>
Writes <lecture folder>/tutorials/<name>.txt with "=== page N" markers. Pages with almost no
text (scans, diagrams) are also rendered to <name>_pN.png for you to look at.
"""
import sys
from pathlib import Path

import pymupdf

MIN_CHARS = 80


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    pdf, folder = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir = folder / "tutorials"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = pdf.stem.lower().replace(" ", "_")
    parts, images = [], []
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc, start=1):
            text = page.get_text().strip()
            parts.append(f"=== page {i}\n{text}")
            if len(text) < MIN_CHARS:
                img = out_dir / f"{stem}_p{i}.png"
                page.get_pixmap(dpi=110).save(img)
                images.append(img.name)
    txt = out_dir / f"{stem}.txt"
    txt.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"{txt}  ({len(parts)} pages)")
    if images:
        print("Little text on these pages, look at the images:", ", ".join(images))
    return 0


if __name__ == "__main__":
    sys.exit(main())
