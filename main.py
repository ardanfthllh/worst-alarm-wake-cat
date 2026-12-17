#!/usr/bin/env python3
"""Guard: render stays a valid PNG within 1024x1024 and 1 MiB.

The cat has promoted the alarm clock to pillow.

A tiny red alarm clock is trapped under a huge orange cat's cheek.
It is still ringing, blowing a trumpet at the cat, kicking, sweating
and shoving at the cat's cheek, while the cat dreams happily of fish.
No captions and no lettering are drawn anywhere in the picture.

Pure standard library: the scene is rasterised by hand at twice the
final size, box-downsampled for smooth edges, and encoded as a PNG.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

# Palette: warm dawn room, teal accents, one very orange cat.
CREAM = (255, 243, 214)
PEACH = (255, 205, 158)
WALL_TOP = (255, 226, 183)
WALL_BOTTOM = (255, 201, 154)
FLOOR = (94, 164, 155)
FLOOR_DARK = (63, 128, 122)
RUG = (238, 111, 92)
RUG_INNER = (250, 164, 126)
CAT = (244, 139, 43)
CAT_LIGHT = (255, 176, 84)
CAT_DARK = (201, 93, 25)
CAT_CREAM = (255, 226, 183)
PINK = (244, 114, 140)
INK = (58, 43, 48)
RED = (218, 55, 62)
RED_DARK = (158, 35, 48)
GOLD = (250, 190, 61)
GOLD_DARK = (205, 137, 31)
TEAL = (35, 125, 135)
WHITE = (255, 252, 244)
BLUE = (91, 174, 214)
PURPLE = (126, 96, 176)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x1, x2, colour):
        if y < 0 or y >= H:
            return
        x1 = max(0, int(x1))
        x2 = min(W - 1, int(x2))
        if x2 < x1:
            return
        start = (y * W + x1) * 3
        self.px[start:start + (x2 - x1 + 1) * 3] = bytes(colour) * (x2 - x1 + 1)

    def rect(self, x, y, w, h, colour):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(max(0.0, 1.0 - t * t))
            self.span(yy, cx - half, cx + half, colour)

    def rotated_ellipse(self, cx, cy, rx, ry, degrees, colour):
        a = math.radians(degrees)
        ca, sa = math.cos(a), math.sin(a)
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        extent = math.sqrt(rx * rx + ry * ry)
        # For each scanline solve ((x')/rx)^2 + ((y')/ry)^2 = 1 for x.
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        for yy in range(int(cy - extent), int(cy + extent) + 1):
            dy = yy - cy
            B = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            C = dy * dy * ((sa / rx) ** 2 + (ca / ry) ** 2) - 1.0
            disc = B * B - 4.0 * A * C
            if disc < 0:
                continue
            root = math.sqrt(disc)
            self.span(yy, cx + (-B - root) / (2 * A),
                      cx + (-B + root) / (2 * A), colour)

    def polygon(self, points, colour):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            hits = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    hits.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(yy, hits[i], hits[i + 1], colour)

    def line(self, x1, y1, x2, y2, width, colour):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                          width / 2, width / 2, colour)

    def curve(self, points, width, colour):
        for a, b in zip(points, points[1:]):
            self.line(a[0], a[1], b[0], b[1], width, colour)

    def arc(self, cx, cy, rx, ry, start, end, width, colour):
        steps = max(8, int(abs(end - start) * 1.2))
        prev = None
        for i in range(steps + 1):
            a = math.radians(start + (end - start) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, colour)
            prev = p

    def ring(self, cx, cy, rx, ry, width, colour):
        self.arc(cx, cy, rx, ry, 0, 360, width, colour)


def background(c):
    for y in range(H):
        t = y / H
        colour = tuple(int(WALL_TOP[i] + (WALL_BOTTOM[i] - WALL_TOP[i]) * t)
                       for i in range(3))
        c.span(y, 0, W - 1, colour)
    # Dawn window, top left, kept deliberately simple.
    for i in range(12):
        a = math.radians(i * 30 + 12)
        c.line(150 + 128 * math.cos(a), 150 + 128 * math.sin(a),
               150 + 162 * math.cos(a), 150 + 162 * math.sin(a), 13, GOLD)
    c.ellipse(150, 150, 112, 112, GOLD)
    c.ellipse(150, 150, 90, 90, (255, 232, 151))
    c.rect(0, 742, SIZE, 282, FLOOR)
    c.rect(0, 742, SIZE, 16, FLOOR_DARK)
    c.ellipse(520, 858, 470, 128, RUG)
    c.ellipse(520, 858, 392, 96, RUG_INNER)
    c.ellipse(520, 858, 300, 66, (252, 196, 151))


def failed_tools(c):
    # A tipped bucket: the splash plan has already failed.
    c.polygon([(92, 820), (178, 820), (162, 902), (108, 902)], TEAL)
    c.polygon([(92, 820), (178, 820), (172, 850), (98, 850)], (55, 156, 166))
    c.arc(135, 822, 48, 34, 180, 360, 9, INK)
    for x, y, r in [(196, 884, 13), (228, 902, 9), (176, 918, 8), (252, 884, 6)]:
        c.ellipse(x, y, r, r * 0.62, BLUE)
    # A snapped drumstick and a tiny drum nobody is listening to.
    c.ellipse(884, 900, 62, 34, PURPLE)
    c.ellipse(884, 882, 62, 24, WHITE)
    c.line(806, 930, 884, 876, 10, GOLD_DARK)
    c.ellipse(892, 870, 14, 14, GOLD)
    c.line(946, 938, 902, 884, 10, GOLD_DARK)
    c.line(902, 884, 930, 866, 10, GOLD_DARK)


def cat_body(c):
    # Tail curling round the back, striped and completely relaxed.
    c.curve([(884, 700), (962, 660), (972, 566), (916, 506), (862, 528)],
            58, CAT)
    c.curve([(946, 604), (966, 566), (952, 530)], 58, CAT_DARK)
    c.curve([(916, 506), (886, 512), (862, 528)], 58, CAT_LIGHT)
    # Enormous body sprawled to the right.
    c.rotated_ellipse(742, 654, 300, 198, -7, CAT)
    c.rotated_ellipse(724, 706, 218, 128, -7, CAT_LIGHT)
    c.rotated_ellipse(690, 726, 150, 86, -5, CAT_CREAM)
    # Back stripes.
    for x, y, a in [(742, 500, 18), (820, 522, 24), (884, 574, 30),
                    (668, 492, 8)]:
        c.arc(x, y, 58, 86, 205 + a, 292 + a, 17, CAT_DARK)
    # Hind paw kicked out in total comfort, pink pads up.
    c.rotated_ellipse(842, 826, 112, 54, -14, CAT)
    c.ellipse(918, 806, 34, 28, PINK)
    for dx, dy in [(-38, -22), (-8, -34), (24, -30), (46, -8)]:
        c.ellipse(918 + dx, 806 + dy, 13, 16, PINK)
    # Front leg draped forward over where the clock is trapped.
    c.curve([(610, 724), (520, 776), (448, 792)], 72, CAT)
    c.ellipse(438, 792, 58, 42, CAT_LIGHT)
    for dx in (-28, 0, 28):
        c.arc(438 + dx, 792, 13, 20, 20, 160, 6, CAT_DARK)


def alarm_clock(c):
    # Kicking legs first, so the body overlaps their tops.
    c.line(292, 760, 238, 826, 22, INK)
    c.line(238, 826, 196, 818, 22, INK)
    c.ellipse(188, 816, 30, 18, RED_DARK)
    c.line(386, 768, 440, 830, 22, INK)
    c.line(440, 830, 486, 812, 22, INK)
    c.ellipse(496, 808, 30, 18, RED_DARK)
    # Motion marks around the kicking feet.
    for x, y in [(150, 780), (168, 848), (516, 770), (528, 842)]:
        c.line(x - 22, y, x + 22, y - 10, 8, TEAL)

    # Squashed bells: one is being used as part of the pillow.
    c.rotated_ellipse(238, 516, 76, 42, -32, GOLD)
    c.rotated_ellipse(452, 500, 82, 38, 24, GOLD)
    c.line(252, 548, 292, 592, 18, GOLD_DARK)
    c.line(436, 532, 398, 580, 18, GOLD_DARK)
    c.ellipse(344, 486, 22, 22, RED_DARK)
    c.line(344, 486, 344, 530, 14, GOLD_DARK)

    # Round red body and cream face (dots only, never numerals).
    c.ellipse(344, 656, 168, 168, RED)
    c.ellipse(344, 656, 146, 146, RED_DARK)
    c.ellipse(344, 656, 134, 134, CREAM)
    for i in range(12):
        a = math.radians(i * 30)
        r = 112
        c.ellipse(344 + r * math.cos(a), 656 + r * math.sin(a),
                  8 if i % 3 else 11, 8 if i % 3 else 11, TEAL)
    # Hands pointing at a time the cat is ignoring.
    c.line(344, 656, 344, 566, 13, INK)
    c.line(344, 656, 424, 700, 13, INK)
    c.ellipse(344, 656, 17, 17, RED)

    # Bulging eyes above the hands, looking up at the cat in horror.
    for x in (292, 392):
        c.ellipse(x, 596, 34, 40, WHITE)
        c.ellipse(x + 8, 580, 13, 16, INK)
        c.ellipse(x + 12, 574, 5, 6, WHITE)
    c.arc(292, 548, 38, 24, 205, 330, 9, INK)
    c.arc(392, 548, 38, 24, 210, 335, 9, INK)
    # Open screaming mouth.
    c.ellipse(344, 742, 42, 52, INK)
    c.ellipse(344, 766, 28, 24, PINK)
    c.rect(316, 700, 56, 18, WHITE)

    # Sweat flying off in every direction.
    for x, y, s in [(176, 586, 17), (150, 664, 13), (512, 606, 15),
                    (206, 486, 12), (486, 478, 11)]:
        c.polygon([(x, y - s * 1.7), (x - s, y + s), (x + s, y + s)], BLUE)
        c.ellipse(x, y + s * 0.55, s, s * 0.85, BLUE)


def clock_arms_and_trumpet(c):
    # Left arm raised high, blowing a trumpet straight at the cat.
    c.curve([(214, 646), (140, 600), (116, 512)], 24, INK)
    c.ellipse(116, 508, 20, 20, WHITE)
    c.line(116, 508, 238, 452, 28, GOLD)
    c.polygon([(226, 408), (338, 364), (338, 528), (226, 492)], GOLD)
    c.ellipse(338, 446, 25, 82, GOLD_DARK)
    c.ellipse(338, 446, 15, 63, (146, 90, 20))
    for x, y in [(150, 492), (182, 478), (214, 464)]:
        c.line(x, y, x + 12, y - 36, 13, GOLD_DARK)
        c.ellipse(x + 14, y - 42, 13, 10, GOLD)
    # Sound arcs travelling from the bell and dying on the cat's cheek.
    for r, col in [(46, RED), (80, GOLD_DARK), (114, TEAL)]:
        c.arc(352, 446, r, r * 0.85, -56, 56, 11, col)

    # Right arm shoving at the cat's cheek with all its might.
    # The cheek does not move. The arm is losing.
    c.curve([(472, 680), (522, 652), (552, 622)], 22, INK)
    c.ellipse(560, 614, 24, 30, WHITE)
    for dx, dy in [(-6, -38), (12, -34), (26, -20), (30, 0)]:
        c.line(560, 614, 560 + dx, 614 + dy, 11, WHITE)
    for x, y in [(512, 596), (500, 640), (520, 684)]:
        c.line(x - 26, y, x + 4, y - 6, 8, RED)


def cat_head(c):
    # Ears, one folded flat by sleep.
    c.polygon([(486, 442), (512, 318), (596, 402)], CAT)
    c.polygon([(508, 420), (522, 352), (568, 402)], PINK)
    c.polygon([(742, 386), (850, 330), (838, 462)], CAT)
    c.polygon([(760, 398), (822, 366), (816, 438)], PINK)
    # Big head resting down-left, cheek squashing the clock.
    c.rotated_ellipse(642, 548, 224, 184, -10, CAT)
    c.rotated_ellipse(610, 612, 154, 104, -8, CAT_LIGHT)
    c.rotated_ellipse(584, 640, 96, 62, -6, CAT_CREAM)
    # Forehead stripes: three short, sleepy dashes.
    for x, y in [(574, 408), (640, 392), (706, 404)]:
        c.line(x, y - 26, x + 6, y + 22, 15, CAT_DARK)
    # Blissfully closed eyes: two deep, contented curves.
    c.arc(548, 536, 52, 38, 18, 162, 13, INK)
    c.arc(714, 520, 52, 38, 18, 162, 13, INK)
    # Pink nose, tiny smile, and a tongue that has given up entirely.
    c.polygon([(604, 606), (652, 606), (628, 636)], PINK)
    c.arc(604, 632, 30, 24, 25, 150, 8, INK)
    c.arc(654, 632, 30, 24, 30, 155, 8, INK)
    c.rotated_ellipse(646, 682, 24, 38, 18, PINK)
    c.line(640, 656, 654, 700, 5, (205, 76, 108))
    # Drool: the universal sign of a cat beyond all alarms.
    c.curve([(560, 676), (548, 716), (556, 744)], 10, BLUE)
    c.ellipse(558, 756, 13, 17, BLUE)
    # Whiskers drooping with sleep.
    for x1, y1, x2, y2 in [(566, 618, 452, 592), (566, 640, 458, 650),
                           (566, 660, 478, 706), (694, 606, 812, 574),
                           (694, 628, 818, 632), (690, 650, 796, 692)]:
        c.line(x1, y1, x2, y2, 6, WHITE)
    # Cheek blush.
    c.ellipse(500, 612, 34, 20, (250, 150, 120))
    c.ellipse(772, 586, 34, 20, (250, 150, 120))


def dream_bubbles(c):
    # The trumpet blast is being converted, in the cat's head, into fish.
    for x, y, r in [(806, 330, 22), (862, 268, 34), (916, 176, 62)]:
        c.ellipse(x, y, r, r, WHITE)
        c.ring(x, y, r, r, 6, BLUE)
    # Fish inside the biggest bubble.
    c.rotated_ellipse(906, 176, 42, 24, -8, TEAL)
    c.polygon([(940, 176), (972, 148), (972, 204)], TEAL)
    c.ellipse(884, 168, 6, 6, WHITE)
    c.arc(896, 184, 16, 12, 200, 330, 5, WHITE)
    # A smaller fish in the middle bubble.
    c.rotated_ellipse(856, 268, 22, 13, -8, GOLD_DARK)
    c.polygon([(874, 268), (892, 252), (892, 284)], GOLD_DARK)
    c.ellipse(844, 264, 4, 4, WHITE)


def ringing_marks(c):
    # Violent vibration lines around the trapped bells.
    for x, y, dx, dy in [(150, 452, -42, -18), (176, 410, -26, -38),
                         (118, 530, -48, 8), (140, 610, -44, 16)]:
        c.line(x, y, x + dx, y + dy, 10, RED)


def downsample(canvas):
    out = bytearray(SIZE * SIZE * 3)
    src = canvas.px
    for y in range(SIZE):
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        dst = y * SIZE * 3
        for x in range(SIZE):
            s0 = row0 + 6 * x
            s1 = row1 + 6 * x
            d = dst + 3 * x
            out[d] = (src[s0] + src[s0 + 3] + src[s1] + src[s1 + 3]) // 4
            out[d + 1] = (src[s0 + 1] + src[s0 + 4] +
                          src[s1 + 1] + src[s1 + 4]) // 4
            out[d + 2] = (src[s0 + 2] + src[s0 + 5] +
                          src[s1 + 2] + src[s1 + 5]) // 4
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    c = Canvas()
    background(c)
    failed_tools(c)
    cat_body(c)
    alarm_clock(c)
    cat_head(c)
    clock_arms_and_trumpet(c)
    dream_bubbles(c)
    ringing_marks(c)
    # One paw flops back over the clock's bell, muffling it further.
    c.curve([(560, 700), (500, 724), (452, 716)], 58, CAT)
    c.ellipse(444, 714, 52, 38, CAT_LIGHT)
    for dx in (-24, 2, 26):
        c.arc(444 + dx, 714, 11, 17, 20, 160, 6, CAT_DARK)

    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample(c))


if __name__ == "__main__":
    main()
