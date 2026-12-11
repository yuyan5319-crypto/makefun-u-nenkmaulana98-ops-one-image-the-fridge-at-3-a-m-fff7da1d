#!/usr/bin/env python3
"""One image: inside a fridge at 3 a.m.

The joke, readable at thumbnail size: the fridge door has just opened and
caught the food mid-party. A huge cake with a bite missing wears crooked
sunglasses and still holds the fork; the milk carton on guard duty shines
its flashlight at it; two pizza slices freeze over their card game.

Pure Python standard library only (no Pillow): a tiny scanline rasterizer
draws at 2x into an RGB bytearray, box-downsamples to 1024x1024, and a
hand-rolled PNG encoder (zlib + binascii CRC) writes entry.png.
"""
import binascii
import math
import os
import struct
import zlib

S = 2  # supersampling factor; final image is 1024x1024
W = H = 1024 * S

# palette
INK = (24, 30, 54)
NIGHT = (10, 16, 38)
WALL = (196, 228, 238)
WALL_D = (150, 198, 220)
SHELF = (232, 246, 250)
GLOW = (255, 214, 110)
CREAM = (255, 244, 224)
PINK = (244, 114, 158)
CHOCO = (92, 52, 36)
CHERRY = (220, 38, 64)
CHEESE = (250, 190, 60)
CRUST = (214, 138, 62)
PEP = (196, 48, 52)
MILK = (250, 252, 255)
BLUE = (52, 110, 200)
GREEN = (74, 160, 84)
WHITE = (255, 255, 255)


def sc(v):
    return int(round(v * S))


class Canvas:
    """RGB pixel buffer with span-based shape fills (all coords in the
    1024 design space, scaled by S internally)."""

    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes(bg) * (w * h))
        self._blend_tables = {}

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=None):
        """Fill device-pixel span [x0, x1) on row y."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0
        if alpha is None or alpha >= 255:
            self.buf[base:base + 3 * n] = bytes(color) * n
        elif alpha > 0:
            # per-channel lookup table + bytes.translate = C-speed blending
            for c in range(3):
                key = (color[c], alpha)
                table = self._blend_tables.get(key)
                if table is None:
                    src, a = color[c], alpha
                    table = bytes((src * a + d * (255 - a)) // 255
                                  for d in range(256))
                    self._blend_tables[key] = table
                seg = self.buf[base + c:base + 3 * n:3]
                self.buf[base + c:base + 3 * n:3] = seg.translate(table)

    def _rows_ellipse(self, cx, cy, rx, ry):
        """Yield (y, x0, x1) device spans for a filled ellipse."""
        cx, cy, rx, ry = sc(cx), sc(cy), max(1, sc(rx)), max(1, sc(ry))
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry
            half = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            yield y, cx - half, cx + half + 1

    # -- shapes ---------------------------------------------------------
    def rect(self, x0, y0, x1, y1, fill, outline=None, width=6,
             alpha=None):
        if outline is not None:
            for y in range(sc(y0), sc(y1)):
                self._span(y, sc(x0), sc(x1), outline, alpha)
            x0, y0, x1, y1 = x0 + width, y0 + width, x1 - width, y1 - width
        for y in range(sc(y0), sc(y1)):
            self._span(y, sc(x0), sc(x1), fill, alpha)

    def rrect(self, x0, y0, x1, y1, r, fill, outline=None, width=6,
              alpha=None):
        if outline is not None:
            self._rrect_fill(x0, y0, x1, y1, r, outline, alpha)
            w = width
            self._rrect_fill(x0 + w, y0 + w, x1 - w, y1 - w,
                             max(1, r - w), fill, alpha)
        else:
            self._rrect_fill(x0, y0, x1, y1, r, fill, alpha)

    def _rrect_fill(self, x0, y0, x1, y1, r, fill, alpha=None):
        X0, Y0, X1, Y1, R = sc(x0), sc(y0), sc(x1), sc(y1), sc(r)
        for y in range(Y0, Y1):
            if y < Y0 + R:
                dy = (Y0 + R) - y
            elif y >= Y1 - R:
                dy = y - (Y1 - R) + 1
            else:
                dy = 0
            inset = R - int(math.sqrt(max(0, R * R - dy * dy))) if dy else 0
            self._span(y, X0 + inset, X1 - inset, fill, alpha)

    def ellipse(self, cx, cy, rx, ry, fill, outline=None, width=6,
                alpha=None):
        if outline is not None and fill is not None:
            for y, a, b in self._rows_ellipse(cx, cy, rx, ry):
                self._span(y, a, b, outline, alpha)
            for y, a, b in self._rows_ellipse(cx, cy, rx - width,
                                              ry - width):
                self._span(y, a, b, fill, alpha)
        elif fill is not None:
            for y, a, b in self._rows_ellipse(cx, cy, rx, ry):
                self._span(y, a, b, fill, alpha)
        elif outline is not None:  # ring only
            inner = {y: (a, b) for y, a, b in
                     self._rows_ellipse(cx, cy, rx - width, ry - width)}
            for y, a, b in self._rows_ellipse(cx, cy, rx, ry):
                if y in inner:
                    ia, ib = inner[y]
                    self._span(y, a, ia, outline, alpha)
                    self._span(y, ib, b, outline, alpha)
                else:
                    self._span(y, a, b, outline, alpha)

    def circle(self, cx, cy, r, fill, outline=None, width=6, alpha=None):
        self.ellipse(cx, cy, r, r, fill, outline, width, alpha)

    def poly(self, points, fill, outline=None, width=6, alpha=None):
        pts = [(sc(x), sc(y)) for x, y in points]
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(min(ys), max(ys) + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, int(round(xs[i])), int(round(xs[i + 1])) + 1,
                           fill, alpha)
        if outline is not None:
            self.line(points + [points[0]], width, outline, alpha)

    def line(self, points, width, color, alpha=None):
        """Thick polyline: quad per segment + round joints/caps."""
        r = width / 2.0
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / length * r, dx / length * r
            self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                       (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)],
                      color, alpha=alpha)
        for x, y in points:
            self.circle(x, y, r, color, alpha=alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        """Arc stroke; angles in degrees, 0 = 3 o'clock, clockwise."""
        steps = max(8, int(abs(a1 - a0) / 4))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, width, color)

    def pieslice(self, cx, cy, rx, ry, a0, a1, fill, outline=None,
                 width=6):
        steps = max(8, int(abs(a1 - a0) / 3))
        pts = [(cx, cy)]
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.poly(pts, fill, outline, width)


def shadow(cv, cx, cy, rx, ry):
    cv.ellipse(cx, cy, rx, ry, (10, 20, 40), alpha=55)
    cv.ellipse(cx, cy, rx * 0.8, ry * 0.8, (10, 20, 40), alpha=55)


def eye(cv, cx, cy, r=13, look=(0, 0)):
    cv.circle(cx, cy, r, WHITE, outline=INK, width=4)
    px, py = cx + look[0], cy + look[1]
    cv.circle(px, py, r * 0.45, INK)
    cv.circle(px - 2, py - 3, 3, WHITE)


def limb(cv, seq, width=13, color=INK):
    cv.line(seq, width, color)


# seven-segment digits for the "3:00" readout
SEG = {"0": "abcdef", "3": "abcdg"}
SEG_BOX = {  # (x, y, w, h) in a 26x44 digit cell, thickness 7
    "a": (2, 0, 22, 7), "b": (19, 2, 7, 20), "c": (19, 22, 7, 20),
    "d": (2, 37, 22, 7), "e": (0, 22, 7, 20), "f": (0, 2, 7, 20),
    "g": (2, 18, 22, 7),
}


def draw_time(cv, x, y):
    """Blocky digital '3:00' — the hour of the crime."""
    cv.rrect(x - 14, y - 12, x + 168, y + 56, 12, (16, 24, 48),
             outline=INK, width=5)
    cx = x
    for ch in "3:00":
        if ch == ":":
            cv.rect(cx + 2, y + 12, cx + 9, y + 19, GLOW)
            cv.rect(cx + 2, y + 28, cx + 9, y + 35, GLOW)
            cx += 18
        else:
            for seg in SEG[ch]:
                sx, sy, sw, sh = SEG_BOX[seg]
                cv.rrect(cx + sx, y + sy, cx + sx + sw, y + sy + sh, 3,
                         GLOW)
            cx += 34


def draw_fridge(cv):
    cv.rect(0, 0, 1024, 1024, NIGHT)
    cv.rrect(58, 34, 966, 990, 46, (120, 170, 198), outline=INK, width=8)
    cv.rrect(92, 66, 932, 958, 34, WALL, outline=INK, width=6)
    # warm bulb glow, layered alpha ellipses
    for r, a in ((340, 36), (260, 44), (180, 54), (110, 66)):
        cv.ellipse(512, 130, r, r * 0.82, (255, 216, 120), alpha=a)
    # bulb + socket
    cv.rect(492, 66, 532, 98, INK)
    cv.ellipse(512, 132, 40, 40, (255, 238, 170), outline=INK, width=6)
    cv.ellipse(507, 124, 15, 16, (255, 255, 240))
    # shelves
    for y in (492, 756):
        cv.rrect(104, y, 920, y + 22, 10, SHELF, outline=INK, width=5)
        cv.line([(150, y + 22), (150, y + 46)], 8, WALL_D)
        cv.line([(874, y + 22), (874, y + 46)], 8, WALL_D)
    cv.rrect(104, 932, 920, 954, 10, SHELF, outline=INK, width=5)
    draw_time(cv, 128, 100)


def draw_clock(cv, cx, cy, r=64):
    """Wall clock on the fridge back: hour hand on 3, minute hand on 12."""
    cv.circle(cx, cy, r, (255, 252, 244), outline=INK, width=7)
    for k in range(12):
        a = k * math.pi / 6
        r0 = r - (16 if k % 3 == 0 else 10)
        cv.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)),
                 (cx + (r - 6) * math.sin(a), cy - (r - 6) * math.cos(a))],
                6 if k % 3 == 0 else 4, INK)
    cv.line([(cx, cy), (cx, cy - r + 18)], 8, INK)          # minute: 12
    cv.line([(cx, cy), (cx + r - 26, cy)], 11, CHERRY)      # hour: 3
    cv.circle(cx, cy, 9, INK)


def draw_cake(cv):
    """The hero: a big cake, one wedge gone, sunglasses crooked, fork up."""
    cx, base = 512, 492  # sits on the middle shelf
    shadow(cv, cx, base - 4, 235, 22)
    # plate
    cv.ellipse(cx, base - 18, 248, 30, (210, 232, 244), outline=INK,
               width=6)
    cv.ellipse(cx, base - 20, 200, 20, (238, 248, 252))
    top, bot = 252, base - 28
    left, right = cx - 196, cx + 196
    # cake body: side wall, bottom curve, top face
    cv.rect(left, top + 52, right, bot, PINK)
    cv.ellipse(cx, bot, 196, 30, PINK)
    cv.arc(cx, bot, 196, 30, 0, 180, 6, INK)
    cv.line([(left, top + 52), (left, bot)], 6, INK)
    cv.line([(right, top + 52), (right, bot)], 6, INK)
    # chocolate layer stripe following the curve
    cv.rect(left, 372, right, 404, CHOCO)
    cv.ellipse(cx, 404, 196, 26, CHOCO)
    cv.rect(left, 372, right, 386, PINK)
    # icing drips down the side
    for i, x in enumerate(range(int(left) + 26, int(right) - 10, 46)):
        depth = 34 + (26 if i % 2 else 0)
        cv.rrect(x, top + 44, x + 30, top + 44 + depth, 15, CREAM)
    # top face
    cv.ellipse(cx, top + 52, 196, 52, CREAM, outline=INK, width=6)
    cv.ellipse(cx, top + 52, 162, 34, None, outline=(240, 210, 180),
               width=5)
    # ---- the missing wedge: a pale cut face on the front-right ----
    cut = [(cx + 92, top + 62), (right - 6, top + 78), (right - 6, bot - 8),
           (cx + 92, bot - 16)]
    cv.poly(cut, (255, 226, 196), outline=INK, width=6)
    for yy in (330, 386, 432):  # sponge layers on the cut
        cv.line([(cx + 100, yy), (right - 14, yy + 4)], 7, (232, 180, 130))
    for bx in (cx + 118, cx + 158):  # bite scallops on the cut's top edge
        cv.ellipse(bx, top + 65, 22, 23, CREAM)
    # cherries that survived, one rolling away
    for x, y in ((cx - 128, top + 30), (cx - 40, top + 16),
                 (cx + 44, top + 26)):
        cv.line([(x, y - 6), (x + 12, y - 30)], 5, GREEN)
        cv.circle(x, y, 21, CHERRY, outline=INK, width=5)
        cv.ellipse(x - 7, y - 9, 5, 5, (255, 190, 200))
    cv.circle(869, base - 21, 21, CHERRY, outline=INK, width=5)
    cv.ellipse(864, base - 28, 6, 6, (255, 190, 200))
    cv.line([(869, base - 40), (888, base - 62)], 5, GREEN)
    # ---- face: crooked sunglasses, guilty grin, crumb moustache ----
    gy = 330
    cv.line([(left + 8, gy - 26), (cx - 118, gy - 8)], 10, INK)
    cv.line([(cx + 20, gy - 34), (cx + 118, gy - 46)], 10, INK)
    for gx, tilt in ((cx - 78, 0), (cx + 62, -14)):
        cv.rrect(gx - 56, gy - 34 + tilt, gx + 56, gy + 30 + tilt, 26,
                 (18, 20, 34), outline=INK, width=6)
        cv.line([(gx - 34, gy + 16 + tilt), (gx + 6, gy - 24 + tilt)], 9,
                (150, 200, 235))
    cv.line([(cx - 22, gy - 12), (cx + 6, gy - 20)], 10, INK)
    cv.arc(cx + 62, gy - 56, 36, 22, 200, 330, 8, INK)  # raised eyebrow
    # wide innocent grin with a tooth gap
    cv.pieslice(cx - 4, 428, 74, 50, 6, 174, (120, 40, 48), outline=INK,
                width=6)
    cv.rect(cx - 66, 404, cx + 58, 428, WHITE)
    cv.rect(cx - 10, 404, cx + 14, 428, (120, 40, 48))  # the gap
    cv.line([(cx - 66, 428), (cx + 58, 428)], 4, INK)
    cv.line([(cx - 70, 404), (cx + 62, 404)], 5, INK)
    # crumbs around the mouth: the evidence
    for x, y, r in ((cx - 96, 420, 9), (cx + 84, 428, 11), (cx + 66, 458, 8),
                    (cx - 70, 456, 7), (cx + 104, 398, 7)):
        cv.circle(x, y, r, (232, 180, 130), outline=INK, width=3)
    # sweat drop of guilt
    cv.poly([(left - 2, 286), (left - 22, 320), (left + 18, 320)],
            (120, 200, 245), outline=INK, width=4)
    cv.ellipse(left - 2, 324, 22, 18, (120, 200, 245), outline=INK,
               width=4)
    # left arm raised in a shrug-wave, clear of the milk carton
    limb(cv, [(left + 14, 424), (left - 34, 372), (left - 26, 306)])
    for dx in (-20, 0, 20):
        limb(cv, [(left - 26, 306), (left - 26 + dx, 266)], width=10)
    # right arm holding the fork with the stolen bite up high
    fx, fy = right + 74, 442
    limb(cv, [(right - 24, 436), (right + 46, 472), (fx, fy - 10)])
    cv.line([(fx, fy + 32), (fx, fy - 30)], 15, (120, 140, 165))
    for dx in (-18, 0, 18):
        cv.line([(fx + dx, fy - 30), (fx + dx, fy - 62)], 9,
                (120, 140, 165))
    cv.ellipse(fx, fy - 10, 16, 16, INK)  # gripping hand
    # the bite on the fork: pink wedge, cream + chocolate bands, cherry
    cv.poly([(fx - 60, fy - 138), (fx + 60, fy - 138), (fx, fy - 50)],
            PINK, outline=INK, width=7)
    cv.poly([(fx - 56, fy - 134), (fx + 56, fy - 134), (fx + 42, fy - 112),
             (fx - 42, fy - 112)], CREAM)
    cv.poly([(fx - 37, fy - 104), (fx + 37, fy - 104), (fx + 29, fy - 92),
             (fx - 29, fy - 92)], CHOCO)
    cv.circle(fx, fy - 152, 20, CHERRY, outline=INK, width=5)


def draw_milk(cv):
    """Milk carton on guard duty, top-left shelf, flashlight on the cake."""
    x, base = 196, 492
    shadow(cv, x + 7, base - 3, 85, 16)
    # flashlight beam first, over the wall, under the arm
    cv.poly([(x + 104, 398), (392, 318), (392, 462)], (255, 240, 180),
            alpha=105)
    cv.poly([(x + 104, 400), (392, 348), (392, 438)], (255, 246, 200),
            alpha=80)
    # carton body + folded top
    cv.rrect(x - 72, 318, x + 72, base - 8, 12, MILK, outline=INK, width=6)
    cv.poly([(x - 72, 318), (x, 262), (x + 72, 318)], (214, 234, 250),
            outline=INK, width=6)
    cv.line([(x, 262), (x, 318)], 5, INK)
    # blue band + cow spots (no words)
    cv.rect(x - 72, 428, x + 72, base - 8, BLUE)
    cv.line([(x - 72, 428), (x + 72, 428)], 5, INK)
    for sx, sy, sr in ((x - 40, 452, 16), (x + 34, 466, 13)):
        cv.ellipse(sx, sy, sr, sr * 0.7, WHITE)
    # guard cap
    cv.pieslice(x, 269, 58, 31, 180, 360, BLUE, outline=INK, width=6)
    cv.rrect(x - 74, 262, x + 74, 282, 10, (34, 76, 150), outline=INK,
             width=5)
    cv.ellipse(x, 251, 12, 11, GLOW, outline=INK, width=4)
    # stern eyes on the cake, flat mouth
    eye(cv, x - 30, 366, 14, look=(6, 0))
    eye(cv, x + 30, 366, 14, look=(6, 0))
    cv.line([(x - 50, 338), (x - 12, 348)], 8, INK)
    cv.line([(x + 50, 338), (x + 12, 348)], 8, INK)
    cv.line([(x - 20, 404), (x + 20, 404)], 7, INK)
    # arm + chunky flashlight toward the cake
    limb(cv, [(x + 62, 428), (x + 96, 408)])
    cv.poly([(x + 88, 388), (x + 122, 380), (x + 128, 416), (x + 94, 424)],
            (240, 170, 40), outline=INK, width=6)
    cv.ellipse(x + 122, 400, 10, 16, (255, 246, 190), outline=INK, width=5)
    limb(cv, [(x - 66, 420), (x - 108, 452), (x - 78, 478)])  # akimbo
    cv.ellipse(x - 34, base - 3, 28, 11, INK)   # little feet
    cv.ellipse(x + 38, base - 3, 28, 11, INK)


def pizza_slice(cv, cx, cy, flip=1, tilt=0):
    """A pizza slice character, tip down, frozen mid-game."""
    w, h = 86, 150
    tip = (cx, cy + h // 2)
    tl = (cx - flip * w, cy - h // 2)
    tr = (cx + flip * w, cy - h // 2 + tilt)
    cv.poly([tl, tr, tip], CHEESE, outline=INK, width=6)
    cv.line([tl, tr], 30, CRUST)  # crust along the top edge
    cv.line([(tl[0], tl[1] - 13), (tr[0], tr[1] - 13)], 5, INK)
    cv.ellipse(cx, cy + 22, 12, 20, CHEESE)  # cheese drip
    for px, py in ((cx - flip * 34, cy - 34), (cx + flip * 30, cy - 20),
                   (cx, cy + 30)):
        cv.circle(px, py, 17, PEP, outline=INK, width=4)
    eye(cv, cx - 24, cy - 52, 12, look=(-4, -3))  # worried glance
    eye(cv, cx + 24, cy - 52, 12, look=(-4, -3))
    cv.ellipse(cx, cy - 13, 9, 9, (120, 40, 48), outline=INK, width=4)


def playing_card(cv, cx, cy, w, h, angle_deg, pip):
    """A rotated playing card with a heart pip, centred on (cx, cy)."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def rot(dx, dy):
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    corners = [rot(-w / 2, -h / 2), rot(w / 2, -h / 2), rot(w / 2, h / 2),
               rot(-w / 2, h / 2)]
    cv.poly(corners, WHITE, outline=INK, width=5)
    hx, hy = rot(0, -h * 0.08)
    cv.circle(hx - w * 0.14, hy, w * 0.16, pip)
    cv.circle(hx + w * 0.14, hy, w * 0.16, pip)
    cv.poly([rot(-w * 0.28, h * 0.02), rot(w * 0.28, h * 0.02),
             rot(0, h * 0.34)], pip)


def draw_pizza_game(cv):
    """Bottom shelf: two slices frozen over a card game, plus bystanders."""
    base = 756
    shadow(cv, 520, base - 3, 220, 18)
    # table + leg
    cv.rrect(392, 648, 632, 678, 14, (46, 120, 84), outline=INK, width=6)
    cv.rect(492, 678, 532, base - 6, CHOCO, outline=INK, width=5)
    for cx, cols in ((428, [CHERRY, BLUE, GLOW]),
                     (598, [BLUE, CHERRY, GLOW])):  # chip stacks
        for i, c in enumerate(cols):
            cv.ellipse(cx, 649 - i * 13, 26, 9, c, outline=INK, width=4)
    playing_card(cv, 498, 640, 64, 88, -12, CHERRY)  # face-up on the felt
    playing_card(cv, 540, 640, 64, 88, 10, CHERRY)
    pizza_slice(cv, 322, 636, flip=1)
    pizza_slice(cv, 702, 636, flip=-1, tilt=10)
    limb(cv, [(356, 668), (408, 640)])
    limb(cv, [(668, 668), (618, 640)])
    for cx, flip in ((424, 1), (602, -1)):  # card fans in hand
        for k, ang in enumerate((-22, 0, 22)):
            playing_card(cv, cx + flip * k * 10, 598, 46, 64, flip * ang,
                         INK if k != 1 else CHERRY)
    # pickle referee jar watching from the right
    jx, jb = 838, base
    shadow(cv, jx, jb - 2, 58, 13)
    cv.rrect(jx - 52, 612, jx + 52, jb - 6, 18, (170, 220, 190),
             outline=INK, width=6)
    for px, py in ((jx - 24, 668), (jx + 18, 700), (jx - 6, 646)):
        cv.rrect(px - 15, py - 34, px + 15, py + 34, 15, GREEN,
                 outline=INK, width=4)
    cv.rect(jx - 58, 588, jx + 58, 616, (240, 170, 40), outline=INK,
            width=5)
    eye(cv, jx - 20, 640, 11, look=(-4, 0))
    eye(cv, jx + 20, 640, 11, look=(-4, 0))
    # egg carton of sleepers, bottom-left
    ex, eb = 210, 932
    shadow(cv, ex, eb - 2, 110, 15)
    for dx in (-66, 0, 66):
        cv.ellipse(ex + dx, eb - 50, 34, 42, (255, 250, 238), outline=INK,
                   width=5)
        cv.arc(ex + dx - 11, eb - 53, 9, 9, 15, 165, 5, INK)  # closed eyes
        cv.arc(ex + dx + 11, eb - 53, 9, 9, 15, 165, 5, INK)
    cv.poly([(ex - 30, eb - 84), (ex + 34, eb - 84), (ex + 66, eb - 140)],
            BLUE, outline=INK, width=5)  # nightcap on the middle egg
    cv.circle(ex + 70, eb - 138, 14, WHITE, outline=INK, width=4)
    cv.rrect(ex - 116, eb - 40, ex + 116, eb, 12, (196, 164, 120),
             outline=INK, width=6)
    # leftover noodle box centre-bottom, strands escaping over the rim
    nx, nb = 512, 932
    shadow(cv, nx, nb - 1, 96, 14)
    for dx, hh in ((-54, 58), (-20, 82), (16, 70), (52, 50)):
        strand = [(nx + dx + 13 * math.sin(t / 9.0), nb - 96 - t)
                  for t in range(0, hh, 6)]
        cv.line(strand, 11, (250, 214, 120))
    cv.poly([(nx - 88, nb - 104), (nx + 88, nb - 104), (nx + 68, nb - 4),
             (nx - 68, nb - 4)], (255, 252, 246), outline=INK, width=6)
    cv.rect(nx - 88, nb - 104, nx + 88, nb - 84, CHERRY)
    cv.line([(nx - 88, nb - 84), (nx + 88, nb - 84)], 4, INK)
    eye(cv, nx - 30, nb - 52, 12, look=(0, -5))
    eye(cv, nx + 30, nb - 52, 12, look=(0, -5))
    cv.arc(nx, nb - 27, 16, 13, 15, 165, 6, INK)
    cv.line([(nx - 104, nb - 132), (nx + 66, nb - 96)], 9, CHOCO)
    cv.line([(nx - 96, nb - 112), (nx + 78, nb - 82)], 9, CHOCO)
    # cheese wedge sneaking on tiptoe, bottom-right
    wx, wb = 700, 932
    shadow(cv, wx + 15, wb - 1, 105, 14)
    cv.poly([(wx - 96, wb - 20), (wx + 110, wb - 20), (wx + 110, wb - 128)],
            CHEESE, outline=INK, width=6)
    for px, py, r in ((wx + 58, wb - 58, 20), (wx + 88, wb - 96, 14),
                      (wx - 6, wb - 40, 13)):
        cv.circle(px, py, r, (232, 160, 44), outline=INK, width=4)
    eye(cv, wx + 62, wb - 118, 12, look=(-5, -2))
    limb(cv, [(wx - 30, wb - 18), (wx - 44, wb + 2)], width=11)
    limb(cv, [(wx + 60, wb - 18), (wx + 84, wb + 2)], width=11)


def downsample(cv):
    """Box-average the 2x buffer down to 1024x1024 RGB bytes."""
    src, sw = cv.buf, cv.w
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * sw * 3
        r1 = r0 + sw * 3
        o = y * 1024 * 3
        for x in range(1024):
            i = r0 + 6 * x
            j = r1 + 6 * x
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] +
                          src[j + 4]) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] +
                          src[j + 5]) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb, w=1024, h=1024):
    """Encode raw RGB bytes as a PNG (filter 0 rows, zlib IDAT)."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", binascii.crc32(tag + data) & 0xffffffff))

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            chunk(b"IEND", b""))


def verify_png(path):
    """Self-check: re-read the file we just wrote and confirm it is a
    well-formed 1024x1024 PNG before declaring success."""
    with open(path, "rb") as f:
        head = f.read(33)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG magic"
    assert head[12:16] == b"IHDR", "missing IHDR"
    w, h = struct.unpack(">II", head[16:24])
    assert (w, h) == (1024, 1024), f"unexpected size {(w, h)}"
    assert os.path.getsize(path) > 10000, "suspiciously small output"


def main():
    cv = Canvas(W, H, NIGHT)
    draw_fridge(cv)
    draw_clock(cv, 838, 196)       # 3:00 on the back wall
    draw_cake(cv)
    draw_milk(cv)                  # guard + flashlight beam over the cake
    draw_pizza_game(cv)
    data = png_bytes(downsample(cv))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as f:
            f.write(data)
    except OSError:
        path = os.path.join(os.getcwd(), "entry.png")
        with open(path, "wb") as f:
            f.write(data)
    os.chmod(path, 0o644)
    verify_png(path)
    print(path, (1024, 1024), len(data))


if __name__ == "__main__":
    main()
