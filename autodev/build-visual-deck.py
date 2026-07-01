#!/usr/bin/env python
"""
AutoDev — before/after VISUAL deck (UI tasks).

Pairs `<shots>/before-<name>.png` with `<shots>/after-<name>.png` and lays each pair
side by side (ANTES / DEPOIS) in a 16:9 PDF, styled with the CLIENT accent color
(pass the primary hex from .agents/DESIGN.md via --accent). Complements build-deck.py
(the text deck): this one is the DESIGNER's before/after showcase.

Usage:
  python build-visual-deck.py --shots .agents/shots --out <Desktop>\\deck.pdf \\
      --title "Project" --accent "#F2C94C" [--report .agents/DESIGN-REPORT.md]

Convention: shots are named `before-<name>.png` and `after-<name>.png` (same <name>
pairs them). The designer saves them that way in Mode A (before) / Mode B (after).
"""
import argparse, glob, os, re
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
try:
    from PIL import Image
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

ap = argparse.ArgumentParser()
ap.add_argument("--shots", required=True, help="dir with before-*/after-* PNGs")
ap.add_argument("--out", required=True)
ap.add_argument("--title", default="Antes / Depois")
ap.add_argument("--accent", default="#E3B341", help="client primary hex (from DESIGN.md)")
ap.add_argument("--report", default=None, help="optional .agents/DESIGN-REPORT.md")
a = ap.parse_args()

def hexrgb(h):
    h = h.lstrip("#")
    try: return tuple(int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
    except Exception: return (0xE3/255, 0xB3/255, 0x41/255)

ACCENT = hexrgb(a.accent)
BG   = (0x0D/255, 0x11/255, 0x17/255)
TEXT = (0xE6/255, 0xED/255, 0xF3/255)
MUTED= (0x8B/255, 0x94/255, 0x9E/255)

W, H = 1280.0, 720.0
c = canvas.Canvas(a.out, pagesize=(W, H))
def bg(col=BG): c.setFillColorRGB(*col); c.rect(0, 0, W, H, fill=1, stroke=0)
def txt(x, y, s, sz, col, f="Helvetica", al="l"):
    c.setFillColorRGB(*col); c.setFont(f, sz)
    (c.drawCentredString if al == "c" else c.drawRightString if al == "r" else c.drawString)(x, y, s)
def wrap(s, f, sz, mw):
    o, cur = [], ""
    for w in s.split():
        t = (cur + " " + w).strip()
        if stringWidth(t, f, sz) <= mw: cur = t
        else:
            if cur: o.append(cur)
            cur = w
    if cur: o.append(cur)
    return o
def shot(path, bx, by, bw, bh, frame):
    iw, ih = (Image.open(path).size if HAVE_PIL else (16, 10))
    sc = min(bw/iw, bh/ih); w, h = iw*sc, ih*sc; x = bx+(bw-w)/2; y = by+(bh-h)/2
    c.setStrokeColorRGB(*frame); c.setLineWidth(1.5); c.rect(x-2, y-2, w+4, h+4, fill=0, stroke=1)
    c.drawImage(ImageReader(path), x, y, w, h)
def footer(lbl):
    c.setStrokeColorRGB(*ACCENT); c.setLineWidth(0.5); c.line(60, 40, W-60, 40)
    txt(60, 24, "AutoDev — revisao visual (antes/depois)", 9.5, MUTED)
    txt(W-60, 24, lbl, 9.5, MUTED, al="r")

def stem(p): return re.sub(r'^(before|after)-', '', os.path.splitext(os.path.basename(p))[0])
befores = {stem(p): p for p in glob.glob(os.path.join(a.shots, "before-*.png"))}
afters  = {stem(p): p for p in glob.glob(os.path.join(a.shots, "after-*.png"))}
pairs   = [(k, befores[k], afters[k]) for k in sorted(befores) if k in afters]

# cover
bg(); c.setFillColorRGB(*ACCENT); c.rect((W-90)/2, 470, 90, 4, fill=1, stroke=0)
txt(W/2, 410, a.title, 40, TEXT, "Helvetica-Bold", "c")
txt(W/2, 368, "Antes / Depois — revisao visual do design", 18, MUTED, "Helvetica", "c")
txt(W/2, 150, f"{len(pairs)} comparacoes", 13, MUTED, "Helvetica", "c")
footer("capa"); c.showPage()

# optional report summary
if a.report and os.path.exists(a.report):
    bg(); txt(60, 648, "RELATORIO", 13, ACCENT, "Helvetica-Bold")
    txt(60, 612, "Resumo do design", 26, TEXT, "Helvetica-Bold")
    with open(a.report, encoding="utf-8", errors="replace") as f:
        lines = [l.rstrip() for l in f.readlines()]
    y = 560
    for ln in lines:
        if y < 70: break
        raw = ln.strip()
        if not raw: y -= 8; continue
        head = raw.startswith("#")
        clean = raw.lstrip("#*->| ").strip()
        for w in wrap(clean, "Helvetica", 13, W-150):
            txt(75, y, w, 14 if head else 12.5, ACCENT if head else TEXT, "Helvetica-Bold" if head else "Helvetica")
            y -= 20 if head else 17
            if y < 70: break
    footer("relatorio"); c.showPage()

if not pairs:
    bg(); txt(W/2, 360, "Nenhum par before-*/after-* encontrado em " + a.shots, 15, MUTED, "Helvetica", "c")
    footer("vazio"); c.showPage()

for name, b, af in pairs:
    bg()
    txt(60, 648, "ANTES / DEPOIS", 13, ACCENT, "Helvetica-Bold")
    txt(60, 612, name.replace("-", " ").title(), 28, TEXT, "Helvetica-Bold")
    gap = 44; cw = (W-120-gap)/2; lx, rx = 60, 60+cw+gap
    txt(lx, 590, "ANTES", 13, MUTED, "Helvetica-Bold")
    txt(rx, 590, "DEPOIS", 13, ACCENT, "Helvetica-Bold")
    shot(b, lx, 120, cw, 455, MUTED)
    shot(af, rx, 120, cw, 455, ACCENT)
    footer(name); c.showPage()

c.save()
print(f"WROTE {a.out} ({len(pairs)} pairs)")
