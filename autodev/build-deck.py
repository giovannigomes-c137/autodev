#!/usr/bin/env python3
"""
AutoDev deck generator - a SIMPLE, friendly PDF anyone can read, optionally
BRANDED with each project's company logo + colour palette.

It tells the story of what changed in plain words (from .agents/SUMMARY.md), big
type, lots of whitespace. If a project site is known (--site, or a repo
.autodev/brand.json with {"url": "..."}, or package.json homepage), it fetches the
logo and derives an accent colour from it, and styles the deck in that brand.
Brand assets are cached globally under ~/.claude/autodev/brands/ (the repo is not
touched). Any failure degrades gracefully to the default theme.

Usage: python build-deck.py --repo <path> [--site <url>] [--refresh-brand] [--title <name>] --out <file.pdf>
"""
import argparse
import io
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request
from collections import Counter
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit

W, H = 960.0, 540.0  # 16:9
DEF_ACCENT = (14, 159, 143)
INK = HexColor("#243044")
MUTED = HexColor("#7a8699")

# Mutable theme (overridden by a brand when available).
ACCENT = HexColor("#0e9f8f")
ACCENT_DK = HexColor("#0b7d70")
SOFT = HexColor("#eafbf8")
FAINT = HexColor("#cdeee9")
LOGO = None  # path to a brand logo PNG, or None
CIRCLE_TEXT = white
CLOSE_TEXT = white

UA = "Mozilla/5.0 (AutoDev brand fetch)"


# ---------------- git / files ----------------
def git(repo, args):
    try:
        return subprocess.run(["git", "-C", repo] + args, capture_output=True,
                              text=True, encoding="utf-8", errors="replace").stdout.strip()
    except Exception:
        return ""


def read(repo, rel):
    p = os.path.join(repo, rel)
    if os.path.isfile(p):
        try:
            with open(p, encoding="utf-8-sig", errors="replace") as f:
                return f.read()
        except Exception:
            return ""
    return ""


def parse_summary(text):
    out, cur = [], None
    for raw in text.split("\n"):
        s = raw.strip()
        if s.startswith("## "):
            cur = (s[3:].strip(), [])
            out.append(cur)
        elif cur is not None and s:
            if s.startswith(("- ", "* ")):
                cur[1].append(s[2:].strip())
            elif not s.startswith("#"):
                cur[1].append(s)
    return [(h, b) for h, b in out if b]


# ---------------- branding ----------------
def _http(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), (r.headers.get_content_type() or "")


def _resolve_site(repo, site_arg):
    if site_arg:
        return site_arg
    bj = read(repo, os.path.join(".autodev", "brand.json"))
    if bj:
        try:
            u = json.loads(bj).get("url")
            if u:
                return u
        except Exception:
            pass
    pj = read(repo, "package.json")
    if pj:
        try:
            h = json.loads(pj).get("homepage")
            if h:
                return h
        except Exception:
            pass
    return ""


def _logo_candidates(site, html):
    domain = urllib.parse.urlparse(site).netloc or site
    c = []
    if html:
        m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
             or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html, re.I))
        if m:
            c.append(urllib.parse.urljoin(site, m.group(1)))
        for m in re.finditer(r'<link[^>]+rel=["\'][^"\']*apple-touch-icon[^"\']*["\'][^>]+href=["\']([^"\']+)', html, re.I):
            c.append(urllib.parse.urljoin(site, m.group(1)))
        for m in re.finditer(r'<link[^>]+rel=["\'][^"\']*icon[^"\']*["\'][^>]+href=["\']([^"\']+)', html, re.I):
            c.append(urllib.parse.urljoin(site, m.group(1)))
    if domain:
        c.append("https://logo.clearbit.com/%s" % domain)
        c.append("https://www.google.com/s2/favicons?domain=%s&sz=128" % domain)
    return c


def _try_image(url):
    try:
        if url.lower().split("?")[0].endswith(".svg"):
            return None  # Pillow can't rasterize SVG without extra deps
        data, ctype = _http(url)
        if "svg" in ctype:
            return None
        from PIL import Image
        img = Image.open(io.BytesIO(data))
        img.load()
        if img.width < 24 or img.height < 24:
            return None
        return img
    except Exception:
        return None


def _accent_from_image(img):
    from PIL import Image
    rgba = img.convert("RGBA")
    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(bg, rgba).convert("RGB").resize((64, 64))
    colors = flat.getcolors(64 * 64) or []

    def sat(c):
        mx, mn = max(c), min(c)
        return 0.0 if mx == 0 else (mx - mn) / mx

    cands = [(n, c) for n, c in colors
             if min(c) <= 225 and max(c) >= 35 and sat(c) >= 0.22]
    if not cands:
        return None
    cands.sort(key=lambda x: x[0] * (0.5 + sat(x[1])), reverse=True)
    return cands[0][1]


def _accent_from_html(html):
    """The brand colour from the page: theme-color meta if real, else the most
    frequent saturated hex in the CSS (logos are often monochrome; the real brand
    colour lives in the stylesheet)."""
    if not html:
        return None

    def rgb(h):
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    def sat(c):
        mx, mn = max(c), min(c)
        return 0.0 if mx == 0 else (mx - mn) / mx

    def good(c):
        return min(c) <= 230 and max(c) >= 30 and sat(c) >= 0.30

    m = re.search(r'name=["\']theme-color["\'][^>]+content=["\']\s*(#[0-9a-fA-F]{6})', html, re.I)
    if m:
        c = rgb(m.group(1))
        if good(c):
            return c

    cnt = Counter(h.lower() for h in re.findall(r'#[0-9a-fA-F]{6}', html))
    scored = [(n, rgb(h)) for h, n in cnt.items() if good(rgb(h))]
    if not scored:
        return None
    scored.sort(key=lambda x: x[0] * (0.6 + sat(x[1])), reverse=True)
    return scored[0][1]


def _hex(t):
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, v))) for v in t)


def _readable_on(rgb):
    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    return white if lum < 145 else INK


def get_brand(repo, site_arg, refresh):
    """Return a brand dict (accent colours + logo path) or None."""
    site = _resolve_site(repo, site_arg)
    if not site:
        return None
    if not site.startswith("http"):
        site = "https://" + site
    domain = urllib.parse.urlparse(site).netloc or "site"
    cache_dir = os.path.join(os.path.expanduser("~"), ".claude", "autodev", "brands")
    os.makedirs(cache_dir, exist_ok=True)
    meta_path = os.path.join(cache_dir, domain + ".json")
    logo_path = os.path.join(cache_dir, domain + ".png")

    if not refresh and os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                m = json.load(f)
            return _brand_from(m["accent_rgb"], logo_path)
        except Exception:
            pass

    html = ""
    try:
        body, _ = _http(site)
        html = body.decode("utf-8", "replace")
    except Exception:
        html = ""

    # Accent: real brand colour from the page CSS first (logos are often mono),
    # else the logo's dominant colour, else the default theme.
    accent = _accent_from_html(html)

    img = None
    for url in _logo_candidates(site, html):
        img = _try_image(url)
        if img:
            break
    has_logo = False
    if img is not None:
        try:
            img.convert("RGBA").save(logo_path)
            has_logo = True
        except Exception:
            has_logo = False
        if accent is None:
            accent = _accent_from_image(img)

    if accent is None and not has_logo:
        return None  # nothing to brand with
    if accent is None:
        accent = DEF_ACCENT

    try:
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({"url": site, "accent_rgb": list(accent), "logo": has_logo}, f)
    except Exception:
        pass
    return _brand_from(accent, logo_path if has_logo else None)


def _brand_from(accent_rgb, logo_path):
    accent_rgb = tuple(accent_rgb)
    dk = tuple(int(v * 0.72) for v in accent_rgb)
    soft = tuple(int(v + (255 - v) * 0.90) for v in accent_rgb)
    faint = tuple(int(v + (255 - v) * 0.78) for v in accent_rgb)
    return {
        "accent": HexColor(_hex(accent_rgb)),
        "accent_dk": HexColor(_hex(dk)),
        "soft": HexColor(_hex(soft)),
        "faint": HexColor(_hex(faint)),
        "logo": logo_path if os.path.isfile(logo_path) else None,
        "circle_text": _readable_on(accent_rgb),
        "close_text": _readable_on(dk),
    }


def apply_brand(brand):
    global ACCENT, ACCENT_DK, SOFT, FAINT, LOGO, CIRCLE_TEXT, CLOSE_TEXT
    ACCENT = brand["accent"]
    ACCENT_DK = brand["accent_dk"]
    SOFT = brand["soft"]
    FAINT = brand["faint"]
    LOGO = brand["logo"]
    CIRCLE_TEXT = brand["circle_text"]
    CLOSE_TEXT = brand["close_text"]


# ---------------- drawing ----------------
def wrap(text, font, size, maxw):
    return simpleSplit(text, font, size, maxw)


def bg(c):
    c.setFillColor(white)
    c.rect(0, 0, W, H, fill=1, stroke=0)


def draw_logo(c, x, y, maxw, maxh):
    if not LOGO:
        return False
    try:
        c.drawImage(LOGO, x, y, width=maxw, height=maxh, mask="auto",
                    preserveAspectRatio=True, anchor="sw")
        return True
    except Exception:
        return False


def footer(c, page, total):
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9)
    c.drawRightString(W - 54, 34, "%d / %d" % (page, total))


def cover(c, title, sub):
    bg(c)
    c.setFillColor(SOFT)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(ACCENT)
    c.rect(0, H - 12, W, 12, fill=1, stroke=0)
    if not draw_logo(c, 72, H - 150, 260, 64):
        c.setFillColor(ACCENT_DK)
        c.setFont("Helvetica-Bold", 15)
        c.drawString(72, H - 150, "AUTODEV")
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 48)
    y = H - 215
    for ln in wrap(title, "Helvetica-Bold", 48, W - 200):
        c.drawString(72, y, ln)
        y -= 54
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 18)
    for ln in wrap(sub, "Helvetica", 18, W - 200):
        c.drawString(72, y - 6, ln)
        y -= 26
    c.setFillColor(ACCENT)
    c.circle(W - 150, 150, 70, fill=1, stroke=0)
    c.setFillColor(CIRCLE_TEXT)
    c.setFont("Helvetica-Bold", 40)
    c.drawCentredString(W - 150, 134, "OK")
    c.showPage()


def section(c, heading, bullets, page, total, idx):
    bg(c)
    c.setFillColor(FAINT)
    c.setFont("Helvetica-Bold", 150)
    c.drawRightString(W - 40, H - 170, str(idx))
    c.setFillColor(ACCENT)
    c.roundRect(56, H - 118, 14, 64, 4, fill=1, stroke=0)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 30)
    hy = H - 92
    for ln in wrap(heading, "Helvetica-Bold", 30, W - 230):
        c.drawString(86, hy, ln)
        hy -= 34
    y = hy - 26
    for b in bullets:
        c.setFillColor(ACCENT)
        c.circle(78, y + 6, 4, fill=1, stroke=0)
        c.setFillColor(INK)
        c.setFont("Helvetica", 17)
        for ln in wrap(b, "Helvetica", 17, W - 170):
            c.drawString(96, y, ln)
            y -= 27
        y -= 11
    draw_logo(c, 56, 24, 120, 26)
    footer(c, page, total)
    c.showPage()


def closing(c, branch, page, total):
    bg(c)
    c.setFillColor(ACCENT_DK)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(CLOSE_TEXT)
    c.setFont("Helvetica-Bold", 40)
    c.drawString(72, H - 230, "Tudo pronto!")
    c.setFont("Helvetica", 18)
    c.drawString(72, H - 280, "Esta tudo guardado e seguro, esperando voce revisar.")
    if branch:
        c.setFont("Helvetica-Bold", 16)
        c.drawString(72, H - 318, "Onde:  branch  " + branch)
    c.setFont("Helvetica", 12)
    c.drawString(72, 60, "Feito automaticamente pelo AutoDev.")
    c.showPage()


def chunk(items, n):
    return [items[i:i + n] for i in range(0, len(items), n)] or [[]]


def build(repo, title, out, site_arg, refresh):
    brand = None
    try:
        brand = get_brand(repo, site_arg, refresh)
    except Exception:
        brand = None
    if brand:
        apply_brand(brand)

    branch = git(repo, ["rev-parse", "--abbrev-ref", "HEAD"]) or ""
    summary = read(repo, os.path.join(".agents", "SUMMARY.md"))
    sections = parse_summary(summary) if summary else []

    slides = []
    idx = 0
    for heading, bullets in sections:
        idx += 1
        for part in chunk(bullets, 5):
            slides.append((heading, part, idx))
    if not slides:
        slides.append(("Mudancas aplicadas",
                       ["As alteracoes foram concluidas. Veja a branch para os detalhes."], 1))

    total = 2 + len(slides)
    sub = "O que foi feito - em palavras simples, facil de entender"

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    c = canvas.Canvas(out, pagesize=(W, H))
    c.setTitle(title + " - AutoDev")
    cover(c, title, sub)
    page = 1
    for heading, bullets, sidx in slides:
        page += 1
        section(c, heading, bullets, page, total, sidx)
    closing(c, branch, total, total)
    c.save()
    return out, (brand is not None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--site", default="")
    ap.add_argument("--base", default="")  # accepted for compatibility; unused
    ap.add_argument("--refresh-brand", action="store_true")
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)
    title = a.title or os.path.basename(repo.rstrip("/\\")) or "Projeto"
    out, branded = build(repo, title, a.out, a.site, a.refresh_brand)
    print("WROTE " + out + ("  [branded]" if branded else "  [default theme]"))


if __name__ == "__main__":
    main()
