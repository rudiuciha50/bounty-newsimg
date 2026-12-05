"""Entry for make.fun "Sum Up the News, 4 December 2026".

Writes one image to /output/entry.png: a flat poster that sums up the day.

The day's story: Jensen Huang spent more than eleven hours before a Senate
committee answering questions about Nvidia and AI, with Gaza's hospitals running
out of oxygen and an F-16 down in the Strait of Hormuz behind it. The judge is an AI
picture editor with no news feed, so the image has to carry the story by itself: a
hearing room, one enormous chip on the witness table, eleven hours counted as tick
marks, and a headline short enough to read at thumbnail size.

Everything is drawn with the standard library only: an RGB buffer, six shape
primitives and a 5x7 bitmap font, then a hand-written PNG encoder. No pillow, no
network, and byte-identical output on every run.
"""

import math
import struct
import zlib
from pathlib import Path

OUT = Path("/output/entry.png")
W = H = 1024
SS = 2  # supersample factor; the buffer is drawn large and boxed down

NAVY = (14, 22, 38)
DEEPER = (8, 12, 22)
BAND = (22, 32, 52)
CREAM = (243, 232, 214)
GOLD = (214, 166, 74)
WOOD = (92, 58, 40)
WOOD_LIGHT = (126, 84, 58)
WOOD_DARK = (74, 46, 32)
CHIP = (26, 28, 32)
CHIP_EDGE = (58, 62, 70)
CHIP_FACE = (16, 17, 20)
BLADE = (44, 48, 56)
SILVER = (176, 182, 190)
GRAY = (168, 180, 200)
FIGURE = (12, 16, 26)


class Canvas:
    """An RGB buffer with the primitives this poster needs."""

    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def rect(self, x0, y0, x1, y1, c):
        x0, x1 = sorted((int(x0), int(x1)))
        y0, y1 = sorted((int(y0), int(y1)))
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(self.w, x1), min(self.h, y1)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def disc(self, cx, cy, r, c):
        r = int(r)
        for dy in range(-r, r + 1):
            span = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - span, cy + dy, cx + span + 1, cy + dy + 1, c)

    def ring(self, cx, cy, r, width, c):
        inner = max(0, r - width)
        for dy in range(-int(r), int(r) + 1):
            outer_span = r * r - dy * dy
            if outer_span <= 0:
                continue
            o = int(outer_span ** 0.5)
            inner_span = inner * inner - dy * dy
            i = int(inner_span ** 0.5) if inner_span > 0 else 0
            if i:
                self.rect(cx - o, cy + dy, cx - i, cy + dy + 1, c)
                self.rect(cx + i + 1, cy + dy, cx + o + 1, cy + dy + 1, c)
            else:
                self.rect(cx - o, cy + dy, cx + o + 1, cy + dy + 1, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for a, b in zip(xs[0::2], xs[1::2]):
                self.rect(int(a), y, int(b) + 1, y + 1, c)

    def line(self, x0, y0, x1, y1, c, w=1):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) or 1
        for s in range(steps + 1):
            t = s / steps
            self.disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), w / 2, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for dy in range(-int(ry), int(ry) + 1):
            t = 1 - (dy * dy) / float(ry * ry)
            if t <= 0:
                continue
            span = int(rx * (t ** 0.5))
            self.rect(cx - span, cy + dy, cx + span + 1, cy + dy + 1, c)

    def down(self, f):
        """Box-downsample, which is what makes an edge look drawn rather than jagged."""
        out = Canvas(self.w // f, self.h // f, (0, 0, 0))
        n = f * f
        for y in range(out.h):
            for x in range(out.w):
                r = g = b = 0
                for dy in range(f):
                    base = ((y * f + dy) * self.w + x * f) * 3
                    for dx in range(f):
                        r += self.px[base + dx * 3]
                        g += self.px[base + dx * 3 + 1]
                        b += self.px[base + dx * 3 + 2]
                i = (y * out.w + x) * 3
                out.px[i] = r // n
                out.px[i + 1] = g // n
                out.px[i + 2] = b // n
        return out


# A 5x7 font, one string per glyph row, only the characters this poster sets.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "11110", "10001", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "11110", "10000", "10000", "10000", "11111"),
    "F": ("11111", "10000", "11110", "10000", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "11111", "10001", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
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
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000",) * 7,
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
}


def text_width(s, scale, track=1):
    return len(s) * (5 + track) * scale - track * scale


def draw_text(cv, s, x, y, scale, colour, track=1):
    """Plot a string in the 5x7 font, each cell scale pixels square."""
    cx = x
    for ch in s.upper():
        for row_i, row in enumerate(FONT.get(ch, FONT[" "])):
            for col_i, bit in enumerate(row):
                if bit == "1":
                    cv.rect(cx + col_i * scale, y + row_i * scale,
                            cx + (col_i + 1) * scale, y + (row_i + 1) * scale, colour)
        cx += (5 + track) * scale
    return cx


def center_text(cv, s, y, scale, colour, track=1):
    """Centre a line on the canvas, so no headline can run off an edge."""
    return draw_text(cv, s, (cv.w - text_width(s, scale, track)) // 2, y, scale, colour, track)


def stripes(cv, x0, x1, y, scale, colour):
    """Hatching, the way an engraver fills a shadow: cheap depth, no gradients."""
    step = scale * 3
    for x in range(int(x0), int(x1), step):
        cv.line(x, y, x + step, y + step * 2, colour, scale)


def scene() -> Canvas:
    cv = Canvas(W * SS, H * SS, NAVY)
    S = SS

    # The room. A dark back wall, a lit band, and a warm pool behind the witness.
    cv.rect(0, 0, W * S, 300 * S, DEEPER)
    cv.rect(0, 300 * S, W * S, 330 * S, BAND)
    cv.disc(512 * S, 470 * S, 300 * S, (22, 33, 54))
    cv.disc(512 * S, 470 * S, 250 * S, (27, 40, 64))

    # The committee: seven heads and shoulders in silhouette along the band, so
    # the room reads as a hearing even at thumbnail size.
    for i in range(7):
        hx = (86 + i * 142) * S
        cv.disc(hx, 336 * S, 30 * S, FIGURE)
        cv.poly([(hx - 46 * S, 420 * S), (hx + 46 * S, 420 * S),
                 (hx + 28 * S, 368 * S), (hx - 28 * S, 368 * S)], FIGURE)
        cv.rect(hx - 20 * S, 402 * S, hx + 20 * S, 416 * S, (24, 33, 50))

    # Eleven hours, counted as eleven ticks across the top.
    for k in range(11):
        cv.rect((420 + k * 50) * S, 92 * S, (444 + k * 50) * S, 108 * S, GOLD)

    # The headline block, the day, then the caption that names the story.
    center_text(cv, "ELEVEN HOURS", 130 * S, 11 * S, CREAM)
    center_text(cv, "SENATE V NVIDIA", 236 * S, 5 * S, GRAY)
    center_text(cv, "DECEMBER 4, 2026", 284 * S, 5 * S, GRAY)

    # A seal on the wall, low and left, clear of the headline.
    SEAL = (104, 470)
    cv.ring(SEAL[0] * S, SEAL[1] * S, 62 * S, 5 * S, GOLD)
    cv.ring(SEAL[0] * S, SEAL[1] * S, 42 * S, 3 * S, GOLD)
    for k in range(24):
        a = k * math.pi / 12
        cv.line((SEAL[0] + 48 * math.cos(a)) * S, (SEAL[1] + 48 * math.sin(a)) * S,
                (SEAL[0] + 57 * math.cos(a)) * S, (SEAL[1] + 57 * math.sin(a)) * S, GOLD, 3 * S)
    cv.disc(SEAL[0] * S, SEAL[1] * S, 11 * S, GOLD)

    # The table, in warm wood, with grain lines so it reads as furniture.
    cv.rect(0, 800 * S, W * S, H * S, WOOD)
    cv.rect(0, 800 * S, W * S, 810 * S, WOOD_LIGHT)
    cv.rect(0, 884 * S, W * S, 888 * S, WOOD_DARK)
    cv.rect(0, 950 * S, W * S, 953 * S, WOOD_DARK)

    # The chip: huge, upright on the table, two fans, gold teeth, a shadow under it.
    cx, cy = 512 * S, 600 * S
    cv.ellipse(cx, cy + 214 * S, 320 * S, 26 * S, (58, 36, 26))
    cv.poly([(cx - 300 * S, cy + 200 * S), (cx + 300 * S, cy + 200 * S),
             (cx + 260 * S, cy - 210 * S), (cx - 260 * S, cy - 210 * S)], CHIP)
    cv.poly([(cx - 300 * S, cy + 200 * S), (cx + 300 * S, cy + 200 * S),
             (cx + 300 * S, cy + 188 * S), (cx - 300 * S, cy + 188 * S)], CHIP_EDGE)
    cv.poly([(cx - 260 * S, cy - 200 * S), (cx - 250 * S, cy - 200 * S),
             (cx - 290 * S, cy + 196 * S), (cx - 300 * S, cy + 196 * S)], CHIP_EDGE)

    for fx in (cx - 140 * S, cx + 140 * S):
        fy = cy - 10 * S
        cv.disc(fx, fy, 96 * S, CHIP_FACE)
        cv.ring(fx, fy, 96 * S, 5 * S, CHIP_EDGE)
        for blade in range(7):
            a = blade * 2 * math.pi / 7
            cv.poly([(fx + 18 * S * math.cos(a), fy + 18 * S * math.sin(a)),
                     (fx + 80 * S * math.cos(a + 0.42), fy + 80 * S * math.sin(a + 0.42)),
                     (fx + 80 * S * math.cos(a + 0.75), fy + 80 * S * math.sin(a + 0.75)),
                     (fx + 18 * S * math.cos(a + 0.30), fy + 18 * S * math.sin(a + 0.30))],
                    BLADE)
        cv.disc(fx, fy, 22 * S, CHIP_EDGE)

    for k in range(26):
        cv.rect((cx - 250 * S) + k * 20 * S, cy + 188 * S,
                (cx - 238 * S) + k * 20 * S, cy + 212 * S, GOLD)

    draw_text(cv, "H100", cx - 40 * S, cy - 176 * S, 5 * S, SILVER)
    stripes(cv, cx - 258 * S, cx - 214 * S, cy - 190 * S, 3 * S, (40, 44, 52))

    # Two microphones leaning in, and the papers nobody reads.
    for mx, tilt in ((300 * S, -1), (724 * S, 1)):
        cv.line(mx, 782 * S, mx + tilt * 40 * S, 662 * S, SILVER, 5 * S)
        cv.disc(mx + tilt * 40 * S, 652 * S, 22 * S, (40, 44, 52))
        cv.ring(mx + tilt * 40 * S, 652 * S, 22 * S, 4 * S, SILVER)
    cv.poly([(60 * S, 806 * S), (250 * S, 806 * S), (238 * S, 830 * S), (72 * S, 830 * S)], CREAM)
    cv.poly([(790 * S, 808 * S), (960 * S, 808 * S), (972 * S, 828 * S), (802 * S, 828 * S)], CREAM)

    # The caption that makes the picture legible without any news feed at all.
    center_text(cv, "11 HOURS OF QUESTIONS", 944 * S, 6 * S, CREAM)
    center_text(cv, "ONE CHIP", 990 * S, 6 * S, GOLD)

    return cv


def write_png(path, cv):
    """A PNG of the buffer: signature, IHDR, one deflated IDAT, IEND."""
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return len(png)


def main() -> None:
    big = scene()
    final = big.down(SS)
    n = write_png(OUT, final)
    print("wrote %s, %d bytes, %dx%d" % (OUT, n, final.w, final.h))


if __name__ == "__main__":
    main()
