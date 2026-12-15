#!/usr/bin/env python3
"""Prepare a notes PDF for transcription: one call instead of hand-rolled PyMuPDF.

Usage:
  python prepare.py <lecture folder> <notes.pdf> [<notes2.pdf> ...]
  python prepare.py crop <notes.pdf> <page> <x0> <y0> <x1> <y1> [--zoom Z] [--out file.png]

Writes <lecture folder>/prep/:
  prep.md          the manifest to read first: screenshots, ink blocks, long strokes, typed text
  prep.json        the same, for build_notes.py
  overview_pN.png  each page small, with ink blocks (red, bNN) and screenshots (green, shotNN) boxed
  footers.png      the bottom-right corner of every non-code-looking screenshot, stacked, to read slide numbers in one look
  shots/shotNN.png every embedded screenshot at full resolution, in reading order
  crops/bNN[_k].png every block of handwriting at reading zoom (tall or wide blocks are split at gaps)

Ink is the user's pen: filled or stroked vector paths in a pen colour. Thin grey frame lines are ignored.
Strokes longer than LONG units (arrows across the page) are listed separately and not clustered,
so one arrow can't merge two unrelated blocks. If a crop cuts a word, re-render with `crop`."""
import json, os, sys
import pymupdf

GAP_X, GAP_Y = 120, 45   # ink closer than this sideways / vertically (page units) is one block: words sit further apart than lines
TINY = 3, 30      # a block of at most 3 paths and 30 units across is a mark (arrowhead, dot), listed, not cropped
LONG = 450        # a single path longer than this is an arrow/line, not writing
MAX_W, MAX_H = 1500, 650   # split blocks larger than this into tiles
COL_GAP = 250     # a vertical empty strip this wide separates two columns of writing
TARGET_PX = 1800  # crop width in pixels
PALETTE = {"orange": (0.96, 0.39, 0.05), "blue": (0.0, 0.31, 0.55), "red": (0.91, 0.07, 0.15),
           "black": (0.0, 0.0, 0.0), "green": (0.1, 0.6, 0.2), "purple": (0.5, 0.2, 0.7), "yellow": (1.0, 1.0, 0.0)}

def colour_name(rgb):
    if not rgb: return None
    if all(abs(c - rgb[0]) < 0.05 for c in rgb) and rgb[0] > 0.5: return None      # grey/white: frames, background
    return min(PALETTE, key=lambda k: sum((a - b) ** 2 for a, b in zip(PALETTE[k], rgb)))

def ink_paths(page):
    """The user's pen and highlighter paths: (rect, colour name)."""
    out = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.width > page.rect.width * 0.9 and r.height > page.rect.height * 0.9: continue   # page background
        if min(r.width, r.height) < 2.5 and max(r.width, r.height) > 50: continue           # thin frame lines
        name = colour_name(d.get("fill") if d["type"] == "f" else d.get("color"))
        if name: out.append((r, name))
    return out

def cluster(rects, gx, gy):
    """Merge rects whose gap-expanded boxes touch. Returns merged rects with member indexes."""
    groups = [[pymupdf.Rect(r), [i]] for i, r in enumerate(rects)]
    changed = True
    while changed:
        changed = False
        out = []
        for g in groups:
            for h in out:
                if (g[0] + (-gx, -gy, gx, gy)).intersects(h[0]):
                    h[0] |= g[0]; h[1] += g[1]; changed = True; break
            else: out.append(g)
        groups = out
    return groups

def bands(rects, axis, gap=20):
    """Split rects into bands along an axis (1 = rows by y, 0 = columns by x) at empty gaps."""
    lo, hi = (1, 3) if axis == 1 else (0, 2)
    spans = sorted((r[lo], r[hi]) for r in rects)
    out, cur = [], [spans[0][0], spans[0][1]]
    for a, b in spans[1:]:
        if a > cur[1] + gap: out.append(cur); cur = [a, b]
        else: cur[1] = max(cur[1], b)
    return out + [cur]

def tiles(block, members):
    """Cut a big block into tiles no larger than MAX_W x MAX_H, cutting only at empty gaps."""
    def pack(spans, limit):
        out, cur = [], list(spans[0])
        for a, b in spans[1:]:
            if b - cur[0] > limit: out.append(cur); cur = [a, b]
            else: cur[1] = b
        return out + [cur]
    rows = pack(bands(members, 1), MAX_H) if block.height > MAX_H else [[block.y0, block.y1]]
    out = []
    for y0, y1 in rows:
        inside = [r for r in members if r.y0 >= y0 - 1 and r.y1 <= y1 + 1] or members
        # columns only at wide empty gaps (separate areas of writing), never between words of one line
        cols = bands(inside, 0, COL_GAP) if block.width > MAX_W else [[block.x0, block.x1]]
        out += [pymupdf.Rect(x0, y0, x1, y1) for x0, x1 in cols]
    return out

def render(page, rect, path, zoom=None):
    rect = pymupdf.Rect(rect) + (-12, -12, 12, 12)
    rect &= page.rect
    z = zoom or min(2.5, TARGET_PX / max(rect.width, 1))
    page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=rect).save(path)
    return round(z, 2)

def overview(doc, pno, blocks, shots, path):
    tmp = pymupdf.open(); tmp.insert_pdf(doc, from_page=pno, to_page=pno); p = tmp[0]
    fs = max(14, p.rect.width / 120)
    for s in shots:
        p.draw_rect(s["rect"], color=(0, 0.6, 0), width=fs / 4); p.insert_text(s["rect"].tl + (4, fs), s["id"], fontsize=fs, color=(0, 0.6, 0))
    for b in blocks:
        p.draw_rect(b["rect"], color=(1, 0, 0), width=fs / 4); p.insert_text(b["rect"].tl + (0, -3), b["id"], fontsize=fs, color=(1, 0, 0))
    z = min(1.0, 1400 / p.rect.width)
    p.get_pixmap(matrix=pymupdf.Matrix(z, z)).save(path)

def footer_sheet(shots, folder, path):
    """Bottom-right corner of each screenshot, stacked with its id, for reading printed slide numbers."""
    rows = [(s["id"], pymupdf.Pixmap(os.path.join(folder, s["file"]))) for s in shots]
    if not rows: return False
    W, H = 520, 90
    doc = pymupdf.open(); page = doc.new_page(width=W + 120, height=H * len(rows))
    for n, (sid, pm) in enumerate(rows):
        clip = pymupdf.Rect(pm.width * 0.6, pm.height * 0.72, pm.width, pm.height)  # to the bottom edge: some decks print the number in the corner
        tmp = pymupdf.open(); tp = tmp.new_page(width=pm.width, height=pm.height); tp.insert_image(tp.rect, pixmap=pm)
        piece = tp.get_pixmap(clip=clip)
        page.insert_text((6, n * H + H / 2), sid, fontsize=16)
        page.insert_image(pymupdf.Rect(120, n * H, 120 + W, n * H + H - 4), pixmap=piece, keep_proportion=True)
    page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(path)
    return True

def prepare(folder, pdfs):
    out = os.path.join(folder, "prep");
    for sub in ("shots", "crops"): os.makedirs(os.path.join(out, sub), exist_ok=True)
    M = {"files": [os.path.basename(p) for p in pdfs], "pages": [], "shots": [], "blocks": [], "long_strokes": [], "marks": [], "typed": []}
    page_no, ns, nb = 0, 0, 0
    for pdf in pdfs:
        doc = pymupdf.open(pdf)
        for pno, page in enumerate(doc):
            page_no += 1
            M["pages"].append({"page": page_no, "file": os.path.basename(pdf), "width": round(page.rect.width), "height": round(page.rect.height)})
            infos = sorted(page.get_image_info(xrefs=True), key=lambda i: (round(i["bbox"][1] / 50), i["bbox"][0]))
            shots = []
            for info in infos:
                if not info["xref"]: continue
                ns += 1; sid = f"shot{ns:02d}"
                img = doc.extract_image(info["xref"])
                fname = f"shots/{sid}.{img['ext']}"
                open(os.path.join(out, fname), "wb").write(img["image"])
                shots.append({"id": sid, "page": page_no, "rect": pymupdf.Rect(info["bbox"]), "file": fname, "px": [img["width"], img["height"]]})
            paths = ink_paths(page)
            long_ = [(r, c) for r, c in paths if max(r.width, r.height) > LONG]
            short = [(r, c) for r, c in paths if max(r.width, r.height) <= LONG]
            blocks = []
            groups = []   # cluster each pen colour on its own: a colour change is almost always a new block of writing
            for colour in {c for _, c in short}:
                idx_c = [i for i, (_, c) in enumerate(short) if c == colour]
                groups += [(rect, [idx_c[k] for k in ks]) for rect, ks in cluster([short[i][0] for i in idx_c], GAP_X, GAP_Y)]
            for rect, idx in sorted(groups, key=lambda g: (round(g[0].y0 / 40), g[0].x0)):
                members = [short[i][0] for i in idx]
                colours = {short[idx[0]][1]: len(idx)}
                if len(idx) <= TINY[0] and max(rect.width, rect.height) <= TINY[1]:
                    M["marks"].append({"page": page_no, "colour": short[idx[0]][1], "rect": [round(v) for v in rect],
                                       "on_shots": [s["id"] for s in shots if s["rect"].intersects(rect)]})
                    continue
                nb += 1; bid = f"b{nb:02d}"
                parts = tiles(rect, members)
                crops = []
                for k, t in enumerate(parts):
                    name = f"crops/{bid}{'' if len(parts) == 1 else f'_{k + 1}'}.png"
                    z = render(page, t, os.path.join(out, name)); crops.append({"file": name, "zoom": z, "rect": [round(v) for v in t]})
                on = [s["id"] for s in shots if s["rect"].intersects(rect)]
                blocks.append({"id": bid, "page": page_no, "rect": rect, "colours": dict(sorted(colours.items(), key=lambda kv: -kv[1])),
                               "on_shots": on, "crops": crops, "paths": len(idx)})
            for r, c in long_:
                M["long_strokes"].append({"page": page_no, "colour": c, "rect": [round(v) for v in r],
                                          "from_shot": next((s["id"] for s in shots if s["rect"].contains(r.tl) or s["rect"].contains(r.bl)), None),
                                          "to_shot": next((s["id"] for s in shots if s["rect"].contains(r.br) or s["rect"].contains(r.tr)), None)})
            for b in page.get_text("blocks"):
                if b[4].strip(): M["typed"].append({"page": page_no, "rect": [round(v) for v in b[:4]], "text": b[4].strip(),
                                                    "on_shots": [s["id"] for s in shots if s["rect"].intersects(pymupdf.Rect(b[:4]))]})
            overview(doc, pno, blocks, shots, os.path.join(out, f"overview_p{page_no}.png"))
            for s in shots: s["rect"] = [round(v) for v in s["rect"]]
            for b in blocks: b["rect"] = [round(v) for v in b["rect"]]
            M["shots"] += shots; M["blocks"] += blocks
    has_footers = footer_sheet(M["shots"], out, os.path.join(out, "footers.png"))
    json.dump(M, open(os.path.join(out, "prep.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "prep.md"), "w", encoding="utf-8").write(manifest(M, has_footers))
    print(f"{len(M['pages'])} page(s), {len(M['shots'])} screenshots, {len(M['blocks'])} ink blocks "
          f"({sum(len(b['crops']) for b in M['blocks'])} crops), {len(M['long_strokes'])} long strokes, {len(M['typed'])} typed blocks")
    print(f"Read {os.path.join(out, 'prep.md')}")

def manifest(M, has_footers):
    L = ["# Prep manifest", "", f"Files: {', '.join(M['files'])}. Coordinates are PDF page units.", ""]
    L += [f"- page {p['page']} ({p['file']}): {p['width']} x {p['height']} → overview_p{p['page']}.png" for p in M["pages"]]
    L += ["", "## Screenshots (reading order)", ""]
    for s in M["shots"]:
        L.append(f"- **{s['id']}** p{s['page']} {s['rect']} {s['px'][0]}x{s['px'][1]}px → {s['file']}")
    if has_footers: L += ["", "Printed slide numbers: footers.png shows each screenshot's bottom-right corner."]
    L += ["", "## Ink blocks (the user's pen; read every crop)", ""]
    for b in M["blocks"]:
        cols = ", ".join(f"{k} {v}" for k, v in b["colours"].items())
        on = f" on {', '.join(b['on_shots'])}" if b["on_shots"] else ""
        L.append(f"- **{b['id']}** p{b['page']} {b['rect']} [{cols}]{on} → " + ", ".join(c["file"] for c in b["crops"]))
    if M["long_strokes"]:
        L += ["", "## Long strokes (arrows/lines; no words inside them)", ""]
        L += [f"- p{s['page']} {s['colour']} {s['rect']} from {s['from_shot'] or 'page'} to {s['to_shot'] or 'page'}" for s in M["long_strokes"]]
    if M["marks"]:
        L += ["", "## Small marks (arrowheads, dots; visible in the overview, no crop)", ""]
        L += [f"- p{m['page']} {m['colour']} {m['rect']}{' on ' + ', '.join(m['on_shots']) if m['on_shots'] else ''}" for m in M["marks"]]
    if M["typed"]:
        L += ["", "## Typed text (PDF text layer)", ""]
        L += [f"- p{t['page']} {t['rect']}{' on ' + ', '.join(t['on_shots']) if t['on_shots'] else ''}: {t['text']!r}" for t in M["typed"]]
    return "\n".join(L) + "\n"

def crop_cmd(a):
    pdf, pno, x0, y0, x1, y1 = a[0], int(a[1]), *map(float, a[2:6])
    zoom = float(a[a.index("--zoom") + 1]) if "--zoom" in a else None
    out = a[a.index("--out") + 1] if "--out" in a else f"crop_p{pno}_{int(x0)}_{int(y0)}.png"
    z = render(pymupdf.open(pdf)[pno - 1], (x0, y0, x1, y1), out, zoom)
    print(f"wrote {out} at zoom {z}")

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 7 and a[0] == "crop": crop_cmd(a[1:])
    elif len(a) >= 2: prepare(a[0], a[1:])
    else: print(__doc__); sys.exit(2)
