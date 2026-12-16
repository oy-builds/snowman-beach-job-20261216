#!/usr/bin/env python3
"""Snowman on his first beach job: the melting ice cream seller.

Deterministic, program-drawn 1024x1024 PNG. No randomness, no assets,
no text, and NO third-party imports: the grader image is bare
python3.13, so this file carries its own tiny rasterizer (scanline
polygon / ellipse / thick-line fills on a bytearray canvas) and its
own PNG encoder (zlib + struct from the standard library). Drawn at
2x and box-downscaled for smooth children's-book edges.

The gag, in one glance: a proud snowman ice-cream seller stands in
full sun -- his beach umbrella's shade lands beside him, his buttons
are sliding down his slumping belly, and he is melting into a puddle
where a crab is happily taking a bath -- yet he holds his cone high
and grins.
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
INK = (38, 52, 84)    # soft navy outline


def P(v):
    return v * S


def box(x0, y0, x1, y1):
    return [P(x0), P(y0), P(x1), P(y1)]


# ---------------------------------------------------------------------
# Tiny rasterizer. Canvas is an RGB bytearray; every primitive fills
# horizontal spans, so shapes are scanline rasterized deterministically.
# ---------------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + 3 * n] = bytes(color) * n

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.h - 1, int(math.ceil(max(ys))))
        edges = [(pts[i], pts[(i + 1) % len(pts)])
                 for i in range(len(pts))]
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            xs = []
            for (ax, ay), (bx, by) in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def ellipse_fill(self, x0, y0, x1, y1, color):
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, int(math.floor(y0))),
                       min(self.h - 1, int(math.ceil(y1))) + 1):
            t = (y + 0.5 - cy) / ry
            if -1.0 <= t <= 1.0:
                dx = rx * math.sqrt(1.0 - t * t)
                self.span(y, cx - dx, cx + dx, color)

    def thick_line(self, pts, color, width):
        r = width / 2.0
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln * r, dx / ln * r
            self.polygon([(ax + nx, ay + ny), (bx + nx, by + ny),
                          (bx - nx, by - ny), (ax - nx, ay - ny)], color)
        for x, y in pts:                       # round joints and caps
            self.ellipse_fill(x - r, y - r, x + r, y + r, color)


def arc_points(b, a0, a1):
    cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
    rx, ry = (b[2] - b[0]) / 2.0, (b[3] - b[1]) / 2.0
    steps = max(8, int(abs(a1 - a0) / 4))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
            for i in range(steps + 1)]


class Draw:
    """The handful of drawing verbs the scene below needs."""

    def __init__(self, canvas):
        self.c = canvas

    def ellipse(self, b, fill=None, outline=None, width=1):
        if outline:
            self.c.ellipse_fill(b[0], b[1], b[2], b[3], outline)
            if fill:
                self.c.ellipse_fill(b[0] + width, b[1] + width,
                                    b[2] - width, b[3] - width, fill)
        elif fill:
            self.c.ellipse_fill(b[0], b[1], b[2], b[3], fill)

    def line(self, pts, fill=INK, width=1, joint=None):
        self.c.thick_line([(float(x), float(y)) for x, y in pts],
                          fill, width)

    def polygon(self, pts, fill=None):
        if fill:
            self.c.polygon([(float(x), float(y)) for x, y in pts], fill)

    def arc(self, b, a0, a1, fill=INK, width=1):
        self.c.thick_line(arc_points(b, a0, a1), fill, width)

    def rectangle(self, b, fill=None, outline=None, width=1):
        if fill:
            for y in range(int(math.ceil(b[1])), int(math.floor(b[3])) + 1):
                self.c.span(y, b[0], b[2], fill)
        if outline:
            self.line([(b[0], b[1]), (b[2], b[1]), (b[2], b[3]),
                       (b[0], b[3]), (b[0], b[1])],
                      fill=outline, width=width)

    def rounded_rectangle(self, b, radius=0, fill=None, outline=None,
                          width=1):
        r = min(radius, (b[2] - b[0]) / 2.0, (b[3] - b[1]) / 2.0)
        pts = []
        for cx, cy, a0 in ((b[2] - r, b[1] + r, -90), (b[2] - r, b[3] - r, 0),
                           (b[0] + r, b[3] - r, 90), (b[0] + r, b[1] + r, 180)):
            for i in range(9):
                a = math.radians(a0 + i * 11.25)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        if fill:
            self.c.polygon(pts, fill)
        if outline:
            self.c.thick_line(pts + [pts[0]], outline, width)

    def pieslice(self, b, a0, a1, fill=None, outline=None, width=1):
        cx, cy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        pts = [(cx, cy)] + arc_points(b, a0, a1)
        if fill:
            self.c.polygon(pts, fill)
        if outline:
            self.c.thick_line(pts + [pts[0]], outline, width)


# ---------------------------------------------------------------------
# Scene helpers (coordinates are in final 1024x1024 space).
# ---------------------------------------------------------------------
def ellipse(d, x0, y0, x1, y1, fill, outline=INK, width=5):
    d.ellipse(box(x0, y0, x1, y1), fill=fill,
              outline=outline, width=P(width) if outline else 1)


def circle(d, cx, cy, r, fill, outline=INK, width=5):
    ellipse(d, cx - r, cy - r, cx + r, cy + r, fill, outline, width)


def line(d, pts, fill=INK, width=6):
    d.line([(P(x), P(y)) for x, y in pts], fill=fill,
           width=P(width), joint="curve")


def poly(d, pts, fill, outline=INK, width=5):
    d.polygon([(P(x), P(y)) for x, y in pts], fill=fill)
    if outline:
        line(d, list(pts) + [pts[0]], fill=outline, width=width)


def arc(d, x0, y0, x1, y1, a0, a1, fill=INK, width=6):
    d.arc(box(x0, y0, x1, y1), a0, a1, fill=fill, width=P(width))


def drop(d, cx, cy, r, fill=(140, 205, 245)):
    """A meltwater droplet: round bottom, pointed top."""
    pts = []
    for i in range(25):
        t = i / 24 * 2 * math.pi
        x = cx + r * math.sin(t) * (0.72 + 0.28 * math.cos(t))
        y = cy - r * math.cos(t) * (1.25 if math.cos(t) > 0 else 0.85)
        pts.append((x, y))
    poly(d, pts, fill, width=4)
    circle(d, cx - r * 0.32, cy + r * 0.25, r * 0.22, (235, 250, 255),
           outline=None)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def star(d, cx, cy, r, fill):
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.46
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(d, pts, fill, width=4)
    circle(d, cx, cy, 4, (214, 96, 52), outline=None)


def shell(d, cx, cy, r):
    d.pieslice(box(cx - r, cy - r, cx + r, cy + r), 180, 360,
               fill=(255, 205, 214), outline=INK, width=P(4))
    for a in (205, 240, 270, 300, 335):
        line(d, [(cx, cy), (cx + r * math.cos(math.radians(a)),
                             cy + r * math.sin(math.radians(a)))],
             fill=(232, 140, 165), width=4)


def background(d):
    # Sky gradient.
    top, low = (92, 190, 240), (205, 240, 252)
    for y in range(0, 470):
        d.rectangle(box(0, y, W, y + 1), fill=lerp(top, low, y / 470))
    # Sun, top right, with triangular rays aimed across the scene.
    sx, sy = 882, 128
    for k in range(12):
        a = k * math.pi / 6 + 0.13
        r0, r1 = 96, 138 if k % 2 == 0 else 120
        wdt = 0.13
        poly(d, [(sx + r0 * math.cos(a - wdt), sy + r0 * math.sin(a - wdt)),
                 (sx + r1 * math.cos(a), sy + r1 * math.sin(a)),
                 (sx + r0 * math.cos(a + wdt), sy + r0 * math.sin(a + wdt))],
             (255, 176, 32), width=4)
    circle(d, sx, sy, 88, (255, 205, 45), width=6)
    circle(d, sx - 30, sy - 26, 30, (255, 226, 110), outline=None)
    # Sun's smug little face: it knows exactly what it is doing.
    arc(d, sx - 48, sy - 34, sx - 8, sy + 2, 200, 340, width=6)
    arc(d, sx + 12, sy - 34, sx + 52, sy + 2, 200, 340, width=6)
    arc(d, sx - 26, sy + 6, sx + 30, sy + 48, 15, 150, width=6)
    # Heat rays beaming down-left onto the snowman.
    for off in (-46, 0, 46):
        x0, y0 = sx - 120 + off, sy + 96
        pts = [(x0 - 26 * i, y0 + 34 * i + (10 if i % 2 else -10))
               for i in range(5)]
        line(d, pts, fill=(255, 150, 30), width=7)
    # Clouds.
    for cx, cy, r in ((150, 118, 52), (205, 100, 66), (262, 122, 48),
                      (520, 84, 40), (566, 70, 50), (612, 88, 36)):
        circle(d, cx, cy, r, (255, 255, 255), outline=None)
    d.rounded_rectangle(box(96, 108, 318, 152), radius=P(22),
                        fill=(255, 255, 255))
    d.rounded_rectangle(box(482, 76, 650, 112), radius=P(18),
                        fill=(255, 255, 255))
    # Distant sailboat.
    poly(d, [(96, 408), (150, 408), (138, 428), (106, 428)], (214, 84, 74))
    poly(d, [(122, 404), (122, 356), (148, 404)], (255, 255, 255), width=4)
    poly(d, [(117, 404), (117, 366), (98, 404)], (255, 214, 90), width=4)
    line(d, [(122, 352), (122, 408)], width=5)
    # Sea with scalloped wavelets.
    d.rectangle(box(0, 438, W, 592), fill=(38, 168, 205))
    d.rectangle(box(0, 438, W, 470), fill=(86, 196, 226))
    for row, yy in enumerate((478, 516, 554)):
        for i in range(9):
            xx = 30 + i * 122 + (58 if row % 2 else 0)
            arc(d, xx, yy, xx + 74, yy + 26, 180, 360,
                fill=(190, 238, 250), width=6)
    # Sand, with a wavy shoreline and foam edge.
    shore = [(x, 588 + 16 * math.sin(x / 130.0)) for x in range(0, W + 1, 16)]
    poly(d, shore + [(W, H), (0, H)], (250, 222, 158), outline=None)
    line(d, shore, fill=(255, 252, 240), width=13)
    line(d, [(x, y + 22) for x, y in shore], fill=(238, 204, 128), width=5)
    # Sand speckles and a few shells / starfish.
    for i in range(70):
        x = (i * 173 + 41) % 1000 + 12
        y = 640 + (i * 97) % 356
        circle(d, x, y, 3.2, (232, 196, 118), outline=None)
    star(d, 932, 972, 28, (255, 138, 84))
    star(d, 948, 700, 22, (255, 170, 92))
    shell(d, 88, 756, 26)
    shell(d, 118, 972, 28)


def umbrella(d):
    """Planted behind him, tilted the wrong way: its shade misses him."""
    # The useless patch of shade, well away from the snowman.
    ellipse(d, 38, 846, 330, 934, (222, 192, 122), outline=None)
    line(d, [(196, 884), (150, 470)], fill=(150, 104, 62), width=11)
    # Striped canopy leaning left.
    cx, cy, rx, ry = 138, 452, 196, 104
    for i in range(8):
        a0 = 180 + i * 22.5
        col = (238, 84, 78) if i % 2 == 0 else (255, 248, 232)
        d.pieslice(box(cx - rx, cy - ry, cx + rx, cy + ry), a0, a0 + 22.5,
                   fill=col, outline=INK, width=P(4))
    # Scalloped rim.
    for i in range(8):
        xx = cx - rx + i * (2 * rx / 8)
        arc(d, xx, cy - 16, xx + 2 * rx / 8, cy + 20, 0, 180, width=5)
    line(d, [(cx, cy - ry), (cx - 8, cy - ry - 34)], width=7)
    circle(d, cx - 9, cy - ry - 40, 10, (238, 84, 78), width=4)


def cart(d):
    """His ice-cream cart, stage right, awning shading the tubs -- not him."""
    # Ground shadow.
    ellipse(d, 688, 884, 990, 936, (226, 196, 128), outline=None)
    # Awning poles and striped awning.
    line(d, [(724, 640), (724, 452)], width=8)
    line(d, [(946, 640), (946, 452)], width=8)
    for i in range(6):
        x0 = 690 + i * 50
        col = (64, 178, 196) if i % 2 == 0 else (255, 250, 238)
        poly(d, [(x0, 452), (x0 + 50, 452), (x0 + 58, 388), (x0 + 8, 388)],
             col, width=4)
        arc(d, x0, 436, x0 + 50, 472, 0, 180, width=4)
    # A scoop emblem on the awning (no text, no logos).
    poly(d, [(820, 442), (852, 442), (836, 482)], (240, 188, 110), width=4)
    circle(d, 836, 428, 24, (255, 150, 178), width=4)
    # Counter box with panel stripes.
    d.rounded_rectangle(box(700, 632, 972, 856), radius=P(18),
                        fill=(255, 251, 242), outline=INK, width=P(6))
    for i in range(5):
        x0 = 724 + i * 48
        d.rounded_rectangle(box(x0, 700, x0 + 30, 824), radius=P(10),
                            fill=(255, 224, 178), outline=(226, 178, 120),
                            width=P(3))
    d.rectangle(box(692, 612, 980, 646), fill=(238, 84, 78), outline=INK,
                width=P(5))
    # Three tubs of scoops on the counter.
    for cx, col in ((756, (255, 150, 178)), (836, (150, 224, 190)),
                    (916, (255, 226, 130))):
        circle(d, cx - 24, 596, 27, col, width=4)
        circle(d, cx + 24, 596, 27, col, width=4)
        circle(d, cx, 574, 30, col, width=4)
        poly(d, [(cx - 40, 606), (cx + 40, 606), (cx + 30, 640),
                 (cx - 30, 640)], (196, 220, 232), width=4)
    # Big spoked wheel and a support leg.
    circle(d, 836, 884, 52, (255, 251, 242), width=7)
    for k in range(6):
        a = k * math.pi / 3
        line(d, [(836, 884), (836 + 46 * math.cos(a), 884 + 46 * math.sin(a))],
             width=5)
    circle(d, 836, 884, 13, (238, 84, 78), width=4)
    line(d, [(724, 856), (712, 918)], width=9)
    line(d, [(946, 856), (958, 918)], width=9)
    # Cone holder with spare cones.
    for i, cx in enumerate((742, 772)):
        poly(d, [(cx - 15, 668), (cx + 15, 668), (cx, 716)],
             (240, 188, 110), width=4)
        line(d, [(cx - 11, 684), (cx + 8, 700)], fill=(198, 140, 70), width=3)
        line(d, [(cx + 11, 684), (cx - 8, 700)], fill=(198, 140, 70), width=3)


def crab(d, cx, cy):
    """Delighted crab bathing in the meltwater puddle, sunglasses on."""
    for sgn in (-1, 1):
        for i in range(3):
            line(d, [(cx + sgn * 34, cy + 8 + i * 4),
                     (cx + sgn * (58 + i * 6), cy + 22 + i * 7)],
                 fill=(232, 96, 62), width=7)
        # Claw raised in celebration.
        line(d, [(cx + sgn * 30, cy - 12), (cx + sgn * 56, cy - 38)],
             fill=(232, 96, 62), width=9)
        circle(d, cx + sgn * 64, cy - 48, 19, (244, 116, 72), width=4)
        poly(d, [(cx + sgn * 64, cy - 66), (cx + sgn * 86, cy - 78),
                 (cx + sgn * 78, cy - 52)], (244, 116, 72), width=4)
    ellipse(d, cx - 46, cy - 30, cx + 46, cy + 30, (248, 128, 80), width=5)
    ellipse(d, cx - 30, cy - 4, cx + 30, cy + 26, (255, 190, 150),
            outline=None)
    # Sunglasses and a grin.
    for sgn in (-1, 1):
        d.rounded_rectangle(box(cx + sgn * 34 - 15, cy - 30,
                                cx + sgn * 34 + 15, cy - 8),
                            radius=P(8), fill=(38, 52, 84))
    line(d, [(cx - 19, cy - 22), (cx + 19, cy - 22)], width=6)
    arc(d, cx - 16, cy - 6, cx + 16, cy + 20, 10, 170, width=5)
    circle(d, cx - 34, cy + 2, 8, (255, 160, 140), outline=None)
    circle(d, cx + 34, cy + 2, 8, (255, 160, 140), outline=None)


def snowman(d):
    cx = 448
    # Meltwater puddle he is dissolving into.
    ellipse(d, cx - 262, 838, cx + 272, 958, (150, 214, 248), width=5)
    ellipse(d, cx - 196, 862, cx + 120, 930, (186, 232, 252), outline=None)
    for xx, yy, rr in ((cx - 232, 892, 34), (cx + 206, 916, 42),
                       (cx - 60, 930, 52)):
        arc(d, xx - rr, yy - rr // 3, xx + rr, yy + rr // 3, 0, 360,
            fill=(240, 252, 255), width=5)
    # Slumping body: a wide, sagging pear, wider than it is tall now.
    body = []
    for i in range(49):
        t = i / 48 * 2 * math.pi
        rx = 196 + 26 * math.sin(t)          # bulges toward the base
        x = cx + rx * math.cos(t)
        y = 712 + 172 * math.sin(t) + (14 if math.sin(t) > 0.6 else 0)
        body.append((x, y))
    poly(d, body, (255, 255, 255), width=6)
    # Melt drips running down his sides into the puddle.
    for dx, ln in ((-178, 84), (-150, 52), (168, 92), (140, 56)):
        x = cx + dx
        line(d, [(x, 760), (x + (8 if dx > 0 else -8), 760 + ln)],
             fill=(170, 222, 250), width=12)
        drop(d, x + (10 if dx > 0 else -10), 772 + ln, 12)
    # Striped vendor apron, slipping sideways as he slumps.
    poly(d, [(cx - 104, 640), (cx + 118, 622), (cx + 148, 828),
             (cx - 128, 846)], (255, 250, 238), width=5)
    for i in range(5):
        x0 = cx - 104 + i * 48
        line(d, [(x0, 640 - i * 4), (x0 - 14, 842 - i * 4)],
             fill=(238, 84, 78), width=17)
    d.rounded_rectangle(box(cx - 46, 756, cx + 52, 822), radius=P(10),
                        fill=(255, 250, 238), outline=INK, width=P(4))
    # A spare mini cone peeking from the apron pocket.
    poly(d, [(cx - 8, 762), (cx + 24, 762), (cx + 8, 800)],
         (240, 188, 110), width=4)
    circle(d, cx + 8, 752, 17, (150, 224, 190), width=4)
    # Coal buttons sliding down his chest in a sad little trail.
    for bx, by, r in ((cx + 8, 596, 13), (cx + 26, 634, 12),
                      (cx + 52, 668, 11)):
        circle(d, bx, by, r, INK, outline=None)

    # Stick arms: left one droops and drips; right one proudly holds
    # the day's special high -- a triple scoop, also melting.
    line(d, [(cx - 168, 656), (cx - 252, 700)], fill=(122, 82, 48), width=13)
    line(d, [(cx - 252, 700), (cx - 292, 668)], fill=(122, 82, 48), width=9)
    line(d, [(cx - 252, 700), (cx - 290, 724)], fill=(122, 82, 48), width=9)
    drop(d, cx - 292, 756, 14)
    drop(d, cx - 254, 786, 11)
    hx, hy = cx + 224, 452                       # raised hand
    line(d, [(cx + 160, 648), (hx - 26, hy + 66)], fill=(122, 82, 48),
         width=13)
    line(d, [(hx - 26, hy + 66), (hx - 4, hy + 34)], fill=(122, 82, 48),
         width=9)
    # The cone, held aloft.
    poly(d, [(hx - 34, hy + 18), (hx + 38, hy + 18), (hx + 2, hy + 118)],
         (240, 188, 110), width=5)
    for i in range(3):
        line(d, [(hx - 26 + i * 6, hy + 44 + i * 24),
                 (hx + 22 - i * 8, hy + 62 + i * 24)],
             fill=(198, 140, 70), width=4)
        line(d, [(hx + 28 - i * 6, hy + 44 + i * 24),
                 (hx - 18 + i * 8, hy + 62 + i * 24)],
             fill=(198, 140, 70), width=4)
    circle(d, hx - 30, hy + 2, 34, (255, 150, 178), width=5)
    circle(d, hx + 34, hy + 2, 34, (150, 224, 190), width=5)
    circle(d, hx + 2, hy - 38, 40, (255, 226, 130), width=5)
    circle(d, hx + 2, hy - 84, 13, (226, 52, 70), width=4)      # cherry
    line(d, [(hx + 6, hy - 94), (hx + 22, hy - 116)],
         fill=(90, 140, 70), width=5)
    # Scoops dripping down the cone onto his twig fingers.
    line(d, [(hx - 44, hy + 22), (hx - 46, hy + 74)],
         fill=(255, 150, 178), width=13)
    drop(d, hx - 46, hy + 92, 12, fill=(255, 150, 178))
    line(d, [(hx + 52, hy + 20), (hx + 54, hy + 58)],
         fill=(150, 224, 190), width=12)
    drop(d, hx + 54, hy + 76, 11, fill=(150, 224, 190))

    # Head, tilted bravely, chin up, already softening at the edges.
    hx2, hy2, hr = cx - 6, 438, 138
    circle(d, hx2, hy2, hr, (255, 255, 255), width=6)
    # A melt drip sliding off his chin and one off his cheek.
    line(d, [(hx2 - 108, hy2 + 66), (hx2 - 116, hy2 + 138)],
         fill=(170, 222, 250), width=15)
    drop(d, hx2 - 117, hy2 + 158, 13)
    # Rosy cheeks, one sliding south.
    circle(d, hx2 - 82, hy2 + 44, 24, (255, 178, 190), outline=None)
    circle(d, hx2 + 88, hy2 + 72, 24, (255, 178, 190), outline=None)
    # Eyes: one bright and proud, one squeezed shut against the glare.
    circle(d, hx2 - 48, hy2 - 26, 13, INK, outline=None)
    circle(d, hx2 - 52, hy2 - 31, 4.5, (255, 255, 255), outline=None)
    arc(d, hx2 + 28, hy2 - 44, hx2 + 78, hy2 - 6, 190, 350, width=8)
    # Determined eyebrows.
    line(d, [(hx2 - 74, hy2 - 56), (hx2 - 28, hy2 - 64)], width=9)
    line(d, [(hx2 + 32, hy2 - 64), (hx2 + 76, hy2 - 56)], width=9)
    # Carrot nose, drooping in the heat.
    poly(d, [(hx2 - 10, hy2 - 6), (hx2 + 122, hy2 + 66), (hx2 + 0, hy2 + 40)],
         (248, 128, 44), width=5)
    line(d, [(hx2 + 42, hy2 + 18), (hx2 + 52, hy2 + 40)],
         fill=(214, 96, 28), width=5)
    line(d, [(hx2 + 80, hy2 + 40), (hx2 + 88, hy2 + 56)],
         fill=(214, 96, 28), width=5)
    drop(d, hx2 + 122, hy2 + 90, 11, fill=(255, 176, 110))
    # Big brave grin of coal pebbles, slightly lopsided.
    for i in range(6):
        a = math.radians(28 + i * 25)
        px = hx2 + 6 + 74 * math.cos(a)
        py = hy2 + 18 + 78 * math.sin(a) + (10 if i > 3 else 0)
        circle(d, px, py, 8.5, INK, outline=None)
    # Sweat / melt drops flying off his head.
    drop(d, hx2 - 158, hy2 - 66, 15)
    drop(d, hx2 - 176, hy2 + 8, 12)
    drop(d, hx2 + 150, hy2 - 96, 13)
    # Paper vendor cap, perched at a jaunty angle, wilting a little.
    poly(d, [(hx2 - 92, hy2 - 96), (hx2 + 96, hy2 - 122),
             (hx2 + 74, hy2 - 176), (hx2 - 66, hy2 - 158)],
         (255, 250, 238), width=5)
    for i in range(4):
        x0 = hx2 - 62 + i * 42
        line(d, [(x0, hy2 - 104 - i * 6), (x0 + 12, hy2 - 162 - i * 4)],
             fill=(64, 178, 196), width=15)
    line(d, [(hx2 - 96, hy2 - 92), (hx2 + 100, hy2 - 118)], width=10)
    # Bow tie at his neck, crisp and professional.
    poly(d, [(cx - 6, 574), (cx - 62, 548), (cx - 62, 602)],
         (226, 52, 70), width=5)
    poly(d, [(cx + 6, 574), (cx + 62, 548), (cx + 62, 602)],
         (226, 52, 70), width=5)
    circle(d, cx, 574, 15, (196, 34, 56), width=4)


def render():
    canvas = Canvas(P(W), P(H), (255, 255, 255))
    d = Draw(canvas)
    background(d)
    umbrella(d)
    cart(d)
    snowman(d)
    crab(d, 600, 942)
    # A gull eyeing the cone from above.
    for gx, gy, gs in ((300, 196, 1.0), (398, 150, 0.7)):
        arc(d, gx - 34 * gs, gy - 16 * gs, gx, gy + 14 * gs, 200, 345,
            fill=(90, 120, 150), width=int(6 * gs) or 3)
        arc(d, gx, gy - 16 * gs, gx + 34 * gs, gy + 14 * gs, 195, 340,
            fill=(90, 120, 150), width=int(6 * gs) or 3)
    return canvas


def downscale(canvas):
    """Box-average the Sx canvas down to W x H RGB bytes."""
    src, sw = canvas.buf, canvas.w
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = r0 + sw * 3
        o = y * W * 3
        for x in range(W):
            i = r0 + 6 * x
            j = r1 + 6 * x
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1]
                          + src[j + 4] + 2) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2]
                          + src[j + 5] + 2) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    data = png_bytes(downscale(render()))
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    print(path)


if __name__ == "__main__":
    main()
