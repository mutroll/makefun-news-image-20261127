#!/usr/bin/env python3
"""Poster: the world in one day - Friday 27 November 2026.

Draws a newspaper-style poster (1024x1024 PNG) with a giant date
masthead, six news panels and an also-today footer. Pure Python 3
standard library, no network, fully deterministic: two runs write
byte-identical files. Rendered supersampled at 2048 and downsampled
to 1024 so text stays legible at ~300 px.
"""
import os
import struct
import zlib

SS = 2                      # supersample factor
W, H = 1024, 1024           # final size
SW, SH = W * SS, H * SS     # render size

PAPER = (247, 243, 234)
INK = (15, 42, 74)
DARK = (12, 32, 56)
GOLD = (198, 150, 44)
WHITE = (255, 255, 255)
GREY = (96, 102, 110)
EDGE = (206, 200, 188)

# ---------------------------------------------------------------- font
# Hand-drawn 5x7 bitmap glyphs (one string per row, '1' = filled).
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
}


def text_width(s, scale):
    """Pixel width of s at the given glyph scale (6 px per char cell)."""
    return len(s) * 6 * scale - scale


def wrap_text(s, scale, max_w):
    """Greedy word wrap; returns a list of lines fitting max_w pixels."""
    lines, cur = [], ""
    for word in s.split(" "):
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)
        self.fill(0, 0, w, h, bg)

    def _set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i], self.buf[i + 1], self.buf[i + 2] = c

    def fill(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            base = yy * self.w * 3
            for xx in range(x0, x1):
                i = base + xx * 3
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = c

    def rect(self, x, y, w, h, c):
        self.fill(x, y, w, h, c)

    def circle(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.fill(cx - dx, cy + dy, 2 * dx + 1, 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for dy in range(-ry, ry + 1):
            dx = int(rx * (1 - (dy / ry) ** 2) ** 0.5)
            self.fill(cx - dx, cy + dy, 2 * dx + 1, 1, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = x1 - x0, y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        r = max(1, t // 2)
        for s in range(steps + 1):
            x = x0 + dx * s // steps
            y = y0 + dy * s // steps
            self.circle(x, y, r, c)

    def triangle(self, p0, p1, p2, c):
        # Filled triangle via scanline over its bounding box.
        xs = [p0[0], p1[0], p2[0]]
        ys = [p0[1], p1[1], p2[1]]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        (ax, ay), (bx, by), (cx, cy) = p0, p1, p2
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if den == 0:
            return
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                w0 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
                w1 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
                w2 = 1 - w0 - w1
                if w0 >= 0 and w1 >= 0 and w2 >= 0:
                    self._set(x, y, c)

    def text(self, x, y, s, scale, c, align="left"):
        s = s.upper()
        if align == "center":
            x -= text_width(s, scale) // 2
        cx = x
        for ch in s:
            rows = FONT.get(ch, FONT["?"])
            for ry, row in enumerate(rows):
                for rx, bit in enumerate(row):
                    if bit == "1":
                        self.fill(cx + rx * scale, y + ry * scale,
                                  scale, scale, c)
            cx += 6 * scale
        return cx

    def downsample(self):
        """Average each 2x2 block -> final 1024x1024 RGB bytes."""
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    for dx in range(SS):
                        i = ((y * SS + dy) * SW + x * SS + dx) * 3
                        r += self.buf[i]
                        g += self.buf[i + 1]
                        b += self.buf[i + 2]
                o = (y * W + x) * 3
                out[o], out[o + 1], out[o + 2] = r // 4, g // 4, b // 4
        return bytes(out)


def png_bytes(rgb, w, h):
    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ---------------------------------------------------------------- scenes
# Each scene draws its picture inside (x, y, w, h) on the canvas.
def scene_nz(cv, x, y, w, h):
    cv.fill(x, y, w, h, (228, 238, 238))
    cx, top = x + w // 2, y + 58
    # Balance scale: pole, beam, two hanging pans, 65 on each side.
    cv.rect(cx - 7, top, 14, 190, INK)
    cv.line(x + 70, top + 6, x + w - 70, top + 6, INK, 10)
    cv.circle(cx, top + 6, 16, GOLD)
    for side, col in ((-1, (11, 93, 107)), (1, (150, 40, 32))):
        px = cx + side * (w // 2 - 90)
        cv.line(px, top + 6, px, top + 96, INK, 6)
        cv.triangle((px - 95, top + 96), (px + 95, top + 96),
                    (px, top + 158), col)
        cv.ellipse(px, top + 158, 96, 16, col)
        cv.text(px, top + 196, "65", 9, col, align="center")
    cv.text(cx, top + 196, "=", 9, INK, align="center")


def scene_gas(cv, x, y, w, h):
    cv.fill(x, y, w, h, (250, 240, 214))
    cx = x + w // 2
    # Flame: layered triangles above a gas pipeline.
    cv.triangle((cx - 120, y + 250), (cx + 120, y + 250), (cx, y + 60),
                (214, 90, 20))
    cv.triangle((cx - 80, y + 250), (cx + 80, y + 250), (cx, y + 110),
                (240, 160, 30))
    cv.triangle((cx - 40, y + 250), (cx + 40, y + 250), (cx, y + 160),
                (250, 220, 90))
    # Pipeline with a valve wheel.
    cv.rect(x + 30, y + 268, w - 60, 34, (70, 76, 84))
    cv.rect(x + 30, y + 268, w - 60, 8, (110, 116, 124))
    vx = x + w - 120
    cv.circle(vx, y + 316, 34, (150, 40, 32))
    cv.circle(vx, y + 316, 22, (250, 240, 214))
    cv.line(vx - 30, y + 316, vx + 30, y + 316, (150, 40, 32), 8)
    cv.line(vx, y + 286, vx, y + 346, (150, 40, 32), 8)


def scene_tokyo(cv, x, y, w, h):
    cv.fill(x, y, w, h, (250, 232, 230))
    base = y + 300
    bars = [("OCT 2.6", 150, (90, 96, 104)), ("NOV 2.9", 175, (176, 58, 48)),
            ("FCST 3.0", 185, (90, 96, 104))]
    bw, gap = 110, 62
    bx = x + 90
    tops = []
    for label, bh, col in bars:
        cv.rect(bx, base - bh, bw, bh, col)
        cv.text(bx + bw // 2, base + 16, label, 3, INK, align="center")
        tops.append((bx + bw // 2, base - bh))
        bx += bw + gap
    # Rising arrow across the bar tops.
    cv.line(tops[0][0], tops[0][1] - 18, tops[2][0], tops[2][1] - 18,
            (176, 58, 48), 10)
    cv.triangle((tops[2][0], tops[2][1] - 44),
                (tops[2][0] - 26, tops[2][1] - 8),
                (tops[2][0] + 4, tops[2][1] - 2), (176, 58, 48))
    cv.line(x + 40, base, x + w - 40, base, INK, 6)


def scene_fire(cv, x, y, w, h):
    cv.fill(x, y, w, h, (253, 235, 222))
    # Sun, island hill, flames and smoke.
    cv.circle(x + 110, y + 70, 44, (240, 180, 60))
    cv.ellipse(x + w // 2, y + 300, 300, 60, (46, 110, 62))
    cx = x + w // 2
    for dx, s in ((-150, 1.0), (0, 1.25), (150, 0.9)):
        fx = cx + dx
        fh = int(150 * s)
        cv.triangle((fx - 62, y + 320), (fx + 62, y + 320),
                    (fx, y + 320 - fh), (214, 90, 20))
        cv.triangle((fx - 36, y + 320), (fx + 36, y + 320),
                    (fx, y + 320 - int(fh * 0.6)), (240, 170, 40))
    for sx, sy, r in ((x + 470, y + 90, 34), (x + 510, y + 130, 26),
                      (x + 440, y + 140, 24)):
        cv.circle(sx, sy, r, (150, 150, 148))
        cv.circle(sx + 18, sy + 12, r - 8, (170, 170, 168))


def scene_blackfriday(cv, x, y, w, h):
    cv.fill(x, y, w, h, (238, 232, 248))
    cx = x + w // 2
    # Shopping bag with a big % and a price tag.
    cv.triangle((cx - 130, y + 110), (cx + 130, y + 110), (cx - 150, y + 320),
                (91, 44, 111))
    cv.triangle((cx - 130, y + 110), (cx + 130, y + 110), (cx + 150, y + 320),
                (91, 44, 111))
    cv.rect(cx - 150, y + 110, 300, 210, (91, 44, 111))
    cv.line(cx - 70, y + 116, cx - 70, y + 60, (60, 28, 74), 12)
    cv.line(cx + 70, y + 116, cx + 70, y + 60, (60, 28, 74), 12)
    cv.line(cx - 70, y + 60, cx + 70, y + 60, (60, 28, 74), 12)
    cv.text(cx, y + 150, "%", 16, WHITE, align="center")
    tx, ty = x + w - 190, y + 40
    cv.rect(tx, ty, 130, 62, GOLD)
    cv.triangle((tx, ty), (tx, ty + 62), (tx - 34, ty + 31), GOLD)
    cv.circle(tx + 22, ty + 31, 10, (238, 232, 248))
    cv.text(tx + 66, ty + 12, "SALE", 4, WHITE, align="center")


def scene_aflw(cv, x, y, w, h):
    cv.fill(x, y, w, h, (232, 243, 234))
    # Goal posts and a football on a green strip.
    cv.rect(x, y + 280, w, 86, (46, 110, 62))
    cv.rect(x + 120, y + 70, 16, 220, WHITE)
    cv.rect(x + w - 136, y + 70, 16, 220, WHITE)
    cv.rect(x + 120, y + 70, w - 240, 14, WHITE)
    cx, cy = x + w // 2, y + 210
    cv.ellipse(cx, cy, 150, 92, (122, 72, 32))
    cv.ellipse(cx, cy, 138, 82, (146, 90, 42))
    cv.line(cx - 80, cy, cx + 80, cy, WHITE, 8)
    for dx in (-56, -28, 0, 28, 56):
        cv.line(cx + dx, cy - 14, cx + dx, cy + 14, WHITE, 6)
    cv.text(cx, y + 296, "3-PEAT?", 5, WHITE, align="center")


# ---------------------------------------------------------------- panels
PANELS = [
    dict(kicker="NEW ZEALAND / POLITICS", accent=(11, 93, 107),
         head="ELECTION ENDS IN DEADLOCK",
         sub=("Final count: Luxon's coalition 65 seats, one short. "
              "Opportunity's 7 MPs decide the next government."),
         scene=scene_nz),
    dict(kicker="AUSTRALIA / ECONOMY", accent=(138, 90, 0),
         head="GAS LAW PASSES PARLIAMENT",
         sub=("Parliament passes the gas law: LNG exporters must reserve "
              "20% of output for the home market from 2028."),
         scene=scene_gas),
    dict(kicker="JAPAN / MARKETS", accent=(176, 58, 48),
         head="TOKYO INFLATION 2.9%",
         sub=("Core prices rise 2.9% in November, just under forecast. "
              "A December rate hike stays on the table."),
         scene=scene_tokyo),
    dict(kicker="AUSTRALIA / DISASTER", accent=(196, 82, 12),
         head="ISLAND FIRE STILL RAGING",
         sub=("Flinders Island blaze burns 15,000 ha and homes. The summer "
              "outlook warns of a dangerous fire season."),
         scene=scene_fire),
    dict(kicker="BLACK FRIDAY / SHOPPING", accent=(91, 44, 111),
         head="SALES OPEN TODAY",
         sub=("Sales open today. Australians are set to spend $1.25m a "
              "minute in the Black Friday rush."),
         scene=scene_blackfriday),
    dict(kicker="SPORT / AFLW", accent=(30, 132, 73),
         head="GRAND FINAL TONIGHT",
         sub=("North Melbourne chase a three-peat against Melbourne in "
              "tonight's AFLW decider."),
         scene=scene_aflw),
]

FOOTER = ("AUSTRALIA NAMES JAMIE ISBISTER ITS NEW ENVOY TO "
          "PAPUA NEW GUINEA. VICTORIA'S ELECTION CAMPAIGN ENDS TODAY, "
          "WITH POLLS OPEN TOMORROW.")


def draw_panel(cv, px, py, pw, ph, panel):
    cv.fill(px, py, pw, ph, WHITE)
    cv.rect(px, py, pw, 3, EDGE)
    cv.rect(px, py + ph - 3, pw, 3, EDGE)
    cv.rect(px, py, 3, ph, EDGE)
    cv.rect(px + pw - 3, py, 3, ph, EDGE)
    # Kicker strip.
    cv.fill(px, py, pw, 64, panel["accent"])
    cv.text(px + 28, py + 18, panel["kicker"], 4, WHITE)
    # Picture.
    panel["scene"](cv, px, py + 64, pw, 366)
    # Headline, wrapped to at most two lines.
    inner = pw - 56
    lines = wrap_text(panel["head"], 6, inner)[:2]
    hy = py + 448
    for line in lines:
        cv.text(px + 28, hy, line, 6, INK)
        hy += 52
    # Sub text.
    sub_lines = wrap_text(panel["sub"], 4, inner)[:5]
    sy = py + 566
    for line in sub_lines:
        cv.text(px + 28, sy, line, 4, GREY)
        sy += 33


def build():
    cv = Canvas(SW, SH, PAPER)
    # Masthead.
    cv.fill(0, 0, SW, 280, INK)
    title = "FRIDAY 27 NOVEMBER 2026"
    cv.text(SW // 2, 44, title, 12, WHITE, align="center")
    cv.fill(SW // 2 - text_width(title, 12) // 2, 146,
            text_width(title, 12), 6, GOLD)
    cv.text(SW // 2, 168, "THE WORLD IN ONE DAY", 5, GOLD, align="center")
    cv.text(SW // 2, 222, "SIX STORIES FROM AROUND THE WORLD", 4, WHITE,
            align="center")
    # Panel grid: 3 x 2.
    margin, gap = 36, 28
    pw = (SW - 2 * margin - 2 * gap) // 3
    ph = (1840 - 304 - gap) // 2
    for i, panel in enumerate(PANELS):
        px = margin + (i % 3) * (pw + gap)
        py = 304 + (i // 3) * (ph + gap)
        draw_panel(cv, px, py, pw, ph, panel)
    # Footer.
    cv.fill(0, 1868, SW, SH - 1868, DARK)
    cv.text(48, 1896, "ALSO TODAY", 5, GOLD)
    flines = wrap_text(FOOTER, 4, SW - 96)
    fy = 1944
    for line in flines:
        cv.text(48, fy, line, 4, WHITE)
        fy += 34
    return png_bytes(cv.downsample(), W, H)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = build()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()
