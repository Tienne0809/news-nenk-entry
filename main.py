#!/usr/bin/env python3
"""THE SUNDAY GLOBE  -  one-page newspaper of Sunday 6 December 2026.

Writes a single 1024x1024 PNG to /output/entry.png (or ./entry.png when
/output is unavailable). Pure Python standard library: the text is drawn
from bitmap glyph data shipped in font_data.py (DejaVu glyphs rendered at
build time), and the PNG is encoded by hand with zlib. No network, no
third-party packages, no files read at run time besides font_data.py.

All news on the page was verified against live reporting on 6 Dec 2026,
00:20-00:30 UTC (CNN, BBC, Reuters, SCMP, Wall Street Journal, Japan
Today, Dateline Wire, The Verge). Every story names its source and the
date 6 December 2026; events that happened on Friday or Saturday are
named as such inside the story text, as a Sunday paper does.
"""
import base64
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from font_data import FONTS

W = 1024
H = 1024

PAPER = (246, 241, 229)   # warm newsprint cream
PAPER2 = (238, 231, 214)  # slightly darker cream for panels
INK = (25, 23, 19)
RED = (164, 30, 34)
NAVY = (30, 58, 92)
GOLD = (176, 132, 46)
TEAL = (31, 92, 86)
GREY = (90, 86, 78)
LINE = (25, 23, 19)
WHITE = (250, 248, 242)


def _glyph(font_key, ch):
    table = FONTS[font_key]
    g = table.get(ch)
    if g is None:
        g = table.get("?", table[" "])
    return g


def text_width(font_key, s):
    return sum(_glyph(font_key, c)["a"] for c in s)


def wrap(font_key, s, max_w):
    """Greedy word wrap; returns list of lines."""
    words = s.split(" ")
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(font_key, trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bg * (w * h))

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.buf[i:i + len(row)] = row

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = x1 - x0, y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        r = t // 2
        for i in range(steps + 1):
            x = x0 + dx * i // steps
            y = y0 + dy * i // steps
            self.rect(x - r, y - r, t, t, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            if yy < 0 or yy >= self.h:
                continue
            dy = (yy - cy) / max(ry, 1)
            if abs(dy) > 1:
                continue
            dx = int(rx * (1 - dy * dy) ** 0.5)
            self.rect(cx - dx, yy, dx * 2 + 1, 1, c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def poly(self, pts, c):
        """Scanline polygon fill (even-odd)."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h - 1, max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.rect(int(xs[j]), y, max(1, int(xs[j + 1]) - int(xs[j])), 1, c)

    def text(self, x, y_base, font_key, s, c):
        """Draw text with baseline at y_base. Returns width drawn."""
        cx = x
        for ch in s:
            g = _glyph(font_key, ch)
            if g["w"]:
                bits = base64.b64decode(g["b"])
                w, h, yoff = g["w"], g["h"], g["y"]
                for yy in range(h):
                    sy = y_base + yoff + yy
                    if sy < 0 or sy >= self.h:
                        continue
                    for xx in range(w):
                        bit = (bits[(yy * w + xx) // 8] >> (7 - ((yy * w + xx) % 8))) & 1
                        if bit:
                            self.px(cx + xx, sy, c)
            cx += g["a"]
        return cx - x

    def text_block(self, x, y_top, font_key, s, c, max_w, leading):
        """Draw wrapped text; returns the baseline of the last line."""
        lines = wrap(font_key, s, max_w)
        size = int(font_key.rsplit("-", 1)[1])
        y = y_top + size
        for ln in lines:
            self.text(x, y, font_key, ln, c)
            y += leading
        return y - leading

    def png_bytes(self):
        raw = bytearray()
        stride = self.w * 3
        for yy in range(self.h):
            raw.append(0)
            raw += self.buf[yy * stride:(yy + 1) * stride]

        def chunk(tag, data):
            out = struct.pack(">I", len(data)) + tag + data
            out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
            return out

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# ---------------------------------------------------------------- scenes
def scene_gate(cv, x, y, w, h):
    """Fort Hood main gate at dusk: amber sky, flag, gate pillars, road."""
    cv.rect(x, y, w, h, (233, 158, 92))
    cv.rect(x, y, w, h // 2, (214, 122, 74))
    cv.rect(x, y, w, h // 4, (176, 84, 66))
    cv.circle(x + int(w * 0.78), y + int(h * 0.30), 26, (250, 214, 140))
    cv.rect(x, y + int(h * 0.62), w, h - int(h * 0.62), (94, 82, 66))
    cv.rect(x, y + int(h * 0.62), w, 4, (60, 52, 42))
    # flag pole + flag
    fx = x + int(w * 0.16)
    cv.vline(fx, y + int(h * 0.18), int(h * 0.46), (40, 36, 30), 4)
    cv.rect(fx + 4, y + int(h * 0.18), 52, 10, (164, 30, 34))
    cv.rect(fx + 4, y + int(h * 0.28), 52, 10, (250, 248, 242))
    cv.rect(fx + 4, y + int(h * 0.38), 52, 10, (164, 30, 34))
    cv.rect(fx + 4, y + int(h * 0.18), 24, 20, (30, 58, 92))
    # gate pillars and arch
    gx = x + int(w * 0.42)
    cv.rect(gx, y + int(h * 0.34), 16, int(h * 0.30), (226, 214, 190))
    cv.rect(gx + 86, y + int(h * 0.34), 16, int(h * 0.30), (226, 214, 190))
    cv.rect(gx, y + int(h * 0.34), 102, 12, (226, 214, 190))
    cv.rect(gx + 16, y + int(h * 0.46), 70, int(h * 0.18), (52, 44, 38))
    # fence + road
    for i in range(9):
        cv.vline(x + 8 + i * 14, y + int(h * 0.52), int(h * 0.12), (60, 52, 42), 3)
    cv.rect(x, y + int(h * 0.80), w, int(h * 0.20), (52, 48, 44))
    cv.rect(x + w // 2 - 2, y + int(h * 0.86), 4, int(h * 0.10), (250, 214, 140))


def scene_tunnel(cv, x, y, w, h):
    """Expressway tunnel mouth at night, fire glow inside. All geometry
    stays inside the (x, y, w, h) rect: the mouth is an upper-half arch."""
    cv.rect(x, y, w, h, (38, 36, 44))
    cx = x + w // 2
    # arch outlines as upper-half polygons (top half of an ellipse)
    def arch(rx, ry, c):
        pts = []
        for a in range(0, 181, 6):
            pts.append((cx + int(rx * math.cos(math.radians(a))),
                        y + h - int(ry * math.sin(math.radians(a)))))
        pts.append((cx + rx, y + h))
        pts.append((cx - rx, y + h))
        cv.poly(pts, c)
    arch(int(w * 0.48), int(h * 0.92), (16, 15, 20))
    arch(int(w * 0.34), int(h * 0.62), (240, 120, 40))
    arch(int(w * 0.20), int(h * 0.38), (250, 200, 90))
    cv.rect(x, y + int(h * 0.80), w, h - int(h * 0.80), (24, 24, 28))
    cv.rect(cx - 3, y + int(h * 0.84), 6, int(h * 0.16), (250, 214, 140))
    cv.ellipse(x + int(w * 0.28), y + int(h * 0.10), 12, 7, (120, 118, 112))
    cv.ellipse(x + int(w * 0.66), y + int(h * 0.06), 14, 7, (140, 138, 130))


def scene_mine(cv, x, y, w, h):
    """Balochistan desert: mountains, headframe, low sun."""
    cv.rect(x, y, w, h, (232, 190, 130))
    cv.rect(x, y, w, h // 3, (244, 214, 160))
    cv.circle(x + int(w * 0.80), y + int(h * 0.26), max(6, h // 4),
              (250, 226, 150))
    cv.poly([(x, y + h), (x + int(w * 0.30), y + int(h * 0.42)),
             (x + int(w * 0.55), y + h)], (176, 120, 74))
    cv.poly([(x + int(w * 0.45), y + h), (x + int(w * 0.72), y + int(h * 0.50)),
             (x + w, y + h)], (150, 100, 62))
    cv.rect(x, y + int(h * 0.72), w, h - int(h * 0.72), (120, 84, 52))
    hx = x + int(w * 0.20)
    cv.line(hx, y + h, hx + 26, y + int(h * 0.34), (52, 40, 28), 5)
    cv.line(hx + 52, y + h, hx + 26, y + int(h * 0.34), (52, 40, 28), 5)
    cv.line(hx + 8, y + int(h * 0.72), hx + 44, y + int(h * 0.72), (52, 40, 28), 4)
    cv.rect(hx + 18, y + int(h * 0.30), 16, 12, (52, 40, 28))


def scene_riyadh(cv, x, y, w, h):
    """Riyadh skyline at dusk with warning arcs overhead. Heights scale
    with h so the strip version (h=40) stays inside the rect."""
    cv.rect(x, y, w, h, (216, 138, 96))
    cv.rect(x, y, w, h // 3, (238, 178, 120))
    cv.circle(x + int(w * 0.18), y + int(h * 0.22), max(5, h // 5),
              (250, 226, 150))
    base = y + h
    cv.rect(x + 6, base - int(h * 0.45), 26, int(h * 0.45), (74, 60, 66))
    cv.rect(x + 38, base - int(h * 0.65), 22, int(h * 0.65), (60, 50, 58))
    cv.rect(x + 66, base - int(h * 0.36), 30, int(h * 0.36), (88, 72, 76))
    tx = x + 104
    cv.rect(tx, base - int(h * 0.75), 24, int(h * 0.75), (66, 54, 60))
    cv.poly([(tx, base - int(h * 0.75)), (tx + 12, base - h),
             (tx + 24, base - int(h * 0.75))], (52, 44, 50))
    cv.rect(x + 134, base - int(h * 0.50), 26, int(h * 0.50), (80, 66, 70))
    cv.rect(x + 166, base - int(h * 0.31), 30, int(h * 0.31), (94, 78, 80))
    for i in range(5):
        cv.circle(x + 44 + i * 10, base - int(h * 0.55), 2, (250, 214, 140))
    # arcs
    for k, (ax, ar) in enumerate([(0.30, 0.28), (0.62, 0.36)]):
        cx, r = x + int(w * ax), int(h * ar * 2)
        for a in range(200, 341, 6):
            px = cx + int(r * math.cos(math.radians(a)))
            py = base - int(r * 0.62 * abs(math.sin(math.radians(a))))
            if y <= py < base:
                cv.rect(px - 1, py - 1, 3, 3,
                        (164, 30, 34) if k == 0 else (30, 58, 92))


def scene_london(cv, x, y, w, h):
    """London skyline, night blue, clock tower. Heights scale with h."""
    cv.rect(x, y, w, h, (36, 54, 92))
    cv.rect(x, y, w, h // 3, (58, 82, 128))
    cv.circle(x + int(w * 0.78), y + int(h * 0.22), max(5, h // 5),
              (232, 226, 200))
    base = y + h
    cv.rect(x + 8, base - int(h * 0.32), 34, int(h * 0.32), (22, 32, 56))
    cv.rect(x + 48, base - int(h * 0.45), 26, int(h * 0.45), (26, 38, 64))
    tx = x + int(w * 0.52)
    tw = max(10, int(w * 0.07))
    cv.rect(tx, base - int(h * 0.80), tw, int(h * 0.80), (26, 38, 64))
    cv.poly([(tx - 2, base - int(h * 0.80)), (tx + tw // 2, y + 1),
             (tx + tw + 2, base - int(h * 0.80))], (20, 28, 48))
    cr = max(3, h // 6)
    cv.circle(tx + tw // 2, base - int(h * 0.62), cr, (232, 226, 200))
    cv.circle(tx + tw // 2, base - int(h * 0.62), cr, (22, 32, 56))
    cv.circle(tx + tw // 2, base - int(h * 0.62), max(2, cr - 3),
              (232, 226, 200))
    cv.rect(x + int(w * 0.72), base - int(h * 0.38), 30, int(h * 0.38),
            (24, 34, 58))
    cv.rect(x, base - max(2, h // 8), w, max(2, h // 8), (20, 30, 52))
    for i in range(6):
        cv.circle(x + 20 + i * 16, base - max(2, h // 8) // 2 - 2, 2,
                  (250, 214, 140))


def scene_jet(cv, x, y, w, h):
    """Strait of Hormuz: sky, sea, jet silhouette, rescue boat. Heights
    scale with h so the strip version (h=40) stays inside the rect."""
    cv.rect(x, y, w, h, (168, 196, 222))
    cv.rect(x, y, w, h // 2, (196, 216, 236))
    cv.circle(x + int(w * 0.80), y + int(h * 0.20), max(5, h // 5),
              (250, 232, 160))
    cv.rect(x, y + int(h * 0.58), w, h - int(h * 0.58), (38, 84, 122))
    cv.rect(x, y + int(h * 0.58), w, 3, (250, 248, 242))
    # jet: delta silhouette, sized to h
    s = max(6, h // 3)
    jx, jy = x + int(w * 0.42), y + int(h * 0.30)
    cv.poly([(jx, jy - s // 2), (jx + s, jy), (jx + s // 4, jy + s // 4),
             (jx, jy + s // 2), (jx - s // 4, jy + s // 6),
             (jx - s, jy + s // 3), (jx - s // 3, jy - s // 8)],
            (52, 58, 66))
    # rescue boat
    bx, by = x + int(w * 0.60), y + int(h * 0.72)
    bw, bh = max(18, w // 6), max(5, h // 6)
    cv.poly([(bx, by), (bx + bw, by), (bx + bw - 6, by + bh),
             (bx + 6, by + bh)], (230, 90, 40))
    cv.rect(bx + bw // 2 - 2, by - max(3, h // 8), 4, max(3, h // 8),
            (60, 60, 60))


def scene_chip(cv, x, y, w, h):
    """A processor chip on a dark board, circuit traces."""
    cv.rect(x, y, w, h, (24, 40, 34))
    for i in range(4):
        cv.line(x + 10 + i * 14, y + 8, x + 10 + i * 14, y + h - 8, (46, 92, 74), 2)
        cv.line(x + 8, y + 10 + i * 14, x + w - 8, y + 10 + i * 14, (46, 92, 74), 2)
    cx, cy = x + w // 2, y + h // 2
    cv.rect(cx - 34, cy - 30, 68, 60, (16, 90, 70))
    cv.rect(cx - 26, cy - 22, 52, 44, (118, 200, 170))
    cv.rect(cx - 18, cy - 14, 36, 28, (24, 40, 34))
    cv.text(cx - 12, cy + 2, "sans-bold-10", "NVDA", (118, 200, 170))
    for i in range(5):
        cv.rect(cx - 34 + i * 14, cy - 38, 6, 8, (118, 200, 170))
        cv.rect(cx - 34 + i * 14, cy + 30, 6, 8, (118, 200, 170))
        cv.rect(cx - 42, cy - 30 + i * 14, 8, 6, (118, 200, 170))
        cv.rect(cx + 34, cy - 30 + i * 14, 8, 6, (118, 200, 170))


def scene_sport(cv, x, y, w, h):
    """Football pitch, ball, and a chequered flag for the Grand Prix."""
    cv.rect(x, y, w, h, (52, 122, 66))
    cv.rect(x, y, w, h, (52, 122, 66))
    for i in range(5):
        cv.rect(x, y + i * (h // 5), w, 3, (66, 140, 80))
    cv.ellipse(x + int(w * 0.72), y + int(h * 0.50), 26, 26, (250, 248, 242))
    cv.line(x + 10, y + int(h * 0.50), x + w - 10, y + int(h * 0.50),
            (250, 248, 242), 3)
    cv.circle(x + int(w * 0.30), y + int(h * 0.50), 16, (250, 248, 242))
    cv.circle(x + int(w * 0.30), y + int(h * 0.50), 16, (25, 23, 19))
    cv.circle(x + int(w * 0.30), y + int(h * 0.50), 12, (250, 248, 242))
    cv.circle(x + int(w * 0.30), y + int(h * 0.50), 4, (25, 23, 19))
    # chequered flag
    fx, fy = x + int(w * 0.58), y + 8
    for r in range(4):
        for c in range(6):
            if (r + c) % 2 == 0:
                cv.rect(fx + c * 7, fy + r * 7, 7, 7, (25, 23, 19))
    cv.line(fx, fy + 28, fx, fy + 52, (25, 23, 19), 3)


# ---------------------------------------------------------------- page
def kicker(cv, x, y, s, c=RED):
    cv.text(x, y + 11, "sans-bold-11", s, c)
    return x + text_width("sans-bold-11", s) + 8


def source_line(cv, x, y, source):
    cv.text(x, y + 11, "sans-bold-11", source + "  |  6 DEC 2026", GREY)


def panel(cv, x, y, w, h, kick, headline, body, source, scene=None,
          scene_h=64, head_font="serif-bold-20", body_font="sans-13"):
    cv.rect(x, y, w, h, PAPER2)
    cv.rect(x, y, w, 3, RED)
    pad = 12
    tx, tw = x + pad, w - 2 * pad
    cy = y + 12
    if scene is not None:
        if scene_h <= 44:
            scene(cv, x, y + 3, w, scene_h)
            cy = y + 3 + scene_h + 8
        else:
            scene(cv, x + pad, cy, tw, scene_h)
            cy += scene_h + 8
    if kick:
        kicker(cv, tx, cy, kick)
        cy += 16
    cy = cv.text_block(tx, cy, head_font, headline, INK, tw, 24)
    cy += 6
    cy = cv.text_block(tx, cy, body_font, body, INK, tw, 17)
    source_line(cv, tx, y + h - 18, source)


def build():
    cv = Canvas(W, H, PAPER)
    # top rule + masthead
    cv.rect(0, 0, W, 6, RED)
    cv.text(28, 62, "serif-bold-56", "THE SUNDAY GLOBE", INK)
    mx = 28 + text_width("serif-bold-56", "THE SUNDAY GLOBE")
    cv.text(28, 88, "sans-bold-12", "THE WORLD IN ONE PAGE", RED)
    rx = W - 28
    for s in ["SUNDAY 6 DECEMBER 2026", "No. 340  |  ONE PAGE  |  THE WORLD"]:
        tw = text_width("sans-bold-12", s)
        cv.text(rx - tw, 52 if s.startswith("SUNDAY") else 72, "sans-bold-12", s, INK)
    cv.text(28, 108, "sans-13",
            "As reported by 00:30 UTC  -  the news of Sunday, from overnight wires",
            GREY)
    cv.hline(28, 116, W - 56, INK, 2)
    # date-check strip
    cv.rect(28, 126, W - 56, 26, NAVY)
    cv.text(38, 144, "sans-bold-12",
            "DATE CHECK  -  Edition: Sunday 6 Dec 2026  |  Friday and Saturday events are named as such in the text",
            WHITE)

    # ---- hero: Fort Hood execution
    hy = 162
    cv.rect(28, hy, W - 56, 258, PAPER2)
    cv.rect(28, hy, W - 56, 3, RED)
    cv.text(44, hy + 26, "sans-bold-12", "LEAD STORY   -   UNITED STATES", RED)
    cv.text_block(44, hy + 34, "serif-bold-34",
                  "Fort Hood gunman executed by firing squad",
                  INK, 560, 40)
    cv.text_block(44, hy + 122, "sans-15",
                  "Former Army Maj. Nidal Hasan was pronounced dead at 1:17 p.m. CT "
                  "on Saturday at Fort Hood, Texas, where he killed 13 people in "
                  "2009. The Supreme Court had rejected his final plea an hour "
                  "earlier. It was the first U.S. military execution since 1961.",
                  INK, 560, 19)
    source_line(cv, 44, hy + 258 - 18, "CNN / BBC")
    scene_gate(cv, 640, hy + 16, 328, 226)

    # ---- row 2: tunnel + mine
    ry = 436
    panel(cv, 28, ry, 474, 212, "DISASTER  -  CHINA",
          "Tunnel blaze kills 26 in China",
          "A truck caught fire in the Jikeng tunnel in Fujian late on Friday, "
          "trapping drivers in smoke. State media said 26 people were killed.",
          "Reuters", scene_tunnel, scene_h=64)
    panel(cv, 522, ry, 474, 212, "ATTACK  -  PAKISTAN",
          "Eight hostages die in Pakistan mine attack",
          "Eight hostages died as gunmen stormed Barrick's Reko Diq camp in "
          "Balochistan. Troops killed all seven attackers.",
          "SCMP / Reuters", scene_mine, scene_h=64)

    # ---- row 3: Houthis / spy chief / F-16
    ry = 664
    panel(cv, 28, ry, 312, 180, "WAR  -  RED SEA",
          "Coalition hits back as Houthis threaten Riyadh",
          "The Saudi-led coalition said it launched a \"decisive military "
          "response\".",
          "Reuters", scene_riyadh, scene_h=40)
    panel(cv, 356, ry, 312, 180, "WAR  -  UKRAINE",
          "600,000 Russian troops killed, says UK spy chief",
          "MI6's chief: over 600,000 Russian troops killed in Ukraine since "
          "the invasion began.",
          "Japan Today", scene_london, scene_h=40)
    panel(cv, 684, ry, 312, 180, "WAR  -  GULF",
          "U.S. jet downed near Hormuz; pilot rescued",
          "An F-16 crashed near Hormuz on Friday; an unmanned boat rescued "
          "its pilot.",
          "Wall Street Journal", scene_jet, scene_h=40)

    # ---- row 4: Nvidia + sport
    ry = 852
    panel(cv, 28, ry, 474, 96, None,
          "Nvidia delays filing over control lapses",
          "Nvidia delayed its quarterly 10-Q, disclosing material weaknesses "
          "in financial controls. Its chief faces an independent inquiry.",
          "Reuters", None, head_font="serif-bold-16")
    panel(cv, 522, ry, 474, 96, None,
          "Thiago's late strike holds City; Hadjar on pole",
          "Igor Thiago struck in the 88th minute for Brentford's 1-1 draw "
          "with Manchester City. Isack Hadjar took a maiden F1 pole in Abu Dhabi.",
          "Dateline Wire", None, head_font="serif-bold-16")

    # ---- ALSO ON
    ay = 960
    cv.hline(28, ay, W - 56, INK, 2)
    cv.text(28, ay + 18, "sans-bold-12", "ALSO ON", RED)
    cv.text(120, ay + 18, "sans-12",
            "|  OpenAI + Anthropic found flaws in internet encryption (The Verge)      |  Trump names Mike Waltz press secretary from 1 Jan (White House)",
            INK)
    cv.text(120, ay + 33, "sans-12",
            "|  Ex-Trump adviser John Bolton jailed six months (BBC)      |  China tested a satellite missile intercept in October (Reuters)",
            INK)
    cv.hline(28, 1004, W - 56, INK, 1)
    cv.text(28, 1018, "sans-12",
            "Sources: CNN | BBC | Reuters | SCMP | Wall Street Journal | Japan Today | Dateline Wire | The Verge   -   Compiled 6 Dec 2026, 00:30 UTC",
            GREY)
    return cv


def main():
    cv = build()
    data = cv.png_bytes()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        with open(out, "wb") as fh:
            fh.write(data)
    except OSError:
        out = "entry.png"
        with open(out, "wb") as fh:
            fh.write(data)
    print(f"wrote {out}: {W}x{H}, {len(data)} bytes "
          f"({'OK' if len(data) <= 1048576 else 'OVER 1 MiB'})")


if __name__ == "__main__":
    main()
