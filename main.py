#!/usr/bin/env python3
"""One Image: The Penguin on the Night Shift at the Tiny Lighthouse.

Pure-stdlib procedural illustration. A giant (relative to it) sleepy penguin
sits curled around a chest-high tiny lighthouse, one flipper hugging the lamp
like a flashlight, the other holding a steaming cocoa mug, while its warm
beam sweeps over small sleeping boats. No text anywhere.

Rendered with a hand-written scanline rasterizer at 2x supersampling and a
hand-written PNG encoder (zlib + struct). Deterministic, offline.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
SS = 2                      # supersampling factor
CW = W * SS
CH = H * SS

# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def span(self, y, x1, x2, color, alpha=255):
        """Fill horizontal span [x1, x2] on row y (canvas coords)."""
        if y < 0 or y >= self.h:
            return
        if x1 > x2:
            x1, x2 = x2, x1
        x1 = max(0, x1)
        x2 = min(self.w - 1, x2)
        if x1 > x2:
            return
        r, g, b = color
        base = (y * self.w + x1) * 3
        n = x2 - x1 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes((r, g, b)) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)


def S(v):
    return int(round(v * SS))


# ---------------------------------------------------------------- shapes

def ellipse(cv, cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    if rx <= 0 or ry <= 0:
        return
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        if t < -1.0 or t > 1.0:
            continue
        dx = int(rx * math.sqrt(1.0 - t * t))
        cv.span(y, cx - dx, cx + dx, color, alpha)


def circle(cv, cx, cy, r, color, alpha=255):
    ellipse(cv, cx, cy, r, r, color, alpha)


def polygon(cv, pts, color, alpha=255):
    """Scanline polygon fill. pts in image coords."""
    sp = [(S(x), S(y)) for x, y in pts]
    ys = [p[1] for p in sp]
    y0, y1 = max(0, min(ys)), min(cv.h - 1, max(ys))
    n = len(sp)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, yy1 = sp[i]
            x2, yy2 = sp[(i + 1) % n]
            if yy1 == yy2:
                continue
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                nodes.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            cv.span(y, int(round(nodes[i])), int(round(nodes[i + 1])),
                    color, alpha)


def thick_line(cv, x1, y1, x2, y2, width, color, alpha=255):
    """Capsule: circles stamped along the segment."""
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(2.0, width * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(cv, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
               width / 2.0, color, alpha)


def polyline(cv, pts, width, color, alpha=255):
    for i in range(len(pts) - 1):
        thick_line(cv, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                   width, color, alpha)


def arc(cv, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
    """Elliptical arc, angles in degrees (0 = +x, positive = clockwise/down)."""
    steps = max(8, int(abs(a1 - a0) / 4))
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(cv, pts, width, color, alpha)


def rounded_rect(cv, x, y, w, h, r, color, alpha=255):
    polygon(cv, [(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
                 (x + w - r, y + h), (x + r, y + h), (x, y + h - r),
                 (x, y + r)], color, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + w - r, y + h - r), (x + r, y + h - r)):
        circle(cv, cx, cy, r, color, alpha)


def gradient_rows(cv, y_top, y_bot, c_top, c_bot):
    y0, y1 = S(y_top), S(y_bot)
    for y in range(y0, y1):
        t = (y - y0) / max(1, (y1 - y0))
        col = tuple(int(c_top[i] + (c_bot[i] - c_top[i]) * t)
                    for i in range(3))
        cv.span(y, 0, cv.w - 1, col)


def glow(cv, cx, cy, r, color, peak_alpha, steps=64):
    for i in range(steps, 0, -1):
        t = i / steps
        a = int(peak_alpha * (1.0 - t) ** 1.7)
        if a > 0:
            circle(cv, cx, cy, r * t, color, a)


def crescent(cv, cx, cy, r, color, bg=None, alpha=255):
    """True crescent by scanline subtraction, so it sits on any background
    (sky, light beam, or the side of a mug) without a mismatched cut-out."""
    cx, cy, r = S(cx), S(cy), S(r)
    ix, iy, ir = cx + int(r * 0.48), cy - int(r * 0.30), int(r * 0.84)
    for y in range(cy - r, cy + r + 1):
        t = (y - cy) / r
        if abs(t) > 1.0:
            continue
        dx = int(r * math.sqrt(1.0 - t * t))
        x1, x2 = cx - dx, cx + dx
        ti = (y - iy) / ir
        if abs(ti) <= 1.0:
            dxi = int(ir * math.sqrt(1.0 - ti * ti))
            # keep only the part of the outer span left of the inner disc
            x2 = min(x2, ix - dxi)
        if x1 <= x2:
            cv.span(y, x1, x2, color, alpha)


# ---------------------------------------------------------------- palette

SKY_TOP = (10, 18, 52)
SKY_BOT = (38, 74, 116)
SEA_TOP = (24, 70, 104)
SEA_BOT = (8, 30, 58)
INK = (26, 34, 58)          # penguin back / flippers
INK_DARK = (17, 23, 42)
BELLY = (247, 243, 231)
FACE = (250, 246, 236)
BEAK = (245, 150, 48)
BEAK_DARK = (214, 112, 32)
CHEEK = (250, 176, 152)
CAP = (52, 138, 150)
CAP_DARK = (36, 104, 118)
CAP_TRIM = (250, 238, 205)
RED = (214, 70, 62)
RED_DARK = (176, 50, 48)
CREAM = (248, 240, 220)
LAMP = (255, 214, 110)
LAMP_HOT = (255, 244, 196)
BEAM = (255, 205, 105)
ROCK = (52, 62, 88)
ROCK_DARK = (36, 44, 66)
ROCK_LIT = (96, 104, 128)
MUG = (214, 84, 72)
COCOA = (112, 66, 40)
WOOD = (128, 84, 54)
WOOD_DARK = (96, 60, 38)
SAIL = (238, 230, 210)
SAIL_SHADE = (205, 196, 172)


# ---------------------------------------------------------------- scene

def draw_boat(cv, cx, cy, scale, flip=1):
    """Small sleeping sailboat: droopy sail, closed eye on the hull,
    a tiny crescent moon hovering over it instead of any lettering."""
    s = scale
    # crescent moon above (sleep cue, no text)
    crescent(cv, cx + 34 * s * flip, cy - 118 * s, 17 * s,
             (255, 232, 168), (30, 66, 104))
    # mast, leaning sleepily
    top_x = cx + 16 * s * flip
    thick_line(cv, cx, cy - 8 * s, top_x, cy - 96 * s, 7 * s, WOOD_DARK)
    # droopy sail: its outer corner sags and the belly hangs, asleep
    polygon(cv, [(top_x, cy - 94 * s),
                 (cx + 52 * s * flip, cy - 52 * s),
                 (cx + 60 * s * flip, cy - 22 * s),
                 (cx + 34 * s * flip, cy - 10 * s),
                 (cx + 6 * s * flip, cy - 22 * s),
                 (cx + 18 * s * flip, cy - 56 * s)], SAIL)
    polygon(cv, [(top_x, cy - 94 * s),
                 (cx + 30 * s * flip, cy - 44 * s),
                 (cx + 6 * s * flip, cy - 22 * s),
                 (cx + 18 * s * flip, cy - 56 * s)], SAIL_SHADE)
    # little flag drooping at the masthead
    polygon(cv, [(top_x, cy - 96 * s),
                 (top_x + 26 * s * flip, cy - 84 * s),
                 (top_x + 2 * s * flip, cy - 78 * s)], RED)
    # hull
    polygon(cv, [(cx - 66 * s, cy - 14 * s), (cx + 66 * s, cy - 14 * s),
                 (cx + 44 * s, cy + 26 * s), (cx - 44 * s, cy + 26 * s)],
            WOOD)
    polygon(cv, [(cx - 66 * s, cy - 14 * s), (cx + 66 * s, cy - 14 * s),
                 (cx + 60 * s, cy - 2 * s), (cx - 60 * s, cy - 2 * s)],
            WOOD_DARK)
    # closed sleeping eye + tiny smile on the hull
    arc(cv, cx - 18 * s, cy + 6 * s, 13 * s, 9 * s, 15, 165,
        5 * s, (52, 34, 24))
    arc(cv, cx + 22 * s, cy + 8 * s, 10 * s, 7 * s, 20, 150,
        4.5 * s, (52, 34, 24))
    # sleepy ripple rings
    arc(cv, cx, cy + 34 * s, 74 * s, 12 * s, 8, 172, 4 * s,
        (150, 196, 220), 120)
    arc(cv, cx, cy + 46 * s, 96 * s, 14 * s, 20, 160, 4 * s,
        (150, 196, 220), 70)


def draw_scene(cv):
    rng = random.Random(20261227)

    # --- sky & sea ------------------------------------------------------
    gradient_rows(cv, 0, 648, SKY_TOP, SKY_BOT)
    gradient_rows(cv, 648, H, SEA_TOP, SEA_BOT)
    # horizon glow where the beam will land
    glow(cv, 820, 648, 320, (255, 190, 110), 26)

    # stars
    for _ in range(150):
        x = rng.uniform(8, W - 8)
        y = rng.uniform(8, 600)
        r = rng.choice((1.6, 2.0, 2.6, 3.4))
        a = rng.randint(90, 230)
        circle(cv, x, y, r, (240, 244, 255), a)
        if r > 3.0:  # sparkle cross on the brightest
            thick_line(cv, x - 9, y, x + 9, y, 2.2, (240, 244, 255), 90)
            thick_line(cv, x, y - 9, x, y + 9, 2.2, (240, 244, 255), 90)

    # big crescent moon, top-left, with a sleepy closed eye
    crescent(cv, 128, 128, 58, (252, 238, 190), (16, 28, 66))
    arc(cv, 104, 122, 13, 9, 15, 165, 5, (196, 168, 110))
    glow(cv, 128, 128, 130, (252, 238, 190), 34)

    # distant headland silhouette, left only (right stays open for boats)
    polygon(cv, [(0, 648), (0, 606), (90, 588), (210, 610), (290, 648)],
             (22, 44, 76))

    # --- light beam (behind penguin, over sea) --------------------------
    # The lighthouse is chest-high on the penguin, so the lamp sits well
    # below the penguin's chin: the size gag reads at thumbnail scale.
    lamp_x, lamp_y = 548, 528
    # main warm beam sweeping right-down to the sleeping boats: one
    # directional flashlight beam (the penguin aims it), layered
    # wide-to-narrow in six steps so its edges feather, not slice
    for i in range(6):
        t = i / 5.0
        polygon(cv, [(lamp_x, lamp_y - 36 + 24 * t),
                     (1024, 556 + 148 * t),
                     (1024, 962 - 138 * t),
                     (lamp_x, lamp_y + 40 - 26 * t)], BEAM, 12)

    # water sparkle early, so the islet and penguin paint over it cleanly
    for _ in range(90):
        x = rng.uniform(10, W - 10)
        y = rng.uniform(664, 1006)
        ln = rng.uniform(12, 44) * (0.5 + (y - 648) / 376.0)
        warm = x > 560 and abs(y - (660 + (x - 548) * 0.40)) < 130
        col = (255, 214, 140) if warm else (160, 200, 228)
        a = rng.randint(50, 150) if warm else rng.randint(34, 96)
        thick_line(cv, x - ln / 2, y, x + ln / 2, y, 4.5, col, a)

    # --- rocky islet ------------------------------------------------------
    ellipse(cv, 428, 884, 392, 128, ROCK_DARK)
    ellipse(cv, 428, 862, 372, 116, ROCK)
    ellipse(cv, 360, 826, 250, 74, ROCK_LIT, 90)
    for (x, y, rx, ry) in ((150, 880, 70, 30), (700, 896, 86, 34),
                           (560, 928, 110, 30), (250, 930, 96, 28)):
        ellipse(cv, x, y, rx, ry, ROCK_DARK, 160)
    # rock facets and pebbles so the islet is stone, not a plate
    for pts in ([(96, 852), (210, 822), (268, 858), (168, 884)],
                [(640, 820), (748, 842), (720, 884), (624, 868)],
                [(330, 918), (470, 902), (540, 934), (400, 952)]):
        polygon(cv, pts, ROCK_LIT, 54)
    for (x, y, r) in ((128, 902, 13), (188, 926, 9), (706, 922, 12),
                      (762, 886, 9), (96, 862, 8), (664, 852, 8)):
        ellipse(cv, x, y, r * 1.5, r, ROCK_LIT, 110)
    # foam ring where rock meets sea
    arc(cv, 428, 884, 398, 122, 12, 168, 7, (190, 220, 238), 130)
    arc(cv, 428, 900, 430, 128, 24, 156, 5, (190, 220, 238), 70)

    # --- penguin (huge relative to the lighthouse) ------------------------
    # body: a bold dark silhouette, much taller than the lighthouse
    ellipse(cv, 404, 566, 262, 340, INK)
    # warm rim light down the lamp side, as a crescent sliver (no beading)
    ellipse(cv, 404, 566, 262, 340, (255, 205, 130), 52)
    ellipse(cv, 392, 566, 262, 340, INK)
    # belly, kept low so the dark head reads as a penguin's
    ellipse(cv, 404, 676, 172, 212, BELLY)
    ellipse(cv, 404, 646, 146, 178, (252, 249, 240))
    # face patch
    ellipse(cv, 404, 390, 120, 106, FACE)

    # cheeks
    ellipse(cv, 302, 442, 28, 18, CHEEK, 170)
    ellipse(cv, 506, 442, 28, 18, CHEEK, 170)

    # eyes: left one shut, right one heavy-lidded but on duty
    arc(cv, 342, 390, 26, 18, 12, 168, 9, INK_DARK)          # closed
    ellipse(cv, 468, 394, 18, 22, INK_DARK)                  # open eye
    circle(cv, 474, 386, 6, (255, 255, 255))
    # drooping eyelid: just a heavy curved line over the open eye
    arc(cv, 468, 388, 27, 20, 188, 352, 9, INK_DARK)
    # tired brow line over the closed eye
    arc(cv, 342, 358, 29, 15, 205, 335, 7, INK_DARK, 200)

    # beak: small sleepy yawn-ish diamond
    polygon(cv, [(404, 426), (444, 448), (404, 476), (364, 448)], BEAK)
    polygon(cv, [(364, 448), (444, 448), (404, 476)], BEAK_DARK)
    ellipse(cv, 404, 453, 12, 8, (146, 62, 34))              # yawn shadow

    # nightcap: big, tilted, drooping away from the lighthouse (to the
    # left) so its pompom stays visible against the sky. One smooth
    # silhouette polygon, so no stamped-circle beading.
    polygon(cv, [(292, 302), (306, 238), (352, 192), (424, 168),
                 (492, 196), (534, 244), (528, 288), (452, 268),
                 (372, 274), (322, 288)], CAP)
    polygon(cv, [(292, 302), (306, 238), (352, 192), (384, 180),
                 (366, 240), (352, 282), (322, 288)], CAP_DARK)
    # drooping tip curling down on the left
    polygon(cv, [(352, 196), (286, 206), (238, 246), (214, 308),
                 (252, 326), (282, 272), (322, 240), (366, 232)], CAP)
    polygon(cv, [(286, 206), (238, 246), (214, 308), (252, 326),
                 (268, 282), (282, 240)], CAP_DARK)
    circle(cv, 216, 330, 36, CAP_TRIM)                       # pompom
    circle(cv, 203, 316, 13, (255, 250, 235))
    # cap brim band across the forehead, askew
    thick_line(cv, 296, 302, 526, 268, 38, CAP_TRIM)
    # tiny cream stars sprinkled on the cap
    for (sx, sy) in ((408, 216), (462, 240), (372, 252), (318, 238)):
        circle(cv, sx, sy, 6, CAP_TRIM, 190)
        thick_line(cv, sx - 10, sy, sx + 10, sy, 3, CAP_TRIM, 140)
        thick_line(cv, sx, sy - 10, sx, sy + 10, 3, CAP_TRIM, 140)

    # feet, planted either side of the tiny lighthouse (encircling it):
    # flat-bottomed fans with fine toe grooves, not loaves
    for fx in (268, 636):
        polygon(cv, [(fx - 58, 908), (fx - 54, 886), (fx - 30, 874),
                     (fx + 6, 870), (fx + 40, 878), (fx + 57, 892),
                     (fx + 58, 908)], BEAK)
        for tx in (fx - 28, fx + 2, fx + 32):
            polygon(cv, [(tx - 3, 908), (tx, 886), (tx + 3, 908)],
                    BEAK_DARK)

    # left flipper reaching across the belly edge to hold the cocoa mug,
    # dark against the white belly so the hold reads clearly; a curved
    # tapered silhouette, tip landing on the mug's near edge
    polygon(cv, [(302, 588), (262, 610), (230, 656), (212, 714),
                 (220, 762), (246, 734), (262, 672), (288, 624),
                 (314, 604)], INK)
    ellipse(cv, 224, 742, 30, 28, INK)

    # --- tiny lighthouse, chest-high, in front of the penguin -------------
    lh_x = 548
    base_y, top_y = 872, 572          # tower body; lamp sits above top_y
    # warm pool of lamplight on the rock around the tower base
    ellipse(cv, lh_x, 884, 118, 26, (255, 205, 130), 44)
    # tapered tower with red/cream stripes (clipped by hand per band)
    bands = 5
    for i in range(bands):
        t0 = i / bands
        t1 = (i + 1) / bands
        y0 = top_y + (base_y - top_y) * t0
        y1 = top_y + (base_y - top_y) * t1
        hw0 = 44 + 30 * t0
        hw1 = 44 + 30 * t1
        col = RED if i % 2 == 0 else CREAM
        polygon(cv, [(lh_x - hw0, y0), (lh_x + hw0, y0),
                     (lh_x + hw1, y1), (lh_x - hw1, y1)], col)
        # shading on the side away from the lamp glow core
        polygon(cv, [(lh_x + hw0 * 0.45, y0), (lh_x + hw0, y0),
                     (lh_x + hw1, y1), (lh_x + hw1 * 0.45, y1)],
                (30, 34, 60), 46)
    # tiny door + window, warmly lit
    rounded_rect(cv, lh_x - 19, 792, 38, 80, 18, (84, 52, 40))
    circle(cv, lh_x + 9, 838, 4, LAMP)
    rounded_rect(cv, lh_x - 15, 692, 30, 42, 14, LAMP_HOT)
    thick_line(cv, lh_x, 692, lh_x, 734, 4, (120, 84, 52))
    thick_line(cv, lh_x - 15, 713, lh_x + 15, 713, 4, (120, 84, 52))
    # gallery deck + railing
    rounded_rect(cv, lh_x - 62, 558, 124, 18, 8, INK_DARK)
    for rx in range(-54, 55, 18):
        thick_line(cv, lh_x + rx, 558, lh_x + rx, 536, 5, INK_DARK)
    thick_line(cv, lh_x - 58, 536, lh_x + 58, 536, 6, INK_DARK)
    # lamp room: glass, glowing core, roof (lamp centre = lamp_y)
    glow(cv, lh_x, lamp_y, 138, LAMP, 88)
    rounded_rect(cv, lh_x - 40, 486, 80, 74, 10, (255, 226, 150))
    circle(cv, lh_x, lamp_y, 29, LAMP_HOT)
    circle(cv, lh_x, lamp_y, 16, (255, 255, 244))
    for mx in (-40, -14, 14, 40):                            # mullions
        thick_line(cv, lh_x + mx, 490, lh_x + mx, 558, 6, INK_DARK)
    thick_line(cv, lh_x - 42, 490, lh_x + 42, 490, 7, INK_DARK)
    polygon(cv, [(lh_x - 56, 490), (lh_x + 56, 490), (lh_x, 430)], RED_DARK)
    circle(cv, lh_x, 426, 9, RED_DARK)

    # right flipper hugging / cranking the lamp like a flashlight:
    # one tapered silhouette from the penguin's shoulder, wrapping around
    # the lamp room's side while leaving the glowing glass uncovered,
    # its tip curled over the roof edge as if winding the lamp up
    polygon(cv, [(572, 668), (636, 646), (684, 596), (682, 526),
                 (650, 478), (604, 458), (566, 466), (574, 494),
                 (612, 500), (636, 532), (632, 592), (596, 628)],
            INK)
    ellipse(cv, 652, 560, 34, 62, INK)

    # --- cocoa mug in the left flipper ------------------------------------
    mug_x, mug_y = 178, 756
    # steam curls: thin, soft, gently waving (not crossed sticks)
    for dx, ph in ((-24, 0.0), (2, 1.6), (26, 3.1)):
        pts = []
        for i in range(25):
            t = i / 24.0
            pts.append((mug_x + dx + 10 * math.sin(ph + t * 4.4),
                        mug_y - 48 - t * 96))
        polyline(cv, pts, 6, (176, 198, 222))
    # handle
    arc(cv, mug_x - 56, mug_y + 6, 30, 34, 80, 290, 15, MUG)
    # mug body
    rounded_rect(cv, mug_x - 52, mug_y - 42, 104, 96, 20, MUG)
    polygon(cv, [(mug_x + 18, mug_y - 42), (mug_x + 52, mug_y - 42),
                 (mug_x + 52, mug_y + 54), (mug_x + 18, mug_y + 54)],
            (30, 34, 60), 40)
    ellipse(cv, mug_x, mug_y - 42, 52, 15, COCOA)           # cocoa surface
    ellipse(cv, mug_x - 12, mug_y - 45, 20, 6, (150, 98, 62))
    circle(cv, mug_x + 18, mug_y - 46, 10, (252, 246, 236))  # marshmallow
    # tiny crescent on the mug (picture, not text)
    crescent(cv, mug_x - 4, mug_y + 8, 17, (255, 232, 168), MUG)
    # flipper tip curling over the mug's near edge
    ellipse(cv, mug_x + 46, mug_y + 2, 22, 30, INK)
    ellipse(cv, mug_x + 40, mug_y + 34, 18, 22, INK)

    # --- sleeping boats in the beam ---------------------------------------
    draw_boat(cv, 700, 706, 0.55, flip=1)
    draw_boat(cv, 812, 756, 1.0, flip=1)
    draw_boat(cv, 928, 862, 0.78, flip=-1)

    # golden shimmer on the water in front of the islet, under the lamp
    for i in range(13):
        y = 952 + i * 5
        wdt = 44 + i * 7 + rng.uniform(-16, 16)
        thick_line(cv, lh_x - wdt / 2 + rng.uniform(-10, 10), y,
                   lh_x + wdt / 2 + rng.uniform(-10, 10), y, 4,
                   (255, 214, 140), max(30, 120 - i * 7))


# ---------------------------------------------------------------- output

def downsample(cv):
    """Box-average the supersampled canvas down to W x H."""
    out = bytearray(W * H * 3)
    src = cv.px
    sw = cv.w
    for y in range(H):
        row0 = (2 * y) * sw * 3
        row1 = (2 * y + 1) * sw * 3
        dst = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = dst + 3 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] +
                          src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] +
                          src[i1 + 2] + src[i1 + 5]) >> 2
    return out


def encode_png(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def output_path():
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        os.makedirs(env, exist_ok=True)
        return os.path.join(env, "entry.png")
    if os.path.isdir("/output") and os.access("/output", os.W_OK):
        return "/output/entry.png"
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "entry.png")


def main():
    cv = Canvas(CW, CH)
    draw_scene(cv)
    png = encode_png(downsample(cv), W, H)
    path = output_path()
    with open(path, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes)" % (path, len(png)))


if __name__ == "__main__":
    main()
