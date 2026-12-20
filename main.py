#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A deterministic, stdlib-only vector-style illustration rendered with a
small scanline rasterizer at 2x supersampling, then downsampled and
written as a PNG (struct + zlib). No external images, no Pillow.
"""

import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
SS = 2                      # supersampling factor for anti-aliasing
CW = W * SS
CH = H * SS

# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        row = bytes(bg) * w
        self.rows = [bytearray(row) for _ in range(h)]

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        self.rows[y][x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, int(x0), int(x1), color)

    def ellipse(self, cx, cy, rx, ry, color):
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(math.floor(cx - dx)), int(math.ceil(cx + dx)), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        y0 = int(math.floor(min(ys)))
        y1 = int(math.ceil(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if y_a == y_b:
                    continue
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    xs.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(math.floor(xs[i])), int(math.ceil(xs[i + 1])), color)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        self.circle(x0 + r, y0 + r, r, color)
        self.circle(x1 - r, y0 + r, r, color)
        self.circle(x0 + r, y1 - r, r, color)
        self.circle(x1 - r, y1 - r, r, color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.circle(x0, y0, width / 2.0, color)
        self.circle(x1, y1, width / 2.0, color)

    def polyline(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                            width, color)

    def ring(self, cx, cy, rx, ry, thickness, color):
        self.ellipse(cx, cy, rx, ry, color)
        # caller paints the hole colour afterwards if needed

    def downsample(self):
        """2x box downsample -> list of RGB bytearray rows at final size."""
        out = []
        for y in range(H):
            top = self.rows[y * SS]
            bot = self.rows[y * SS + 1]
            row = bytearray(W * 3)
            for x in range(W):
                i = x * 6
                o = x * 3
                row[o] = (top[i] + top[i + 3] + bot[i] + bot[i + 3]) >> 2
                row[o + 1] = (top[i + 1] + top[i + 4] + bot[i + 1] + bot[i + 4]) >> 2
                row[o + 2] = (top[i + 2] + top[i + 5] + bot[i + 2] + bot[i + 5]) >> 2
            out.append(row)
        return out


def write_png(path, rows, w, h):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- palette

WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 205, 160)
TILE_LINE = (232, 190, 145)
TABLE = (150, 96, 58)
TABLE_DARK = (124, 76, 44)
TABLE_EDGE = (104, 62, 36)
ORANGE = (245, 146, 52)
ORANGE_DARK = (214, 110, 34)
ORANGE_DEEP = (188, 88, 26)
CREAM = (255, 238, 214)
PINK = (244, 150, 150)
INK = (43, 30, 24)
WHITE = (255, 252, 246)
COFFEE = (74, 42, 24)
COFFEE_LIGHT = (112, 68, 38)
MUG_RED = (203, 47, 47)
MUG_DARK = (158, 32, 36)
MUG_LIGHT = (232, 92, 84)
BANNER = (43, 30, 24)
LEAF = (96, 160, 92)
POT = (178, 96, 64)


def S(v):
    """Scale a design coordinate (1024 space) to canvas space."""
    return v * SS


# ---------------------------------------------------------------- text

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, cx, cy, scale, color):
    char_w = 6 * scale
    total = char_w * len(text) - scale
    x = cx - total / 2.0
    y = cy - 7 * scale / 2.0
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for gy, line in enumerate(glyph):
            for gx, bit in enumerate(line):
                if bit == "1":
                    cv.rect(x + gx * scale, y + gy * scale,
                            x + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1,
                            color)
        x += char_w


# ---------------------------------------------------------------- scene

def draw():
    cv = Canvas(CW, CH, WALL_TOP)

    # --- kitchen wall: soft vertical gradient + tile grout lines
    for y in range(0, int(S(700))):
        t = y / S(700)
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        cv.span(y, 0, CW - 1, col)
    for gy in range(90, 700, 92):
        cv.rect(0, S(gy), CW, S(gy + 4), TILE_LINE)
    for gx in range(70, 1024, 138):
        cv.rect(S(gx), 0, S(gx + 4), S(700), TILE_LINE)

    # small shelf with a plant, upper right (kitchen cue, kept quiet)
    cv.rounded_rect(S(770), S(168), S(985), S(188), S(8), TABLE_DARK)
    cv.polygon([(S(845), S(168)), (S(905), S(168)), (S(895), S(112)),
                (S(855), S(112))], POT)
    for (lx, ly, lr) in [(848, 96, 30), (878, 74, 36), (908, 96, 30),
                         (862, 112, 26), (896, 112, 26)]:
        cv.circle(S(lx), S(ly), S(lr), LEAF)

    # hanging picture frame, upper left
    cv.rounded_rect(S(56), S(60), S(216), S(196), S(10), TABLE_DARK)
    cv.rect(S(74), S(78), S(198), S(178), (255, 246, 226))
    cv.circle(S(136), S(118), S(26), (250, 199, 92))          # little sun
    cv.polygon([(S(74), S(178)), (S(130), S(126)), (S(198), S(178))], LEAF)

    # --- table
    cv.rect(0, S(700), CW, CH, TABLE)
    cv.rect(0, S(700), CW, S(724), TABLE_EDGE)
    for gy in (792, 872, 952):
        cv.rect(0, S(gy), CW, S(gy + 5), TABLE_DARK)
    for (gx, gy) in [(120, 750), (330, 830), (90, 910), (520, 760), (960, 900)]:
        cv.ellipse(S(gx), S(gy), S(46), S(7), TABLE_DARK)

    # --- coffee spill: big glossy puddle, splashes, paw-print trail
    puddle = [(560, 852), (640, 806), (760, 792), (880, 812), (952, 856),
              (930, 902), (820, 926), (690, 920), (588, 896)]
    cv.polygon([(S(x), S(y)) for x, y in puddle], COFFEE)
    cv.ellipse(S(756), S(858), S(196), S(58), COFFEE)
    cv.ellipse(S(700), S(838), S(120), S(30), COFFEE_LIGHT)
    cv.ellipse(S(664), S(830), S(52), S(12), (146, 96, 58))
    for (dx, dy, dr) in [(548, 818, 13), (528, 862, 9), (972, 820, 12),
                         (986, 884, 8), (612, 936, 10), (902, 944, 9),
                         (500, 790, 7), (958, 770, 7)]:
        cv.circle(S(dx), S(dy), S(dr), COFFEE)
    # paw prints walking away from the puddle toward the cat
    for (px, py, ang) in [(520, 884, -0.4), (452, 908, 0.3), (384, 884, -0.4)]:
        cv.ellipse(S(px), S(py), S(20), S(15), COFFEE)
        for k in range(4):
            a = ang + (k - 1.5) * 0.55
            cv.circle(S(px + 30 * math.sin(a)), S(py - 24 * math.cos(a)),
                      S(8), COFFEE)

    # --- tail curling around the left side, tip twitching up
    tail = [(300, 830), (196, 842), (128, 792), (122, 700), (168, 632)]
    cv.polyline([(S(x), S(y)) for x, y in tail], S(58), ORANGE)
    for (tx, ty) in [(150, 760), (132, 700)]:
        cv.circle(S(tx), S(ty), S(30), ORANGE_DARK)
    cv.circle(S(168), S(632), S(30), ORANGE)
    cv.circle(S(168), S(626), S(20), CREAM)

    # --- body: big round sitting cat, stiff and upright
    cv.ellipse(S(424), S(668), S(272), S(252), ORANGE)
    cv.ellipse(S(424), S(712), S(168), S(182), CREAM)          # belly
    # side stripes on the body
    for (sx, sy, ex, ey) in [(196, 620, 262, 644), (190, 700, 258, 716),
                             (652, 620, 586, 644), (658, 700, 590, 716)]:
        cv.thick_line(S(sx), S(sy), S(ex), S(ey), S(20), ORANGE_DARK)
    # haunches + front paws planted on the table
    cv.ellipse(S(238), S(856), S(104), S(64), ORANGE)
    cv.ellipse(S(612), S(856), S(104), S(64), ORANGE)
    cv.ellipse(S(330), S(902), S(74), S(34), ORANGE)
    cv.ellipse(S(520), S(902), S(74), S(34), ORANGE)
    for px in (330, 520):
        for off in (-26, 0, 26):
            cv.thick_line(S(px + off), S(884), S(px + off), S(912), S(7),
                          ORANGE_DEEP)
    # coffee stain on the left front paw: the smoking gun
    cv.ellipse(S(520), S(896), S(40), S(20), COFFEE)
    cv.circle(S(552), S(884), S(10), COFFEE)

    # --- ears flattened back and out sideways (guilty), before the head
    cv.polygon([(S(252), S(252)), (S(96), S(262)), (S(188), S(410))], ORANGE)
    cv.polygon([(S(596), S(252)), (S(752), S(262)), (S(660), S(410))], ORANGE)
    cv.polygon([(S(240), S(278)), (S(148), S(286)), (S(202), S(374))], PINK)
    cv.polygon([(S(608), S(278)), (S(700), S(286)), (S(646), S(374))], PINK)

    # --- head: huge, facing the viewer
    cv.ellipse(S(424), S(384), S(262), S(238), ORANGE)
    cv.ellipse(S(424), S(478), S(150), S(104), CREAM)          # muzzle patch
    # forehead stripes
    for (sx, ex) in [(356, 348), (424, 424), (492, 500)]:
        cv.thick_line(S(sx), S(176), S(ex), S(238), S(22), ORANGE_DARK)
    # cheek stripes
    for (sx, sy, ex, ey) in [(196, 420, 268, 438), (652, 420, 580, 438)]:
        cv.thick_line(S(sx), S(sy), S(ex), S(ey), S(18), ORANGE_DARK)

    # --- eyes: wide, pupils sliding hard sideways toward the mug
    for ex in (322, 526):
        cv.ellipse(S(ex), S(372), S(66), S(76), WHITE)
        cv.ellipse(S(ex), S(372), S(66), S(76), WHITE)
    for ex in (322, 526):
        # iris + pupil pushed to the right edge of each eye (side-eye)
        cv.circle(S(ex + 34), S(378), S(30), (94, 158, 92))
        cv.circle(S(ex + 40), S(378), S(17), INK)
        cv.circle(S(ex + 48), S(366), S(7), WHITE)
    # raised, worried brows: inner ends lifted high (guilty, not angry)
    cv.thick_line(S(254), S(292), S(374), S(256), S(16), ORANGE_DEEP)
    cv.thick_line(S(594), S(292), S(474), S(256), S(16), ORANGE_DEEP)

    # --- nose + tiny frozen "o" mouth
    cv.polygon([(S(398), S(472)), (S(450), S(472)), (S(424), S(498))], PINK)
    cv.ellipse(S(424), S(540), S(26), S(32), INK)
    cv.ellipse(S(424), S(552), S(14), S(16), (146, 62, 62))
    # tense whiskers, splayed stiff
    for (sx, sy, ex, ey) in [(300, 486, 150, 452), (302, 512, 146, 514),
                             (306, 538, 168, 574), (548, 486, 698, 452),
                             (546, 512, 702, 514), (542, 538, 680, 574)]:
        cv.thick_line(S(sx), S(sy), S(ex), S(ey), S(7), (120, 84, 60))

    # --- raised paw, frozen mid-air right where the mug used to be
    cv.thick_line(S(612), S(640), S(756), S(540), S(92), ORANGE)
    cv.circle(S(776), S(524), S(58), ORANGE)
    cv.ellipse(S(776), S(538), S(34), S(28), PINK)             # paw pad
    for off in (-38, 0, 38):
        cv.circle(S(776 + off), S(486), S(16), PINK)           # toe beans
    # a coffee drip falling from the guilty paw
    cv.circle(S(796), S(606), S(11), COFFEE)
    cv.polygon([(S(788), S(600)), (S(804), S(600)), (S(796), S(576))], COFFEE)
    cv.circle(S(748), S(648), S(8), COFFEE)

    # --- the mug: knocked on its side, mouth toward the puddle
    # handle loop sticking up on the right
    cv.ellipse(S(938), S(716), S(52), S(66), MUG_RED)
    cv.ellipse(S(938), S(716), S(28), S(42), WALL_BOT)
    # body lying horizontally
    cv.rounded_rect(S(726), S(648), S(946), S(796), S(34), MUG_RED)
    cv.rect(S(726), S(648), S(946), S(682), MUG_LIGHT)         # top sheen band
    cv.rounded_rect(S(726), S(648), S(946), S(796), S(34), MUG_RED)
    cv.ellipse(S(836), S(700), S(96), S(26), MUG_LIGHT)
    # white stripe + heart-ish dot pattern so it reads as a mug
    cv.rect(S(806), S(648), S(838), S(796), WHITE)
    cv.circle(S(884), S(722), S(20), WHITE)
    # open mouth of the mug facing left, dark coffee inside
    cv.ellipse(S(730), S(722), S(40), S(74), CREAM)
    cv.ellipse(S(730), S(722), S(28), S(60), COFFEE)
    cv.ellipse(S(724), S(700), S(14), S(26), COFFEE_LIGHT)
    # last coffee streaming out of the mouth into the puddle
    cv.polygon([(S(706), S(748)), (S(736), S(764)), (S(724), S(828)),
                (S(688), S(824))], COFFEE)
    cv.circle(S(706), S(838), S(16), COFFEE)

    # short motion ticks floating clear of the paw: it *just* happened
    for (sx, sy, ex, ey) in [(664, 424, 694, 452), (776, 398, 776, 436),
                             (888, 424, 858, 452)]:
        cv.thick_line(S(sx), S(sy), S(ex), S(ey), S(10), ORANGE_DEEP)

    # --- caption banner
    cv.rect(0, S(944), CW, CH, BANNER)
    draw_text(cv, "IT WAS LIKE THAT WHEN I GOT HERE.",
              S(512), S(984), S(5), WHITE)

    return cv.downsample()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "ENTRY_OUT", "/output/entry.png")
    rows = draw()
    write_png(out, rows, W, H)


if __name__ == "__main__":
    main()
