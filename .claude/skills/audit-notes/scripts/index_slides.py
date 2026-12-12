#!/usr/bin/env python3
"""Index a lecture slides PDF for audit-notes: printed slide numbers, text, and which pages need looking at.

Usage:
  python index_slides.py <slides.pdf> <out_dir> [--zoom 3]

Writes to <out_dir>:
  slide_map.json        PDF page -> printed number ("N / M" footer, else a bare number in the bottom 20%; null if none); paste into audit.json sources.slides.slide_map
  slides_text.txt       text of every page, headed by its PDF page and printed number
  render/p<NN>.png      only the pages that need looking at (see below)
and prints a one-line summary per rendered page.

A page is rendered if it has lecturer ink, any image, or almost no text (a diagram-only slide).
Ink = stroked paths made mostly of curves (pen and highlighter strokes). Slide templates use straight lines.
If no page has ink of that kind, the ink may be baked into images, so every page is rendered."""
import json, os, re, sys
import pymupdf

def is_ink(d):
    items = d.get("items") or []
    if d.get("type") != "s" or len(items) < 2: return False
    curves = sum(1 for it in items if it[0] == "c")
    return curves / len(items) >= 0.5

def main(pdf, out, zoom):
    doc = pymupdf.open(pdf)
    os.makedirs(os.path.join(out, "render"), exist_ok=True)
    smap, pages, text_out = {}, [], []
    for i, p in enumerate(doc, 1):
        t = p.get_text()
        nums = re.findall(r"\b(\d{1,3})\s*/\s*(\d{1,3})\b", t)
        if nums: printed = int(nums[-1][0])
        else:  # footer with a bare number: last integer word in the bottom 20% of the page
            foot = [w for w in p.get_text("words") if re.fullmatch(r"\d{1,3}", w[4]) and w[1] > p.rect.height * 0.8]
            printed = int(sorted(foot, key=lambda w: (w[1], w[0]))[-1][4]) if foot else None
        smap[str(i)] = printed
        ink = sum(is_ink(d) for d in p.get_drawings())
        imgs = len(p.get_images())
        pages.append((i, printed, len(t.strip()), ink, imgs))
        text_out.append(f"===== PDF page {i} | slide {printed if printed is not None else '-'} =====\n{t.strip()}\n")
    any_ink = any(pg[3] for pg in pages)
    rendered = []
    for i, printed, tlen, ink, imgs in pages:
        if not any_ink or ink or imgs or tlen < 80:
            pix = doc[i - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
            pix.save(os.path.join(out, "render", f"p{i:02d}.png"))
            why = [w for w, c in (("ink", ink), ("images", imgs), ("little text", tlen < 80)) if c] or ["no vector ink found anywhere"]
            rendered.append(f"p{i:02d}.png  slide {printed if printed is not None else '-'}: {', '.join(why)}" + (f" ({ink} strokes)" if ink else ""))
    json.dump(smap, open(os.path.join(out, "slide_map.json"), "w"), indent=1)
    open(os.path.join(out, "slides_text.txt"), "w").write("\n".join(text_out))
    print(f"{len(doc)} pages, {len(rendered)} rendered" + ("" if any_ink else " (no vector ink found: rendered every page)"))
    print("\n".join(rendered))

if __name__ == "__main__":
    a = sys.argv
    if len(a) < 3: print(__doc__); sys.exit(2)
    main(a[1], a[2], float(a[a.index("--zoom") + 1]) if "--zoom" in a else 3.0)
