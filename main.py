#!/usr/bin/env python3
"""One image: inside a fridge at 3 a.m.

The joke, readable at thumbnail size: the fridge door has just opened and
caught the food mid-party. A huge cake with a bite missing wears crooked
sunglasses and still holds the fork; the milk carton on guard duty shines
its flashlight at it; two pizza slices freeze over their card game.
Everything is drawn with Pillow shapes at 2x and downscaled.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

S = 2  # supersampling factor; final image is 1024x1024
W = H = 1024 * S


def sc(v):
    return int(round(v * S))


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(seq):
    return [(sc(x), sc(y)) for x, y in seq]


# palette
INK = (24, 30, 54)
NIGHT = (10, 16, 38)
WALL = (196, 228, 238)
WALL_D = (150, 198, 220)
SHELF = (232, 246, 250)
GLOW = (255, 214, 110)
CREAM = (255, 244, 224)
PINK = (244, 114, 158)
PINK_D = (214, 74, 122)
CHOCO = (92, 52, 36)
CHERRY = (220, 38, 64)
CHEESE = (250, 190, 60)
CRUST = (214, 138, 62)
PEP = (196, 48, 52)
MILK = (250, 252, 255)
BLUE = (52, 110, 200)
GREEN = (74, 160, 84)


def shadow(img, xy, blur=18, alpha=90):
    """Soft dark ellipse under a character."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box(*xy), fill=(10, 20, 40, alpha))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(sc(blur))))


def eye(d, cx, cy, r=13, look=(0, 0)):
    d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255),
              outline=INK, width=sc(4))
    px, py = cx + look[0], cy + look[1]
    d.ellipse(box(px - r * 0.45, py - r * 0.45, px + r * 0.45, py + r * 0.45),
              fill=INK)
    d.ellipse(box(px - 3, py - 6, px + 3, py), fill=(255, 255, 255))


def limb(d, seq, width=13, color=INK):
    d.line(pts(seq), fill=color, width=sc(width), joint="curve")
    for x, y in (seq[0], seq[-1]):
        d.ellipse(box(x - width / 2, y - width / 2, x + width / 2, y + width / 2),
                  fill=color)


def draw_fridge(img, d):
    # dark room around the open fridge
    d.rectangle([0, 0, W, H], fill=NIGHT)
    # fridge body
    d.rounded_rectangle(box(58, 34, 966, 990), radius=sc(46),
                        fill=(120, 170, 198), outline=INK, width=sc(8))
    d.rounded_rectangle(box(92, 66, 932, 958), radius=sc(34),
                        fill=WALL, outline=INK, width=sc(6))
    # back-wall shading: darker corners
    shade = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.rounded_rectangle(box(92, 66, 932, 958), radius=sc(34),
                         fill=(40, 80, 130, 0))
    sd.ellipse(box(-260, -300, 1280, 700), fill=(255, 226, 150, 70))
    img.alpha_composite(shade.filter(ImageFilter.GaussianBlur(sc(60))))
    d = ImageDraw.Draw(img)
    # bulb + glow at top centre
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(box(512 - 330, 118 - 330, 512 + 330, 118 + 330),
               fill=(255, 216, 120, 105))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(sc(70))))
    d = ImageDraw.Draw(img)
    d.rectangle(box(492, 66, 532, 96), fill=INK)
    d.ellipse(box(472, 92, 552, 172), fill=(255, 238, 170),
              outline=INK, width=sc(6))
    d.ellipse(box(492, 108, 522, 140), fill=(255, 255, 240))
    # shelves
    for y in (492, 756):
        d.rounded_rectangle(box(104, y, 920, y + 22), radius=sc(10),
                            fill=SHELF, outline=INK, width=sc(5))
        d.line(pts([(150, y + 22), (150, y + 46)]), fill=WALL_D, width=sc(8))
        d.line(pts([(874, y + 22), (874, y + 46)]), fill=WALL_D, width=sc(8))
    d.rounded_rectangle(box(104, 932, 920, 954), radius=sc(10),
                        fill=SHELF, outline=INK, width=sc(5))
    return d


def draw_clock(d, cx, cy, r=64):
    """Wall clock on the fridge back: hour hand on 3, minute hand on 12."""
    d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=(255, 252, 244),
              outline=INK, width=sc(7))
    for k in range(12):
        a = k * math.pi / 6
        r0 = r - (16 if k % 3 == 0 else 10)
        d.line(pts([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)),
                    (cx + (r - 6) * math.sin(a), cy - (r - 6) * math.cos(a))]),
               fill=INK, width=sc(6 if k % 3 == 0 else 4))
    # minute hand straight up, hour hand pointing right = 3:00
    d.line(pts([(cx, cy), (cx, cy - r + 18)]), fill=INK, width=sc(8))
    d.line(pts([(cx, cy), (cx + r - 26, cy)]), fill=CHERRY, width=sc(11))
    d.ellipse(box(cx - 9, cy - 9, cx + 9, cy + 9), fill=INK)


def draw_cake(img, d):
    """The hero: a big cake, one wedge gone, sunglasses crooked, fork in hand."""
    cx, base = 512, 492  # sits on the middle shelf
    shadow(img, (cx - 235, base - 26, cx + 235, base + 16))
    d = ImageDraw.Draw(img)
    # plate
    d.ellipse(box(cx - 248, base - 44, cx + 248, base + 6),
              fill=(210, 232, 244), outline=INK, width=sc(6))
    d.ellipse(box(cx - 200, base - 36, cx + 200, base - 2),
              fill=(238, 248, 252))
    top, bot = 252, base - 26
    left, right = cx - 196, cx + 196
    # cake body: side wall then top ellipse
    d.rectangle(box(left, top + 52, right, bot), fill=PINK)
    d.ellipse(box(left, bot - 52, right, bot + 52), fill=PINK)
    # chocolate layer stripe
    d.rectangle(box(left, 372, right, 404), fill=CHOCO)
    d.pieslice(box(left, 372 - 26, right, 404 + 26), 0, 180, fill=CHOCO)
    d.rectangle(box(left, 372, right, 386), fill=PINK)
    # icing drips down the side
    for i, x in enumerate(range(int(left) + 26, int(right) - 10, 46)):
        depth = 34 + (26 if i % 2 else 0)
        d.rounded_rectangle(box(x, top + 44, x + 30, top + 44 + depth),
                            radius=sc(15), fill=CREAM)
    # top face
    d.ellipse(box(left, top, right, top + 104), fill=CREAM,
              outline=INK, width=sc(6))
    d.ellipse(box(left + 34, top + 18, right - 34, top + 86),
              outline=(240, 210, 180), width=sc(5))
    # outline the silhouette sides
    d.line(pts([(left, top + 52), (left, bot)]), fill=INK, width=sc(6))
    d.line(pts([(right, top + 52), (right, bot)]), fill=INK, width=sc(6))
    d.arc(box(left, bot - 52, right, bot + 52), 0, 180, fill=INK, width=sc(6))

    # ---- the missing wedge: a pale cut face on the front-right ----
    cut = [(cx + 92, top + 62), (right - 6, top + 78), (right - 6, bot - 8),
           (cx + 92, bot - 16)]
    d.polygon(pts(cut), fill=(255, 226, 196), outline=INK, width=sc(6))
    for yy in (330, 386, 432):  # sponge layers on the cut
        d.line(pts([(cx + 100, yy), (right - 14, yy + 4)]),
               fill=(232, 180, 130), width=sc(7))
    # bite scallops along the cut's top edge
    for bx in (cx + 118, cx + 158):
        d.ellipse(box(bx - 22, top + 42, bx + 22, top + 88), fill=CREAM)

    # cherries that survived, one rolling away
    for x, y in ((cx - 128, top + 30), (cx - 40, top + 16), (cx + 44, top + 26)):
        d.line(pts([(x, y - 6), (x + 12, y - 30)]), fill=GREEN, width=sc(5))
        d.ellipse(box(x - 21, y - 21, x + 21, y + 21), fill=CHERRY,
                  outline=INK, width=sc(5))
        d.ellipse(box(x - 12, y - 14, x - 2, y - 4), fill=(255, 190, 200))
    # one cherry has escaped to the far end of the shelf
    d.ellipse(box(848, base - 42, 890, base), fill=CHERRY,
              outline=INK, width=sc(5))
    d.ellipse(box(858, base - 34, 870, base - 22), fill=(255, 190, 200))
    d.line(pts([(869, base - 40), (888, base - 62)]), fill=GREEN, width=sc(5))

    # ---- face: crooked sunglasses, guilty grin, crumb moustache ----
    gy = 330
    d.line(pts([(left + 8, gy - 26), (cx - 118, gy - 8)]), fill=INK, width=sc(10))
    d.line(pts([(cx + 20, gy - 34), (cx + 118, gy - 46)]), fill=INK, width=sc(10))
    for gx, tilt in ((cx - 78, 0), (cx + 62, -14)):
        d.rounded_rectangle(box(gx - 56, gy - 34 + tilt, gx + 56, gy + 30 + tilt),
                            radius=sc(26), fill=(18, 20, 34),
                            outline=INK, width=sc(6))
        d.line(pts([(gx - 34, gy + 16 + tilt), (gx + 6, gy - 24 + tilt)]),
               fill=(150, 200, 235), width=sc(9))
    d.line(pts([(cx - 22, gy - 12), (cx + 6, gy - 20)]), fill=INK, width=sc(10))
    # one eyebrow raised above the slipped shades
    d.arc(box(cx + 26, gy - 78, cx + 98, gy - 34), 200, 330, fill=INK, width=sc(8))
    # wide innocent grin with a tooth gap
    d.pieslice(box(cx - 78, 378, cx + 70, 478), 6, 174, fill=(120, 40, 48),
               outline=INK, width=sc(6))
    d.rectangle(box(cx - 66, 404, cx + 58, 428), fill=(255, 255, 255))
    d.rectangle(box(cx - 10, 404, cx + 14, 428), fill=(120, 40, 48))
    d.line(pts([(cx - 66, 428), (cx + 58, 428)]), fill=INK, width=sc(4))
    d.line(pts([(cx - 70, 404), (cx + 62, 404)]), fill=INK, width=sc(5))
    # crumbs around the mouth: the evidence
    for x, y, r in ((cx - 96, 420, 9), (cx + 84, 428, 11), (cx + 66, 458, 8),
                    (cx - 70, 456, 7), (cx + 104, 398, 7)):
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=(232, 180, 130),
                  outline=INK, width=sc(3))
    # sweat drop of guilt, clear of the cherries
    d.polygon(pts([(left - 2, 286), (left - 22, 320), (left + 18, 320)]),
              fill=(120, 200, 245), outline=INK, width=sc(4))
    d.ellipse(box(left - 24, 306, left + 20, 342), fill=(120, 200, 245),
              outline=INK, width=sc(4))

    # left arm raised in a shrug-wave, kept clear of the milk carton
    limb(d, [(left + 14, 424), (left - 34, 372), (left - 26, 306)])
    for dx in (-20, 0, 20):
        limb(d, [(left - 26, 306), (left - 26 + dx, 266)], width=10)
    # right arm holding the fork with the stolen bite up where all can see it
    fx, fy = right + 74, 442
    limb(d, [(right - 24, 436), (right + 46, 472), (fx, fy - 10)])
    d.line(pts([(fx, fy + 32), (fx, fy - 30)]), fill=(120, 140, 165),
           width=sc(15))
    for dx in (-18, 0, 18):
        d.line(pts([(fx + dx, fy - 30), (fx + dx, fy - 62)]),
               fill=(120, 140, 165), width=sc(9))
    d.ellipse(box(fx - 16, fy - 26, fx + 16, fy + 6), fill=INK)  # gripping hand
    # the bite on the fork: a fat pink wedge with cream and a cherry;
    # cream and chocolate bands are trapezoids clipped to the wedge slope
    d.polygon(pts([(fx - 60, fy - 138), (fx + 60, fy - 138), (fx, fy - 50)]),
              fill=PINK, outline=INK, width=sc(7))
    d.polygon(pts([(fx - 56, fy - 134), (fx + 56, fy - 134),
                   (fx + 42, fy - 112), (fx - 42, fy - 112)]), fill=CREAM)
    d.polygon(pts([(fx - 37, fy - 104), (fx + 37, fy - 104),
                   (fx + 29, fy - 92), (fx - 29, fy - 92)]), fill=CHOCO)
    d.ellipse(box(fx - 20, fy - 172, fx + 20, fy - 132), fill=CHERRY,
              outline=INK, width=sc(5))
    return d


def draw_milk(img, d):
    """Milk carton on guard duty, top-left shelf, flashlight trained on cake."""
    x, base = 196, 492
    shadow(img, (x - 78, base - 18, x + 92, base + 12))
    d = ImageDraw.Draw(img)
    # flashlight beam first (under the carton arm, over the wall)
    # blur only the alpha mask: blurring RGBA directly bleeds transparent
    # black into the beam and turns it muddy brown
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(
        pts([(x + 104, 398), (392, 318), (392, 462)]), fill=100)
    beam = Image.new("RGBA", img.size, (255, 240, 180, 255))
    beam.putalpha(mask.filter(ImageFilter.GaussianBlur(sc(10))))
    img.alpha_composite(beam)
    d = ImageDraw.Draw(img)
    # carton body + folded top
    d.rounded_rectangle(box(x - 72, 318, x + 72, base - 8), radius=sc(12),
                        fill=MILK, outline=INK, width=sc(6))
    d.polygon(pts([(x - 72, 318), (x, 262), (x + 72, 318)]), fill=(214, 234, 250),
              outline=INK, width=sc(6))
    d.line(pts([(x, 262), (x, 318)]), fill=INK, width=sc(5))
    # blue band + cow spots (no words)
    d.rectangle(box(x - 72, 428, x + 72, base - 8), fill=BLUE)
    d.line(pts([(x - 72, 428), (x + 72, 428)]), fill=INK, width=sc(5))
    for sx, sy, sr in ((x - 40, 452, 16), (x + 34, 466, 13)):
        d.ellipse(box(sx - sr, sy - sr * 0.7, sx + sr, sy + sr * 0.7),
                  fill=(255, 255, 255))
    # guard cap
    d.pieslice(box(x - 58, 238, x + 58, 300), 180, 360, fill=BLUE,
               outline=INK, width=sc(6))
    d.rounded_rectangle(box(x - 74, 262, x + 74, 282), radius=sc(10),
                        fill=(34, 76, 150), outline=INK, width=sc(5))
    d.ellipse(box(x - 12, 240, x + 12, 262), fill=GLOW, outline=INK, width=sc(4))
    # stern eyes looking right at the cake, flat mouth
    eye(d, x - 30, 366, 14, look=(6, 0))
    eye(d, x + 30, 366, 14, look=(6, 0))
    d.line(pts([(x - 50, 338), (x - 12, 348)]), fill=INK, width=sc(8))
    d.line(pts([(x + 50, 338), (x + 12, 348)]), fill=INK, width=sc(8))
    d.line(pts([(x - 20, 404), (x + 20, 404)]), fill=INK, width=sc(7))
    # arm holding a chunky flashlight toward the cake
    limb(d, [(x + 62, 428), (x + 96, 408)])
    d.polygon(pts([(x + 88, 388), (x + 122, 380), (x + 128, 416), (x + 94, 424)]),
              fill=(240, 170, 40), outline=INK, width=sc(6))
    d.ellipse(box(x + 112, 384, x + 132, 416), fill=(255, 246, 190),
              outline=INK, width=sc(5))
    # other arm akimbo
    limb(d, [(x - 66, 420), (x - 108, 452), (x - 78, 478)])
    # little feet
    d.ellipse(box(x - 62, base - 14, x - 6, base + 8), fill=INK)
    d.ellipse(box(x + 10, base - 14, x + 66, base + 8), fill=INK)
    return d


def pizza_slice(d, cx, cy, flip=1, tilt=0):
    """A pizza slice character, tip down, holding playing cards."""
    w, h = 86, 150
    tip = (cx, cy + h // 2)
    tl = (cx - flip * w, cy - h // 2)
    tr = (cx + flip * w, cy - h // 2 + tilt)
    d.polygon(pts([tl, tr, tip]), fill=CHEESE, outline=INK, width=sc(6))
    # crust along the top edge
    d.line(pts([tl, tr]), fill=CRUST, width=sc(30))
    d.line(pts([(tl[0], tl[1] - 13), (tr[0], tr[1] - 13)]), fill=INK, width=sc(5))
    # one cheese drip running down the middle, inside the triangle
    d.ellipse(box(cx - 12, cy + 2, cx + 12, cy + 42), fill=CHEESE)
    for px, py in ((cx - flip * 34, cy - 34), (cx + flip * 30, cy - 20),
                   (cx, cy + 30)):
        d.ellipse(box(px - 17, py - 17, px + 17, py + 17), fill=PEP,
                  outline=INK, width=sc(4))
    # worried eyes glancing at the viewer, small o mouth
    eye(d, cx - 24, cy - 52, 12, look=(-4, -3))
    eye(d, cx + 24, cy - 52, 12, look=(-4, -3))
    d.ellipse(box(cx - 9, cy - 22, cx + 9, cy - 4), fill=(120, 40, 48),
              outline=INK, width=sc(4))


def draw_pizza_game(img, d):
    """Bottom shelf: two slices frozen over a card game, chips on the table."""
    base = 756
    shadow(img, (300, base - 20, 740, base + 14))
    d = ImageDraw.Draw(img)
    # table
    d.rounded_rectangle(box(392, 648, 632, 678), radius=sc(14),
                        fill=(46, 120, 84), outline=INK, width=sc(6))
    d.rectangle(box(492, 678, 532, base - 6), fill=CHOCO, outline=INK, width=sc(5))
    # chip stacks
    for cx, cols in ((428, [CHERRY, BLUE, GLOW]), (598, [BLUE, CHERRY, GLOW])):
        for i, c in enumerate(cols):
            d.ellipse(box(cx - 26, 640 - i * 13, cx + 26, 658 - i * 13),
                      fill=c, outline=INK, width=sc(4))
    # cards face up on the table
    for cx, ang in ((498, -12), (540, 10)):
        card = Image.new("RGBA", (sc(64), sc(88)), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([0, 0, sc(64) - 1, sc(88) - 1], radius=sc(10),
                             fill=(255, 255, 255), outline=INK, width=sc(5))
        cd.ellipse(box(20, 28, 44, 52), fill=CHERRY)
        cd.polygon(pts([(32, 58), (20, 44), (44, 44)]), fill=CHERRY)
        card = card.rotate(ang, expand=True, resample=Image.BICUBIC)
        img.alpha_composite(card, (sc(cx - 32), sc(596)))
    d = ImageDraw.Draw(img)
    # the two players
    pizza_slice(d, 322, 636, flip=1)
    pizza_slice(d, 702, 636, flip=-1, tilt=10)
    # arms holding card fans
    limb(d, [(356, 668), (408, 640)])
    limb(d, [(668, 668), (618, 640)])
    for cx, flip in ((424, 1), (602, -1)):
        for k, ang in enumerate((-22, 0, 22)):
            card = Image.new("RGBA", (sc(46), sc(64)), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([0, 0, sc(46) - 1, sc(64) - 1], radius=sc(8),
                                 fill=(255, 255, 255), outline=INK, width=sc(4))
            cd.ellipse(box(15, 22, 31, 38), fill=INK if k != 1 else CHERRY)
            card = card.rotate(flip * ang, expand=True, resample=Image.BICUBIC)
            img.alpha_composite(card, (sc(cx - 23 + flip * k * 8), sc(566)))
    d = ImageDraw.Draw(img)
    # a pickle referee jar watching from the right
    jx, jb = 838, base
    shadow(img, (jx - 58, jb - 14, jx + 58, jb + 10))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box(jx - 52, 612, jx + 52, jb - 6), radius=sc(18),
                        fill=(170, 220, 190), outline=INK, width=sc(6))
    for px, py in ((jx - 24, 668), (jx + 18, 700), (jx - 6, 646)):
        d.rounded_rectangle(box(px - 15, py - 34, px + 15, py + 34),
                            radius=sc(15), fill=GREEN, outline=INK, width=sc(4))
    d.rectangle(box(jx - 58, 588, jx + 58, 616), fill=(240, 170, 40),
                outline=INK, width=sc(5))
    eye(d, jx - 20, 640, 11, look=(-4, 0))
    eye(d, jx + 20, 640, 11, look=(-4, 0))
    # egg carton of sleepers, bottom-left
    ex, eb = 210, 932
    shadow(img, (ex - 110, eb - 16, ex + 110, eb + 12))
    d = ImageDraw.Draw(img)
    for i, dx in enumerate((-66, 0, 66)):
        d.ellipse(box(ex + dx - 34, eb - 92, ex + dx + 34, eb - 8),
                  fill=(255, 250, 238), outline=INK, width=sc(5))
        # closed sleepy eyes + tiny nightcap on the middle egg
        d.arc(box(ex + dx - 20, eb - 62, ex + dx - 2, eb - 44), 15, 165,
              fill=INK, width=sc(5))
        d.arc(box(ex + dx + 2, eb - 62, ex + dx + 20, eb - 44), 15, 165,
              fill=INK, width=sc(5))
    d.polygon(pts([(ex - 30, eb - 84), (ex + 34, eb - 84), (ex + 66, eb - 140)]),
              fill=BLUE, outline=INK, width=sc(5))
    d.ellipse(box(ex + 56, eb - 152, ex + 84, eb - 124), fill=(255, 255, 255),
              outline=INK, width=sc(4))
    d.rounded_rectangle(box(ex - 116, eb - 40, ex + 116, eb), radius=sc(12),
                        fill=(196, 164, 120), outline=INK, width=sc(6))
    # leftover noodle box centre-bottom, strands escaping over the rim
    nx, nb = 512, 932
    shadow(img, (nx - 96, nb - 14, nx + 96, nb + 12))
    d = ImageDraw.Draw(img)
    for dx, hh in ((-54, 58), (-20, 82), (16, 70), (52, 50)):
        strand = [(nx + dx + 13 * math.sin(t / 9.0), nb - 96 - t)
                  for t in range(0, hh, 6)]
        d.line(pts(strand), fill=(250, 214, 120), width=sc(11), joint="curve")
    d.polygon(pts([(nx - 88, nb - 104), (nx + 88, nb - 104),
                   (nx + 68, nb - 4), (nx - 68, nb - 4)]),
              fill=(255, 252, 246), outline=INK, width=sc(6))
    d.rectangle(box(nx - 88, nb - 104, nx + 88, nb - 84), fill=CHERRY)
    d.line(pts([(nx - 88, nb - 84), (nx + 88, nb - 84)]), fill=INK, width=sc(4))
    eye(d, nx - 30, nb - 52, 12, look=(0, -5))
    eye(d, nx + 30, nb - 52, 12, look=(0, -5))
    d.arc(box(nx - 16, nb - 40, nx + 16, nb - 14), 15, 165, fill=INK, width=sc(6))
    # chopsticks resting across the top
    d.line(pts([(nx - 104, nb - 132), (nx + 66, nb - 96)]),
           fill=CHOCO, width=sc(9))
    d.line(pts([(nx - 96, nb - 112), (nx + 78, nb - 82)]),
           fill=CHOCO, width=sc(9))
    # cheese wedge sneaking on tiptoe, bottom-right
    wx, wb = 700, 932
    shadow(img, (wx - 90, wb - 14, wx + 120, wb + 12))
    d = ImageDraw.Draw(img)
    d.polygon(pts([(wx - 96, wb - 20), (wx + 110, wb - 20), (wx + 110, wb - 128)]),
              fill=CHEESE, outline=INK, width=sc(6))
    for px, py, r in ((wx + 58, wb - 58, 20), (wx + 88, wb - 96, 14),
                      (wx - 6, wb - 40, 13)):
        d.ellipse(box(px - r, py - r, px + r, py + r),
                  fill=(232, 160, 44), outline=INK, width=sc(4))
    eye(d, wx + 62, wb - 118, 12, look=(-5, -2))
    limb(d, [(wx - 30, wb - 18), (wx - 44, wb + 2)], width=11)
    limb(d, [(wx + 60, wb - 18), (wx + 84, wb + 2)], width=11)
    return d


def main():
    img = Image.new("RGBA", (W, H), NIGHT + (255,))
    d = draw_fridge(img, ImageDraw.Draw(img))
    draw_clock(d, 838, 196)          # 3:00 on the back wall
    d = draw_cake(img, d)
    d = draw_milk(img, d)            # guard + flashlight beam over the cake
    d = draw_pizza_game(img, d)
    # door-frame vignette: dark edges so the lit interior pops
    vig = Image.new("RGBA", img.size, (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.rectangle([0, 0, W, H], fill=(4, 8, 24, 150))
    vd.rounded_rectangle(box(58, 34, 966, 990), radius=sc(46), fill=(0, 0, 0, 0))
    img.alpha_composite(vig.filter(ImageFilter.GaussianBlur(sc(26))))
    out = img.convert("RGB").resize((1024, 1024), Image.LANCZOS)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        out.save(path, optimize=True)
    except OSError:
        path = os.path.join(os.getcwd(), "entry.png")
        out.save(path, optimize=True)
    print(path, out.size, os.path.getsize(path))


if __name__ == "__main__":
    main()
