#!/usr/bin/env python3
"""news-image-20261127 v2 — poster of Friday 27 November 2026 world news.

Draws a 1024x1024 newspaper poster with a pure-Python PNG writer.
Rendered at 2048x2048 and box-downsampled to 1024 so text stays legible
at ~300 px. Standard library only, no network, deterministic output.
Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
"""
import os
import struct
import zlib

# ---------------------------------------------------------------- font (5x7)
# Each glyph: 7 rows of 5 bits, '#' = ink.
GLYPHS = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    '*': ("00000", "10101", "01110", "10101", "00000", "00000", "00000"),
}

# ---------------------------------------------------------------- canvas
SS = 2            # supersample factor
W, H = 1024, 1024
SW, SH = W * SS, H * SS


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(rgb)

    def rect(self, x, y, w, h, rgb):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i:i + 3] = bytes(rgb)

    def disc(self, cx, cy, r, rgb):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        for yy in range(cy - ry, cy + ry + 1):
            dy = (yy - cy) / ry
            dx = int(rx * (1 - dy * dy) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, rgb)

    def line(self, x0, y0, x1, y1, t, rgb):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for s in range(steps + 1):
            x = x0 + (x1 - x0) * s // steps
            y = y0 + (y1 - y0) * s // steps
            self.rect(x - t // 2, y - t // 2, t, t, rgb)

    def tri(self, x0, y0, x1, y1, x2, y2, rgb):
        # filled triangle by scanlines
        ys = sorted([(x0, y0), (x1, y1), (x2, y2)], key=lambda p: p[1])
        (ax, ay), (bx, by), (cx, cy) = ys
        def interp(y, p, q):
            if q[1] == p[1]:
                return p[0]
            return p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])
        for y in range(ay, cy + 1):
            if y < by:
                xa, xb = interp(y, (ax, ay), (bx, by)), interp(y, (ax, ay), (cx, cy))
            else:
                xa, xb = interp(y, (bx, by), (cx, cy)), interp(y, (ax, ay), (cx, cy))
            if xa > xb:
                xa, xb = xb, xa
            self.rect(int(xa), y, int(xb) - int(xa) + 1, 1, rgb)

    def text(self, x, y, s, scale, rgb, align="left"):
        """Draw uppercase text; returns width in px."""
        s = s.upper()
        cw = 6 * scale
        total = len(s) * cw - scale
        if align == "center":
            x -= total // 2
        elif align == "right":
            x -= total
        for ci, ch in enumerate(s):
            g = GLYPHS.get(ch, GLYPHS[' '])
            ox = x + ci * cw
            for row in range(7):
                bits = g[row]
                for col in range(5):
                    if bits[col] == '1':
                        self.rect(ox + col * scale, y + row * scale,
                                  scale, scale, rgb)
        return total

    def text_width(self, s, scale):
        return len(s) * 6 * scale - scale

    def wrap(self, s, scale, max_w):
        """Greedy word wrap; returns list of lines."""
        words = s.upper().split(" ")
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if self.text_width(trial, scale) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines


def downsample(src):
    out = Canvas(W, H)
    for y in range(H):
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                for dx in range(SS):
                    i = ((2 * y + dy) * SW + 2 * x + dx) * 3
                    for c in range(3):
                        acc[c] += src.px[i + c]
            i = (y * W + x) * 3
            out.px[i:i + 3] = bytes(a // 4 for a in acc)
    return out


def write_png(path, img):
    raw = bytearray()
    for y in range(img.h):
        raw.append(0)
        raw += img.px[y * img.w * 3:(y + 1) * img.w * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", img.w, img.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- palette
PAPER = (246, 241, 229)
INK = (16, 35, 63)
NAVY = (16, 35, 63)
RED = (178, 34, 34)
WHITE = (255, 255, 255)
CREAM = (246, 241, 229)
DARK = (30, 30, 30)
GREY = (90, 96, 104)
PANEL_BG = (255, 255, 255)
GOLD = (201, 162, 39)
ORANGE = (232, 116, 26)
YELLOW = (245, 197, 66)
GREEN = (34, 139, 80)
TEAL = (18, 130, 130)
BLUE = (42, 100, 180)
SKY = (135, 190, 230)
BROWN = (122, 74, 30)

TAG_COLORS = [RED, TEAL, BLUE, GREEN, ORANGE, (120, 60, 140)]


def draw_parliament(cv, x, y, s):
    """Columns + pediment + ballot box."""
    cv.tri(x, y + 30 * s // 10, x + 55 * s // 10, y, x + 110 * s // 10,
           y + 30 * s // 10, NAVY)
    cv.rect(x, y + 32 * s // 10, 110 * s // 10, 8 * s // 10, NAVY)
    for i in range(3):
        cx = x + (8 + i * 38) * s // 10
        cv.rect(cx, y + 44 * s // 10, 14 * s // 10, 52 * s // 10, NAVY)
    cv.rect(x, y + 98 * s // 10, 110 * s // 10, 8 * s // 10, NAVY)
    cv.rect(x + 118 * s // 10, y + 62 * s // 10, 64 * s // 10, 44 * s // 10, RED)
    cv.rect(x + 118 * s // 10, y + 62 * s // 10, 64 * s // 10, 10 * s // 10, INK)
    cv.text(x + 150 * s // 10, y + 80 * s // 10, "65-65", 2 * s // 10,
            WHITE, align="center")


def draw_flame(cv, x, y, s, big=False):
    """Stylised flame: outer orange, inner yellow."""
    h = 110 * s // 10 if big else 90 * s // 10
    w = 70 * s // 10 if big else 56 * s // 10
    cv.ellipse(x + w // 2, y + h - 18 * s // 10, w // 2, 18 * s // 10, ORANGE)
    cv.tri(x + 4 * s // 10, y + h - 20 * s // 10,
           x + w // 2, y, x + w - 4 * s // 10, y + h - 20 * s // 10, ORANGE)
    cv.ellipse(x + w // 2, y + h - 12 * s // 10, w // 4, 12 * s // 10, YELLOW)
    cv.tri(x + w // 2 - 8 * s // 10, y + h - 14 * s // 10,
           x + w // 2, y + 22 * s // 10,
           x + w // 2 + 8 * s // 10, y + h - 14 * s // 10, YELLOW)


def draw_bars(cv, x, y, s, up=True):
    """Rising (or falling) bar chart with an arrow."""
    heights = [26, 44, 62, 84] if up else [84, 62, 44, 26]
    cols = [TEAL, TEAL, GREEN, GREEN] if up else [RED, RED, ORANGE, ORANGE]
    for i, hh in enumerate(heights):
        bx = x + i * 44 * s // 10
        cv.rect(bx, y + 96 * s // 10 - hh * s // 10, 30 * s // 10,
                hh * s // 10, cols[i])
    x0, y0 = x, y + 96 * s // 10 - heights[0] * s // 10 - 14 * s // 10
    x1, y1 = x + 3 * 44 * s // 10 + 15 * s // 10, \
        y + 96 * s // 10 - heights[3] * s // 10 - 14 * s // 10
    cv.line(x0, y0, x1, y1, 6 * s // 10, INK)
    cv.tri(x1, y1 - 12 * s // 10, x1 + 16 * s // 10, y1,
           x1, y1 + 12 * s // 10, INK)


def draw_football(cv, x, y, s):
    """Oval ball + goal posts."""
    cv.ellipse(x + 60 * s // 10, y + 55 * s // 10, 58 * s // 10, 38 * s // 10,
               (120, 60, 140))
    cv.ellipse(x + 60 * s // 10, y + 55 * s // 10, 44 * s // 10, 26 * s // 10,
               (150, 95, 170))
    cv.line(x + 20 * s // 10, y + 55 * s // 10, x + 100 * s // 10,
            y + 55 * s // 10, 4 * s // 10, WHITE)
    cv.rect(x + 130 * s // 10, y + 10 * s // 10, 6 * s // 10, 86 * s // 10, NAVY)
    cv.rect(x + 162 * s // 10, y + 10 * s // 10, 6 * s // 10, 86 * s // 10, NAVY)
    cv.rect(x + 130 * s // 10, y + 10 * s // 10, 38 * s // 10, 6 * s // 10, NAVY)
    cv.disc(x + 133 * s // 10, y + 4 * s // 10, 4 * s // 10, GOLD)


def draw_coins(cv, x, y, s):
    """Stack of coins + yen sign bar."""
    for i in range(3):
        cv.ellipse(x + 40 * s // 10, y + (86 - i * 22) * s // 10,
                   40 * s // 10, 10 * s // 10, GOLD)
        cv.rect(x, y + (86 - i * 22) * s // 10, 80 * s // 10, 8 * s // 10, GOLD)
    cv.disc(x + 130 * s // 10, y + 50 * s // 10, 34 * s // 10, TEAL)
    cv.disc(x + 130 * s // 10, y + 50 * s // 10, 26 * s // 10, WHITE)
    cv.text(x + 130 * s // 10, y + 30 * s // 10, "%", 4 * s // 10, TEAL,
            align="center")


def draw_tree_fire(cv, x, y, s):
    """Burning tree + smoke."""
    cv.rect(x + 52 * s // 10, y + 60 * s // 10, 12 * s // 10, 44 * s // 10, BROWN)
    cv.tri(x + 8 * s // 10, y + 66 * s // 10, x + 58 * s // 10, y + 8 * s // 10,
           x + 108 * s // 10, y + 66 * s // 10, GREEN)
    draw_flame(cv, x + 118 * s // 10, y + 20 * s // 10, s)
    cv.disc(x + 150 * s // 10, y + 8 * s // 10, 12 * s // 10, GREY)
    cv.disc(x + 166 * s // 10, y + 22 * s // 10, 9 * s // 10, GREY)


ICONS = [draw_parliament, draw_flame, draw_coins, draw_bars,
         draw_tree_fire, draw_football]

PANELS = [
    ("NEW ZEALAND - POLITICS", "HUNG", "PARLIAMENT",
     "FINAL COUNT: 65-65. OPPORTUNITY'S 7 SEATS DECIDE WHO GOVERNS",
     draw_parliament),
    ("AUSTRALIA - ENERGY", "GAS KEPT", "AT HOME",
     "PARLIAMENT PASSES 20% GAS RESERVATION FOR LNG EXPORTERS, FROM 2028",
     draw_flame),
    ("JAPAN - MARKETS", "TOKYO PRICES", "JUMP 2.9%",
     "CORE INFLATION HITS A 16-MONTH HIGH AS ENERGY SUBSIDIES END",
     draw_coins),
    ("WORLD MARKETS - ECONOMY", "STOCKS BOUNCE", "BACK",
     "ASIA RALLIES AFTER THE TARIFF SELL-OFF: SHANGHAI +3.3%, SEOUL +4.3%",
     draw_bars),
    ("TASMANIA - DISASTER", "ISLAND FIRE", "RAGES ON",
     "15,000 HECTARES BURNED ON FLINDERS ISLAND; 8 STRUCTURES LOST",
     draw_tree_fire),
    ("SPORT - AUSTRALIA", "GRAND FINAL", "TONIGHT",
     "ROOS CHASE A FIRST AFLW THREE-PEAT V MELBOURNE AT IKON PARK",
     draw_football),
]


def draw_poster():
    cv = Canvas(SW, SH)
    cv.rect(0, 0, SW, SH, PAPER)

    # ---- masthead
    cv.rect(0, 0, SW, 340, NAVY)
    cv.text(SW // 2, 36, "THE WORLD IN ONE DAY", 5, GOLD, align="center")
    cv.text(SW // 2, 108, "FRIDAY 27 NOVEMBER 2026", 13, WHITE, align="center")
    cv.rect(120, 268, SW - 240, 6, RED)
    cv.text(SW // 2, 292, "SIX STORIES THAT DEFINED THE DAY", 4, (200, 210, 225),
            align="center")

    # ---- panels: 2 cols x 3 rows
    mx, my = 48, 372
    gap = 36
    pw = (SW - 2 * mx - gap) // 2
    ph = 468
    for i, (tag, h1, h2, sub, icon) in enumerate(PANELS):
        col, row = i % 2, i // 2
        px = mx + col * (pw + gap)
        py = my + row * (ph + gap)
        cv.rect(px, py, pw, ph, PANEL_BG)
        cv.rect(px, py, pw, ph, NAVY)  # border via inner white rect
        cv.rect(px + 4, py + 4, pw - 8, ph - 8, PANEL_BG)
        cv.rect(px, py, pw, 64, TAG_COLORS[i])
        cv.text(px + 28, py + 16, tag, 4, WHITE)
        # icon zone (left)
        ix, iy = px + 36, py + 108
        icon(cv, ix, iy, 10)
        # headline + sub (right of icon)
        tx = px + 300
        tw = pw - 300 - 36
        cv.text(tx, py + 108, h1, 7, INK)
        cv.text(tx, py + 108 + 62, h2, 7, TAG_COLORS[i])
        lines = cv.wrap(sub, 4, tw)
        for li, ln in enumerate(lines[:3]):
            cv.text(tx, py + 268 + li * 40, ln, 4, DARK)
        # dateline chip
        cv.rect(px + 28, py + ph - 56, 300, 36, (232, 228, 214))
        cv.text(px + 44, py + ph - 48, "REPORTED 27 NOV", 3, GREY)

    # ---- footer
    fy = my + 3 * ph + 2 * gap + 16
    cv.rect(0, fy, SW, SH - fy, NAVY)
    cv.text(48, fy + 22, "ALSO TODAY:  BLACK FRIDAY SALES BEGIN WORLDWIDE",
            4, WHITE)
    cv.text(48, fy + 82, "US MARKETS REOPEN - SHORT SESSION AFTER "
            "THANKSGIVING", 4, WHITE)

    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    big = draw_poster()
    img = downsample(big)
    path = os.path.join(out_dir, "entry.png")
    n = write_png(path, img)
    print("wrote", path, n, "bytes,", img.w, "x", img.h)


if __name__ == "__main__":
    main()
