#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

One original flat-vector picture, drawn by a small deterministic rasterizer
written for this entry (Python standard library only: math, os, struct,
zlib). The scene: a cheerful corgi in a tiny spacesuit floats beside a big
round station window over Earth, slurping instant ramen. The escaped noodles
have formed a Saturn-like orbit ring around the dog, broth droplets drift as
little moons, and its chopsticks chase one runaway noodle loop.

Everything is drawn at 2x and box-downsampled for clean edges. Coordinates
are fixed constants, so every run writes a byte-identical PNG.
"""

import math
import os
import struct
import zlib

W = 1024          # final image size
SS = 2            # supersampling factor
S = W * SS        # drawing buffer size

buf = bytearray(S * S * 3)


def _blend_span(y, x0, x1, rgb, alpha):
    """Fill row y, columns [x0, x1) with rgb at the given alpha (0-255)."""
    if y < 0 or y >= S:
        return
    x0 = max(0, x0)
    x1 = min(S, x1)
    if x1 <= x0:
        return
    base = (y * S + x0) * 3
    if alpha >= 255:
        buf[base:base + (x1 - x0) * 3] = bytes(rgb) * (x1 - x0)
    else:
        ia = 255 - alpha
        r, g, b = rgb
        for i in range(base, base + (x1 - x0) * 3, 3):
            buf[i] = (r * alpha + buf[i] * ia) // 255
            buf[i + 1] = (g * alpha + buf[i + 1] * ia) // 255
            buf[i + 2] = (b * alpha + buf[i + 2] * ia) // 255


def ellipse(cx, cy, rx, ry, rgb, alpha=255, rot=0.0):
    """Filled ellipse, optionally rotated (radians)."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rot == 0.0:
        y0, y1 = int(cy - ry), int(cy + ry) + 1
        for y in range(y0, y1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            _blend_span(y, int(cx - dx), int(cx + dx), rgb, alpha)
    else:
        # Rotated ellipse by scanline: solve the quadratic in dx per row,
        # so translucent fills never stack alpha the way stamping would.
        cr, sr = math.cos(rot), math.sin(rot)
        bound = math.hypot(rx, ry)
        acoef = cr * cr / (rx * rx) + sr * sr / (ry * ry)
        for y in range(int(cy - bound), int(cy + bound) + 1):
            dy = y + 0.5 - cy
            bcoef = 2 * dy * sr * cr * (1.0 / (rx * rx) - 1.0 / (ry * ry))
            ccoef = dy * dy * (sr * sr / (rx * rx)
                               + cr * cr / (ry * ry)) - 1.0
            discr = bcoef * bcoef - 4 * acoef * ccoef
            if discr < 0:
                continue
            root = math.sqrt(discr)
            x0 = cx + (-bcoef - root) / (2 * acoef)
            x1 = cx + (-bcoef + root) / (2 * acoef)
            _blend_span(y, int(x0), int(x1), rgb, alpha)


def disc(cx, cy, r, rgb, alpha=255):
    ellipse(cx, cy, r, r, rgb, alpha)


def ellipse_ring(cx, cy, rx, ry, width, rgb, alpha=255):
    """Ellipse outline of the given stroke width (centred on the edge)."""
    cx, cy, rx, ry, width = cx * SS, cy * SS, rx * SS, ry * SS, width * SS
    orx, ory = rx + width / 2, ry + width / 2
    irx, iry = max(1.0, rx - width / 2), max(1.0, ry - width / 2)
    for y in range(int(cy - ory), int(cy + ory) + 1):
        t = (y + 0.5 - cy) / ory
        if abs(t) >= 1.0:
            continue
        odx = orx * math.sqrt(1.0 - t * t)
        ti = (y + 0.5 - cy) / iry
        if abs(ti) < 1.0:
            idx = irx * math.sqrt(1.0 - ti * ti)
            _blend_span(y, int(cx - odx), int(cx - idx), rgb, alpha)
            _blend_span(y, int(cx + idx), int(cx + odx), rgb, alpha)
        else:
            _blend_span(y, int(cx - odx), int(cx + odx), rgb, alpha)


def polygon(points, rgb, alpha=255):
    """Filled polygon from (x, y) points in final-image coordinates."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _blend_span(y, int(xs[i]), int(xs[i + 1]), rgb, alpha)


def rounded_rect(x, y, w, h, r, rgb, alpha=255):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
              (x + w - r, y + h), (x + r, y + h), (x, y + h - r),
              (x, y + r)], rgb, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        disc(cx, cy, r, rgb, alpha)


def stroke(points, width, rgb, alpha=255):
    """Thick polyline with round joints, stamped as discs along the path."""
    r = width / 2.0
    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, r * 0.45)))
        for j in range(steps + 1):
            t = j / steps
            disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, rgb, alpha)


def bezier(p0, p1, p2, p3, n=60):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
             + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
        y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
             + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
        pts.append((x, y))
    return pts


def wavy(p0, p3, amp, waves, n=70):
    """A wiggly noodle strand from p0 to p3."""
    dx, dy = p3[0] - p0[0], p3[1] - p0[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    pts = []
    for i in range(n + 1):
        t = i / n
        off = amp * math.sin(t * waves * 2 * math.pi) * math.sin(t * math.pi)
        pts.append((p0[0] + dx * t + nx * off, p0[1] + dy * t + ny * off))
    return pts


# ---------------------------------------------------------------- palette
SPACE_TOP = (10, 14, 44)
SPACE_BOT = (30, 38, 92)
STAR = (235, 240, 255)
RIM = (148, 168, 198)
RIM_DARK = (84, 102, 138)
RIM_LIGHT = (198, 214, 236)
SKY = (16, 32, 86)
OCEAN = (46, 128, 220)
OCEAN_DEEP = (28, 92, 186)
LAND = (74, 190, 110)
LAND_DRY = (232, 204, 120)
CLOUD = (245, 250, 255)
ATMO = (140, 220, 255)
FUR = (238, 150, 62)
FUR_DARK = (196, 108, 38)
FUR_LIGHT = (252, 190, 110)
CREAM = (255, 246, 230)
PINK = (250, 150, 160)
TONGUE = (246, 120, 140)
NOSE = (52, 36, 40)
EYE = (40, 26, 24)
MOUTH = (120, 44, 52)
SUIT = (246, 243, 236)
SUIT_SHADE = (214, 210, 198)
ORANGE = (245, 124, 32)
TEAL = (32, 178, 170)
RED = (228, 60, 60)
YELLOW = (250, 196, 64)
NOODLE = (250, 205, 92)
NOODLE_DARK = (214, 152, 44)
BROTH = (250, 170, 60)
CUP_RED = (222, 52, 52)
CUP_DARK = (172, 34, 40)
WOOD = (146, 96, 52)
OUTLINE = (58, 40, 48)


def background():
    for y in range(S):
        t = y / S
        rgb = tuple(int(SPACE_TOP[i] + (SPACE_BOT[i] - SPACE_TOP[i]) * t)
                    for i in range(3))
        _blend_span(y, 0, S, rgb, 255)
    # Deterministic starfield from a fixed-seed LCG.
    seed = 123456789
    for _ in range(260):
        seed = (1103515245 * seed + 12345) % (1 << 31)
        x = seed % W
        seed = (1103515245 * seed + 12345) % (1 << 31)
        y = seed % W
        seed = (1103515245 * seed + 12345) % (1 << 31)
        r = 1.2 + (seed % 3) * 0.9
        disc(x, y, r, STAR, 120 + seed % 130)
    # A few sparkle crosses.
    for x, y, r in ((120, 120, 13), (905, 150, 11), (860, 830, 12),
                    (150, 880, 10), (950, 480, 9)):
        stroke([(x - r, y), (x + r, y)], 3.4, STAR, 210)
        stroke([(x, y - r), (x, y + r)], 3.4, STAR, 210)
        disc(x, y, 3.4, STAR, 235)


def window():
    cx, cy, r = 318, 352, 296
    # Rim with a soft outer shadow ring.
    disc(cx + 6, cy + 10, r + 26, (6, 8, 30), 160)
    disc(cx, cy, r + 24, RIM_DARK)
    disc(cx, cy, r + 14, RIM)
    disc(cx, cy, r + 2, RIM_LIGHT)
    # Glass: deep sky, then Earth as a big arc rising from the bottom.
    disc(cx, cy, r - 6, SKY)
    # Stars inside the glass (clipped by hand to the circle).
    seed = 987654321
    for _ in range(90):
        seed = (1103515245 * seed + 12345) % (1 << 31)
        x = cx - r + seed % (2 * r)
        seed = (1103515245 * seed + 12345) % (1 << 31)
        y = cy - r + seed % (2 * r)
        if math.hypot(x - cx, y - cy) < r - 18 and y < cy + 60:
            disc(x, y, 1.6, STAR, 200)
    ex, ey, er = cx - 30, cy + 470, 520   # Earth centre far below window
    # Draw Earth clipped to the window by row spans.
    for yy in range(cy - r, cy + r):
        dy = yy - cy
        if abs(dy) >= r - 6:
            continue
        half = math.sqrt((r - 6) ** 2 - dy * dy)
        edy = yy - ey
        if abs(edy) >= er:
            continue
        ehalf = math.sqrt(er * er - edy * edy)
        x0 = max(cx - half, ex - ehalf)
        x1 = min(cx + half, ex + ehalf)
        if x1 > x0:
            _blend_span(yy * SS, int(x0 * SS), int(x1 * SS), OCEAN, 255)
            _blend_span(yy * SS + 1, int(x0 * SS), int(x1 * SS), OCEAN, 255)
    # Continents, clouds and polar cap, kept inside the glass by eye.
    for (x, y, rx, ry, rot, col) in (
            (215, 475, 82, 46, -0.4, LAND), (315, 525, 105, 54, 0.25, LAND),
            (450, 460, 68, 38, 0.5, LAND_DRY), (255, 578, 78, 36, 0.1, LAND),
            (465, 562, 82, 40, -0.3, LAND), (365, 618, 110, 38, 0.0, LAND_DRY)):
        ellipse(x, y, rx, ry, col, 255, rot)
    # Darker green shading tucked under the continent edges.
    for (x, y, rx, ry, rot) in ((240, 498, 58, 30, -0.4), (345, 548, 72, 34, 0.25),
                                (282, 596, 52, 22, 0.1), (488, 582, 56, 26, -0.3)):
        ellipse(x, y, rx, ry, (52, 158, 92), 255, rot)
    for (x, y, rx, ry) in ((235, 438, 58, 15), (385, 488, 76, 17),
                           (285, 548, 64, 15), (472, 522, 54, 14),
                           (350, 600, 82, 16), (185, 522, 42, 12)):
        ellipse(x, y, rx, ry, CLOUD, 175)
    # Atmosphere glow along Earth's limb.
    limb = []
    for i in range(81):
        a = math.radians(205 + i * 1.625)
        px, py = ex + er * math.cos(a), ey + er * math.sin(a)
        if math.hypot(px - cx, py - cy) < r - 16:
            limb.append((px, py))
    stroke(limb, 13, ATMO, 120)
    stroke(limb, 5, (210, 245, 255), 190)
    # Glass sheen.
    ellipse(cx - 118, cy - 158, 118, 44, (255, 255, 255), 40, -0.6)
    ellipse(cx - 152, cy - 104, 58, 20, (255, 255, 255), 32, -0.6)
    # Rim bolts.
    for i in range(12):
        a = i * math.pi / 6 + 0.26
        bx, by = cx + (r + 13) * math.cos(a), cy + (r + 13) * math.sin(a)
        disc(bx, by, 9, RIM_DARK)
        disc(bx - 2, by - 2, 4, RIM_LIGHT)


def noodle_ring(front):
    """The escaped-noodle Saturn ring around the corgi, one half at a time."""
    cx, cy, rx, ry, rot = 575, 545, 445, 148, -0.30
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(161):
        a = i / 160 * 2 * math.pi
        wob = 1.0 + 0.045 * math.sin(a * 9)
        lx, ly = rx * wob * math.cos(a), ry * wob * math.sin(a)
        pts.append((cx + lx * cr - ly * sr, cy + lx * sr + ly * cr,
                    math.sin(a)))
    seg = [p for p in pts if (p[2] > 0) == front]
    path = [(p[0], p[1]) for p in seg]
    if len(path) > 1:
        stroke(path, 30, NOODLE_DARK)
        stroke(path, 21, NOODLE)
        # A second thinner strand hugging the first for a noodly feel.
        inner = []
        for (x, y, s) in seg:
            inner.append((x + (cx - x) * 0.035, y + (cy - y) * 0.10 + 7))
        stroke(inner, 8, (255, 226, 140))


def droplets():
    """Broth moons and toppings drifting in zero gravity."""
    for (x, y, r) in ((205, 700, 17), (880, 330, 14), (935, 640, 19),
                      (120, 430, 12), (760, 150, 13), (300, 150, 11),
                      (660, 905, 15), (180, 810, 13)):
        disc(x, y, r, BROTH)
        disc(x - r * 0.35, y - r * 0.35, r * 0.32, (255, 230, 170))
    # Halved egg floating by.
    ellipse(872, 470, 34, 44, CREAM, 255, 0.5)
    disc(866, 478, 17, (250, 178, 40))
    disc(860, 470, 6, (255, 220, 130))
    # Narutomaki slice with its pink swirl.
    disc(150, 610, 30, CREAM)
    ellipse_ring(150, 610, 17, 17, 7, PINK)
    disc(150, 610, 6, PINK)
    # Green-onion rings.
    for (x, y) in ((905, 770), (240, 250), (700, 210), (95, 720)):
        ellipse_ring(x, y, 11, 11, 6, (96, 205, 110))


def cup():
    """The instant-ramen cup, tilted, noodles escaping upward."""
    cx, cy = 322, 688
    # Body: trapezoid with a darker base band.
    polygon([(cx - 88, cy - 62), (cx + 88, cy - 62), (cx + 66, cy + 86),
             (cx - 66, cy + 86)], CUP_RED)
    polygon([(cx - 76, cy + 34), (cx + 76, cy + 34), (cx + 66, cy + 86),
             (cx - 66, cy + 86)], CUP_DARK)
    # White label band with a wavy noodle squiggle (no tiny text).
    polygon([(cx - 84, cy - 34), (cx + 84, cy - 34), (cx + 79, cy + 22),
             (cx - 79, cy + 22)], CREAM)
    squig = [(cx - 52 + i * 8, cy - 8 + 9 * math.sin(i * 1.4))
             for i in range(14)]
    stroke(squig, 7, CUP_RED)
    disc(cx, cy + 8, 9, ORANGE)
    # Rim and broth surface with a noodle mound.
    ellipse(cx, cy - 62, 92, 26, CUP_DARK)
    ellipse(cx, cy - 64, 84, 21, BROTH)
    for (x, y, rx, ry) in ((cx - 34, cy - 74, 40, 17), (cx + 26, cy - 78, 44, 19),
                           (cx - 2, cy - 88, 38, 16)):
        ellipse(x, y, rx, ry, NOODLE)
    for i in range(5):
        x0 = cx - 56 + i * 27
        stroke(wavy((x0, cy - 72), (x0 + 30, cy - 80), 6, 2, 24), 6,
               NOODLE_DARK)
    # Steam curls (they drift sideways in zero-g, of course).
    for (x, y) in ((cx - 40, cy - 130), (cx + 34, cy - 142)):
        stroke(bezier((x, y + 34), (x - 20, y + 8), (x + 22, y - 12),
                      (x - 6, y - 40), 40), 6, (196, 218, 244))


def corgi():
    """Hero corgi: big cheerful face in a helmet bubble, tiny suit below."""
    hx, hy = 628, 392          # head centre
    # ---- suit body (behind head) ----
    polygon([(520, 560), (736, 560), (772, 800), (484, 800)], SUIT)
    ellipse(628, 800, 144, 46, SUIT)
    ellipse(628, 575, 112, 34, SUIT_SHADE)          # collar shadow
    # Belly shading and orange side stripes.
    ellipse(700, 700, 62, 118, SUIT_SHADE, 120)
    stroke(bezier((512, 590), (492, 690), (492, 760), (512, 812), 40),
           17, ORANGE)
    stroke(bezier((744, 590), (764, 690), (764, 760), (744, 812), 40),
           17, ORANGE)
    # Chest control panel with chunky buttons.
    rounded_rect(566, 618, 124, 96, 18, (58, 72, 96))
    rounded_rect(580, 632, 62, 34, 8, (120, 230, 220))
    stroke([(588, 656), (604, 642), (618, 652), (634, 640)], 5, (20, 90, 90))
    for (x, y, col) in ((662, 642, RED), (662, 672, YELLOW),
                        (592, 688, TEAL), (624, 688, ORANGE),
                        (656, 694, (120, 200, 255))):
        disc(x, y, 11, col)
        disc(x - 3, y - 3, 4, (255, 255, 255), 200)
    # Mission patch: orange disc, white paw.
    disc(532, 648, 27, ORANGE)
    ellipse_ring(532, 648, 27, 27, 5, CREAM)
    ellipse(532, 656, 11, 9, CREAM)
    for dx, dy in ((-13, -6), (-5, -12), (5, -12), (13, -6)):
        disc(532 + dx, 648 + dy, 4.6, CREAM)
    # Belt.
    polygon([(500, 772), (756, 772), (764, 806), (492, 806)], (70, 84, 110))
    rounded_rect(600, 776, 56, 28, 7, YELLOW)
    # ---- stubby legs and boots, kicking in zero-g ----
    stroke([(545, 815), (505, 880)], 58, SUIT)
    stroke([(712, 815), (768, 862)], 58, SUIT)
    ellipse(492, 898, 46, 30, ORANGE, 255, 0.5)
    ellipse(788, 878, 46, 30, ORANGE, 255, -0.4)
    ellipse(478, 888, 20, 13, (255, 170, 90), 255, 0.5)
    ellipse(774, 866, 20, 13, (255, 170, 90), 255, -0.4)
    # Tail nub peeking out.
    disc(478, 742, 30, FUR)
    disc(466, 730, 17, CREAM)
    # ---- left arm reaching for the cup ----
    stroke(bezier((528, 612), (452, 640), (408, 648), (378, 640), 40),
           56, SUIT)
    stroke([(408, 646), (384, 642)], 58, ORANGE)    # cuff
    disc(362, 640, 30, FUR)                          # paw
    for dx, dy in ((-16, -14), (0, -20), (16, -13)):
        disc(362 + dx, 640 + dy, 11, FUR)
    ellipse(362, 648, 15, 11, PINK)                  # paw pad
    # ---- ears (inside the helmet) ----
    for sgn in (-1, 1):
        ex = hx + sgn * 128
        polygon([(ex - 58, hy - 78), (ex + sgn * 26, hy - 218),
                 (ex + 66, hy - 66)], FUR)
        polygon([(ex - 30, hy - 92), (ex + sgn * 18, hy - 178),
                 (ex + 38, hy - 84)], PINK)
    # ---- head ----
    ellipse(hx, hy, 178, 152, FUR)
    ellipse(hx - 120, hy + 62, 66, 58, FUR_LIGHT)   # cheek fluff
    ellipse(hx + 120, hy + 62, 66, 58, FUR_LIGHT)
    # White blaze and muzzle.
    polygon([(hx - 34, hy - 148), (hx + 34, hy - 148), (hx + 58, hy + 30),
             (hx - 58, hy + 30)], CREAM)
    ellipse(hx, hy + 74, 104, 74, CREAM)
    # Blush.
    ellipse(hx - 118, hy + 44, 30, 17, PINK, 150)
    ellipse(hx + 118, hy + 44, 30, 17, PINK, 150)
    # Eyes: big, shiny, glancing down-left at the escaping noodles.
    for sgn in (-1, 1):
        ex, ey = hx + sgn * 76, hy - 18
        ellipse(ex, ey, 27, 34, EYE)
        disc(ex - 9, ey - 13, 10, (255, 255, 255))
        disc(ex + 8, ey + 12, 5, (255, 255, 255), 220)
        # Happy raised brow.
        stroke(bezier((ex - 30, ey - 52), (ex - 8, ey - 68),
                      (ex + 16, ey - 66), (ex + 32, ey - 48), 24),
               9, FUR_DARK)
    # Nose and open smiling mouth with tongue out.
    ellipse(hx, hy + 48, 30, 21, NOSE)
    ellipse(hx - 9, hy + 41, 10, 6, (255, 255, 255), 190)
    polygon([(hx - 52, hy + 82), (hx + 52, hy + 82), (hx + 34, hy + 128),
             (hx - 34, hy + 128)], MOUTH)
    ellipse(hx, hy + 126, 34, 15, MOUTH)
    ellipse(hx + 4, hy + 122, 26, 17, TONGUE)
    stroke([(hx + 4, hy + 108), (hx + 4, hy + 130)], 4, (214, 84, 104))
    # Smile creases.
    stroke(bezier((hx - 58, hy + 74), (hx - 70, hy + 92), (hx - 66, hy + 104),
                  (hx - 54, hy + 110), 20), 6, FUR_DARK)
    stroke(bezier((hx + 58, hy + 74), (hx + 70, hy + 92), (hx + 66, hy + 104),
                  (hx + 54, hy + 110), 20), 6, FUR_DARK)
    # ---- helmet bubble over the head ----
    ellipse_ring(hx, hy - 6, 232, 232, 13, (190, 232, 250), 235)
    ellipse_ring(hx, hy - 6, 232, 232, 4, (255, 255, 255), 200)
    disc(hx, hy - 6, 226, (170, 220, 255), 26)
    ellipse(hx - 122, hy - 152, 82, 32, (255, 255, 255), 58, -0.62)
    ellipse(hx - 164, hy - 98, 36, 14, (255, 255, 255), 46, -0.62)
    # Helmet base ring where it meets the suit.
    ellipse(hx, hy + 196, 150, 34, RIM)
    ellipse(hx, hy + 190, 150, 30, RIM_LIGHT)
    disc(hx - 96, hy + 192, 10, ORANGE)
    disc(hx + 96, hy + 192, 10, TEAL)


def chopsticks_and_slurp():
    """Right paw + chopsticks chasing a runaway loop; slurp strand to mouth."""
    # Slurp: one long wavy strand from the cup up into the mouth.
    strand = wavy((352, 612), (616, 512), 17, 3.2, 90)
    stroke(strand, 15, NOODLE_DARK)
    stroke(strand, 10, NOODLE)
    strand2 = wavy((330, 618), (606, 524), 13, 2.6, 90)
    stroke(strand2, 8, (255, 226, 140))
    # Runaway noodle loop the chopsticks are chasing, left of the face.
    loop = []
    for i in range(81):
        a = i / 80 * 2 * math.pi
        loop.append((408 + 60 * math.cos(a), 474 + 42 * math.sin(a)
                     + 8 * math.sin(a * 3)))
    stroke(loop, 17, NOODLE_DARK)
    stroke(loop, 12, NOODLE)
    # A loose tail trailing from the loop toward the cup.
    tail = wavy((392, 510), (356, 596), 14, 2.2, 60)
    stroke(tail, 13, NOODLE_DARK)
    stroke(tail, 9, NOODLE)
    # Right arm reaching out low, so the sticks pass under the chin
    # instead of across the face.
    stroke(bezier((728, 622), (798, 632), (834, 626), (826, 600), 40),
           56, SUIT)
    stroke([(834, 620), (826, 602)], 58, ORANGE)    # cuff
    # Chopsticks: two long sticks from paw up to the loop's right edge.
    stroke([(818, 588), (470, 494)], 13, WOOD)
    stroke([(826, 612), (478, 528)], 13, (170, 116, 64))
    disc(470, 494, 7, WOOD)
    disc(478, 528, 7, (170, 116, 64))
    # Paw over the sticks with toe beans.
    disc(822, 600, 32, FUR)
    for dx, dy in ((-18, -16), (0, -23), (18, -15)):
        disc(822 + dx, 600 + dy, 12, FUR)
    ellipse(822, 610, 16, 12, PINK)


def draw():
    background()
    window()
    noodle_ring(front=False)     # back half of the orbit, behind the dog
    droplets()
    cup()
    corgi()
    chopsticks_and_slurp()
    noodle_ring(front=True)      # front half sweeps across the suit


def downsample():
    """Box-downsample the 2x buffer to the final 1024x1024 RGB bytes."""
    out = bytearray(W * W * 3)
    for y in range(W):
        r0 = (2 * y) * S * 3
        r1 = r0 + S * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4]
                          + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5]
                          + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rgb = downsample()
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", rgb)
    print("wrote /output/entry.png", size, "bytes")


if __name__ == "__main__":
    main()
