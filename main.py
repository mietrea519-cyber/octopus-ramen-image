#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A focused octopus chef runs a busy ramen kitchen, drawn entirely with a
small pure-stdlib rasterizer (no Pillow on the grader) and written as a
1024x1024 PNG.  Every one of the eight arms has its own job: lifting
noodles, shaking spice, ladling broth, wiping the counter, straining,
placing an egg, pouring tea and ringing the service bell.
"""

import math
import os
import struct
import zlib

W = H = 1024

# palette ---------------------------------------------------------------
INK = (43, 24, 38)
CORAL = (255, 122, 102)
CORAL_D = (232, 84, 78)
CORAL_L = (255, 170, 146)
CREAM = (255, 243, 214)
WOOD = (146, 84, 48)
WOOD_D = (102, 54, 32)
WOOD_L = (190, 120, 70)
RED = (214, 48, 49)
TEAL = (23, 92, 96)
TEAL_D = (15, 62, 70)
GOLD = (255, 190, 73)
BROTH = (255, 176, 66)
NOODLE = (255, 220, 130)
WHITE = (255, 252, 244)

canvas = bytearray(W * H * 3)


def span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    if alpha >= 255:
        canvas[base:base + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
    else:
        r, g, b = col
        inv = 255 - alpha
        for i in range(base, base + (x1 - x0 + 1) * 3, 3):
            canvas[i] = (r * alpha + canvas[i] * inv) // 255
            canvas[i + 1] = (g * alpha + canvas[i + 1] * inv) // 255
            canvas[i + 2] = (b * alpha + canvas[i + 2] * inv) // 255


def rect(x0, y0, x1, y1, col, alpha=255):
    for y in range(int(y0), int(y1) + 1):
        span(y, x0, x1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, cx - dx, cx + dx, col, alpha)


def circle(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha)


def polygon(pts, col, alpha=255):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], col, alpha)


def bez(p0, p1, p2, t):
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def stroke(points, r0, r1, col, alpha=255):
    """Thick tapered stroke along a quadratic bezier (3 points) or line."""
    if len(points) == 2:
        points = [points[0],
                  ((points[0][0] + points[1][0]) / 2,
                   (points[0][1] + points[1][1]) / 2),
                  points[1]]
    steps = 90
    for i in range(steps + 1):
        t = i / steps
        x, y = bez(*points, t)
        circle(x, y, r0 + (r1 - r0) * t, col, alpha)


def arm(p0, p1, p2):
    stroke([p0, p1, p2], 34, 22, INK)
    stroke([p0, p1, p2], 27, 16, CORAL)
    # pale suckers along the underside
    for i in range(6, 88, 11):
        t = i / 90
        x, y = bez(p0, p1, p2, t)
        circle(x, y + 12 - 6 * t, 6 - 2 * t, CORAL_L)


def arc(cx, cy, rx, ry, a0, a1, r, col, alpha=255):
    steps = 60
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), r, col, alpha)


# tiny 5x7 bitmap font for signage --------------------------------------
FONT = {
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(s, cx, cy, scale, col):
    width = len(s) * 6 * scale - scale
    x = cx - width / 2
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] == "1":
                    rect(x + col_i * scale, cy - 3.5 * scale + row * scale,
                         x + (col_i + 1) * scale - 1,
                         cy - 3.5 * scale + (row + 1) * scale - 1, col)
        x += 6 * scale


def bowl(cx, cy, r, body=RED, rim=CREAM):
    ellipse(cx, cy, r, r * 0.30, INK)
    ellipse(cx, cy - 3, r - 5, r * 0.30 - 4, rim)
    ellipse(cx, cy - 5, r - 16, r * 0.30 - 10, BROTH)
    # noodle swirls, egg, narutomaki, greens
    for dx, dy in [(-0.45, -0.05), (0.0, 0.05), (0.42, -0.08)]:
        arc(cx + dx * r, cy + dy * r, r * 0.20, r * 0.09,
            0.2, 5.6, max(3, r * 0.045), NOODLE)
    ellipse(cx + r * 0.48, cy - r * 0.10, r * 0.20, r * 0.13, WHITE)
    circle(cx + r * 0.48, cy - r * 0.11, r * 0.085, GOLD)
    circle(cx - r * 0.52, cy - r * 0.10, r * 0.13, WHITE)
    arc(cx - r * 0.52, cy - r * 0.10, r * 0.07, r * 0.07, 0, 5.2,
        max(2, r * 0.035), (244, 114, 182))
    for dx in (-0.15, 0.08, 0.25):
        circle(cx + dx * r, cy - r * 0.16, r * 0.05, (74, 160, 84))
    # bowl body: lower half-disc
    for y in range(int(cy), int(cy + r * 0.72)):
        t = (y - cy) / (r * 0.72)
        dx = r * math.sqrt(max(0.0, 1 - t * t * 0.92))
        span(y, cx - dx, cx + dx, body)
    ellipse(cx, cy + r * 0.70, r * 0.34, r * 0.09, INK)
    arc(cx, cy + r * 0.18, r * 0.82, r * 0.30, 0.35, 2.79, 4, CREAM)


def steam(cx, cy, scale=1.0, alpha=78):
    for k, off in enumerate((-44, 0, 44)):
        # two-segment S-curl, thin and translucent so it reads as vapour
        mid = (cx + (off - 30) * scale, cy - 58 * scale)
        stroke([(cx + off * scale, cy), mid,
                (cx + (off + 16) * scale, cy - 104 * scale)],
               8 * scale, 5 * scale, WHITE, alpha)
        stroke([(cx + (off + 16) * scale, cy - 104 * scale),
                (cx + (off + 38) * scale, cy - 138 * scale),
                (cx + (off + 6) * scale, cy - 168 * scale)],
               5 * scale, 3 * scale, WHITE, alpha - 22)


def lantern(cx, cy, col):
    for r, a in [(150, 26), (108, 34), (74, 44)]:
        circle(cx, cy, r, GOLD, a)
    stroke([(cx, 96), (cx, cy - 62)], 4, 4, INK)
    ellipse(cx, cy, 58, 66, INK)
    ellipse(cx, cy, 52, 60, col)
    for dx in (-34, -17, 0, 17, 34):
        arc(cx + dx, cy, 10, 56, -1.35, 1.35, 3, (160, 40, 40), 170)
        arc(cx + dx, cy, 10, 56, 1.79, 4.49, 3, (160, 40, 40), 170)
    ellipse(cx, cy - 62, 24, 9, INK)
    ellipse(cx, cy + 62, 24, 9, INK)
    stroke([(cx, cy + 68), (cx, cy + 104)], 4, 4, GOLD)
    circle(cx, cy + 112, 8, GOLD)


def draw():
    # warm kitchen wall, gradient + panels
    for y in range(H):
        t = y / H
        col = (int(58 + 52 * t), int(30 + 26 * t), int(52 - 14 * t))
        span(y, 0, W - 1, col)
    for x in range(64, W, 128):
        rect(x, 120, x + 5, 800, (0, 0, 0), 42)
    ellipse(512, 470, 470, 430, GOLD, 30)
    ellipse(512, 470, 350, 330, GOLD, 30)

    # shelves with jars and stacked bowls
    for sx in (36, 812):
        rect(sx, 392, sx + 176, 406, WOOD_D)
        rect(sx, 398, sx + 176, 406, WOOD_L)
        for i, jc in enumerate([(214, 120, 60), TEAL, (180, 60, 70)]):
            jx = sx + 34 + i * 56
            rect(jx - 20, 330, jx + 20, 392, INK)
            rect(jx - 16, 334, jx + 16, 390, jc)
            rect(jx - 16, 322, jx + 16, 334, WOOD_D)
            ellipse(jx, 362, 10, 14, CREAM, 200)

    lantern(126, 238, (238, 84, 60))
    lantern(898, 238, (245, 150, 52))

    # noren curtain + sign
    rect(0, 0, W - 1, 104, TEAL_D)
    for i in range(8):
        x = i * 128
        rect(x + 6, 0, x + 122, 118, TEAL)
        circle(x + 64, 118, 58, TEAL)
        circle(x + 64, 58, 26, CREAM, 235)
        circle(x + 64, 58, 15, RED)
    rect(344, 18, 680, 128, INK)
    rect(352, 26, 672, 120, (250, 226, 178))
    rect(362, 36, 662, 110, RED)
    text("RAMEN", 512, 73, 9, CREAM)

    # ---- eight arms, each with a job (drawn behind the head) ----
    arm((350, 430), (230, 300), (196, 196))      # 1 chopsticks / noodles
    arm((330, 540), (190, 520), (128, 452))      # 2 spice shaker
    arm((674, 430), (800, 320), (842, 222))      # 5 strainer
    arm((694, 540), (812, 500), (856, 428))      # 6 tongs with egg
    # arms 3, 4, 7, 8 are drawn later, in front of the apron, so their
    # whole length stays visible down to the counter

    # apron / body behind counter
    polygon([(392, 640), (632, 640), (676, 830), (348, 830)], INK)
    polygon([(402, 648), (622, 648), (662, 824), (362, 824)], TEAL)
    polygon([(402, 648), (512, 730), (622, 648), (600, 640), (512, 700),
             (424, 640)], CREAM)
    rect(452, 742, 572, 812, TEAL_D)                          # apron pocket
    rect(452, 742, 572, 754, CREAM)
    circle(448, 694, 27, CREAM)                               # chest badge
    arc(448, 694, 27, 27, 0, 6.29, 4, INK)
    text("8", 448, 694, 5, RED)
    # lower four arms, in front of the apron
    arm((386, 648), (268, 668), (252, 730))      # 3 ladle in the pot
    arm((404, 716), (392, 786), (428, 812))      # 4 serving a bowl
    arm((638, 648), (776, 628), (838, 678))      # 7 teapot pour
    arm((620, 716), (792, 780), (902, 796))      # 8 service bell

    # ---- head ----
    ellipse(512, 420, 222, 204, INK)
    ellipse(512, 414, 212, 194, CORAL)
    ellipse(442, 330, 120, 84, CORAL_L, 120)
    for sx, sy, sr in [(372, 330, 17), (646, 318, 13), (676, 452, 15),
                       (348, 470, 12), (590, 262, 11)]:
        circle(sx, sy, sr, CORAL_D, 150)

    # hachimaki headband with knot tails
    polygon([(668, 306), (782, 252), (766, 318), (676, 344)], INK)
    polygon([(672, 308), (768, 264), (756, 312), (678, 336)], WHITE)
    polygon([(668, 336), (772, 366), (716, 428), (656, 366)], INK)
    polygon([(672, 340), (756, 366), (714, 412), (664, 360)], CREAM)
    circle(670, 328, 20, WHITE)
    arc(670, 328, 20, 20, 0, 6.29, 4, INK)
    polygon([(308, 336), (330, 262), (512, 224), (694, 262), (716, 336),
             (660, 368), (512, 332), (364, 368)], INK)
    polygon([(320, 330), (340, 270), (512, 234), (684, 270), (704, 330),
             (654, 356), (512, 322), (370, 356)], WHITE)
    circle(512, 288, 40, RED)
    circle(512, 288, 40, INK, 0)
    arc(512, 288, 40, 40, 0, 6.29, 4, INK)

    # focused face
    for ex, look in [(438, -12), (586, -12)]:
        ellipse(ex, 448, 46, 56, INK)
        ellipse(ex, 446, 40, 50, WHITE)
        circle(ex + look, 462, 21, INK)
        circle(ex + look - 7, 453, 7, WHITE)
        circle(ex + look + 8, 470, 4, WHITE)
        # heavy focused eyelid across the top of each eye
        polygon([(ex - 44, 420), (ex + 44, 420), (ex + 40, 402),
                 (ex - 40, 402)], CORAL)
        stroke([(ex - 42, 418), (ex, 428), (ex + 42, 418)], 6, 6, INK)
    stroke([(390, 390), (438, 376), (488, 402)], 12, 10, INK)  # brows
    stroke([(634, 390), (586, 376), (536, 402)], 12, 10, INK)
    ellipse(386, 528, 34, 19, (255, 105, 120), 190)            # cheeks
    ellipse(638, 528, 34, 19, (255, 105, 120), 190)
    # gritted determined grin, one tooth showing
    polygon([(466, 532), (558, 532), (544, 572), (480, 572)], INK)
    polygon([(474, 538), (550, 538), (540, 564), (484, 564)], WHITE)
    stroke([(512, 538), (512, 564)], 4, 4, INK)
    stroke([(476, 551), (548, 551)], 4, 4, INK)
    circle(512, 498, 7, CORAL_D)                               # nose nub

    # ---- props at the arm tips ----
    # 1 chopsticks lifting separated wavy noodle strands from the pot
    for k in range(11):
        x = 142 + k * 11
        sway = 26 if k % 2 else -20
        drop = 452 + (k * 37) % 90
        stroke([(x, 176), (x + sway, 300), (x - sway // 2, drop)],
               4, 3, (232, 170, 70))
        stroke([(x - 2, 176), (x + sway - 2, 300), (x - sway // 2 - 2, drop)],
               2, 2, NOODLE)
    ellipse(196, 172, 62, 26, INK)
    ellipse(196, 168, 58, 23, NOODLE)
    for k in range(5):
        arc(158 + k * 19, 166, 13, 9, 0.2, 5.6, 4, (232, 170, 70))
    stroke([(214, 196), (128, 112)], 8, 4, WOOD_D)   # chopsticks on top
    stroke([(224, 208), (176, 104)], 8, 4, WOOD_D)
    circle(206, 186, 17, CORAL)                      # arm tip gripping them
    arc(206, 186, 17, 17, 0, 6.29, 4, INK)

    # 2 spice shaker + falling specks
    polygon([(104, 452), (152, 452), (160, 392), (96, 392)], INK)
    polygon([(110, 446), (146, 446), (152, 398), (104, 398)], (74, 160, 84))
    rect(102, 378, 154, 394, (190, 190, 200))
    circle(128, 420, 13, CREAM)
    circle(128, 420, 7, RED)
    circle(128, 452, 16, CORAL)
    arc(128, 452, 16, 16, 0, 6.29, 4, INK)
    for dx, dy in [(-30, 40), (0, 58), (30, 42), (-14, 84), (16, 88)]:
        circle(128 + dx, 452 + dy, 5, (120, 220, 130))

    # 5 strainer with noodles
    ellipse(858, 196, 74, 44, INK)
    ellipse(858, 192, 66, 37, (196, 202, 214))
    for k in range(-3, 4):
        stroke([(858 + k * 17, 162), (858 + k * 20, 196),
                (858 + k * 15, 226)], 3, 3, (120, 128, 144))
    ellipse(858, 182, 48, 22, NOODLE)
    stroke([(812, 224), (842, 222)], 9, 9, WOOD_D)

    # 6 tongs holding a halved egg
    stroke([(856, 428), (896, 372)], 6, 4, (170, 176, 190))
    stroke([(848, 438), (876, 378)], 6, 4, (170, 176, 190))
    ellipse(892, 362, 34, 26, WHITE)
    circle(892, 362, 14, GOLD)

    # 7 teapot pouring
    ellipse(880, 690, 62, 50, INK)
    ellipse(880, 686, 55, 44, TEAL)
    polygon([(828, 664), (786, 628), (800, 610), (846, 646)], TEAL)
    arc(934, 682, 26, 32, -1.2, 1.5, 9, INK)
    ellipse(880, 640, 30, 12, TEAL_D)
    circle(880, 630, 10, GOLD)
    stroke([(792, 618), (772, 700), (776, 776)], 6, 4, BROTH, 220)

    # ---- counter ----
    rect(0, 812, W - 1, 1023, WOOD_D)
    for x in range(42, W, 86):
        rect(x, 846, x + 6, 1023, (0, 0, 0), 70)
    rect(0, 788, W - 1, 830, INK)
    rect(0, 794, W - 1, 824, WOOD)
    rect(0, 794, W - 1, 806, WOOD_L)

    # 3 big ramen pot, ladle arm reaching in
    ellipse(238, 800, 148, 42, INK)
    rect(96, 800, 380, 918, (52, 56, 70))
    ellipse(238, 918, 142, 34, (52, 56, 70))
    ellipse(238, 796, 140, 38, (196, 202, 214))
    ellipse(238, 794, 124, 31, BROTH)
    for dx, dy in [(-60, -4), (8, 6), (66, -6)]:
        arc(238 + dx, 794 + dy, 34, 13, 0.2, 5.7, 6, NOODLE)
    stroke([(252, 730), (262, 776)], 9, 7, WOOD_D)             # ladle handle
    ellipse(266, 786, 30, 15, (196, 202, 214))
    rect(96, 848, 380, 862, GOLD)
    circle(238, 884, 17, RED)
    arc(94, 826, 22, 26, 1.2, 4.4, 9, INK)                     # pot handles
    arc(382, 826, 22, 26, -1.2, 1.94, 9, INK)
    circle(256, 724, 17, CORAL)                                # ladle grip
    arc(256, 724, 17, 17, 0, 6.29, 4, INK)
    for bx, by in [(160, 786), (300, 782), (238, 806)]:
        circle(bx, by, 9, CREAM, 190)                          # broth bubbles

    # served bowls on the counter; arm 4 is handing over the small one
    bowl(566, 800, 98)
    bowl(762, 812, 80, body=TEAL)
    bowl(432, 806, 66, body=(180, 60, 70))
    circle(428, 838, 18, CORAL)
    arc(428, 838, 18, 18, 0, 6.29, 4, INK)

    # 8 service bell: a proper gold dome the arm tip is pressing,
    # raised on the counter so the rabbit's ears do not hide it
    ellipse(918, 800, 56, 13, INK)
    for y in range(750, 801):
        t = (800 - y) / 50
        dx = 50 * math.sqrt(max(0.0, 1 - t * t))
        span(y, 918 - dx, 918 + dx, GOLD)
    ellipse(900, 774, 16, 22, (255, 226, 150), 200)
    rect(912, 736, 924, 754, INK)
    circle(918, 732, 11, RED)
    circle(902, 770, 16, CORAL)
    arc(902, 770, 16, 16, 0, 6.29, 4, INK)
    for a in (-1.05, -0.6, 0.6, 1.05):
        stroke([(918 + 66 * math.sin(a), 766 - 34 * math.cos(a)),
                (918 + 88 * math.sin(a), 752 - 50 * math.cos(a))],
               5, 4, GOLD)

    # hungry customers at the counter: a cat and a rabbit, eyes up
    polygon([(66, 918), (84, 850), (126, 896)], INK)           # cat ears
    polygon([(196, 918), (178, 850), (136, 896)], INK)
    polygon([(76, 906), (88, 868), (116, 896)], (244, 150, 90))
    polygon([(186, 906), (174, 868), (146, 896)], (244, 150, 90))
    ellipse(131, 952, 78, 66, INK)
    ellipse(131, 950, 71, 59, (244, 150, 90))
    ellipse(131, 976, 34, 24, CREAM)
    for ex in (104, 158):
        circle(ex, 940, 11, INK)
        circle(ex - 3, 936, 4, WHITE)
    polygon([(124, 962), (138, 962), (131, 971)], RED)
    arc(131, 972, 16, 10, 0.3, 2.8, 4, INK)
    for sx in (-1, 1):
        stroke([(131 + sx * 34, 962), (131 + sx * 72, 954)], 3, 3, INK)
        stroke([(131 + sx * 34, 972), (131 + sx * 70, 976)], 3, 3, INK)
    ellipse(846, 884, 24, 74, INK)                             # rabbit ears
    ellipse(922, 884, 24, 74, INK)
    ellipse(846, 888, 13, 56, (244, 160, 190))
    ellipse(922, 888, 13, 56, (244, 160, 190))
    ellipse(884, 964, 72, 60, INK)
    ellipse(884, 962, 65, 53, (240, 238, 246))
    for ex in (858, 910):
        circle(ex, 952, 10, INK)
        circle(ex - 3, 948, 4, WHITE)
    ellipse(884, 972, 9, 6, (244, 114, 150))
    rect(876, 982, 892, 1002, WHITE)
    stroke([(884, 982), (884, 1002)], 3, 3, INK)
    ellipse(824, 976, 16, 10, (255, 170, 190), 200)
    ellipse(944, 976, 16, 10, (255, 170, 190), 200)

    # sparkles in the lamplight
    for sx, sy, sr in [(286, 240, 13), (742, 196, 11), (96, 640, 10),
                       (946, 540, 12), (640, 150, 9), (380, 158, 9)]:
        polygon([(sx, sy - sr), (sx + sr // 3, sy - sr // 3),
                 (sx + sr, sy), (sx + sr // 3, sy + sr // 3),
                 (sx, sy + sr), (sx - sr // 3, sy + sr // 3),
                 (sx - sr, sy), (sx - sr // 3, sy - sr // 3)], GOLD)

    steam(238, 742, 1.05)
    steam(566, 740, 0.62)
    steam(762, 752, 0.58)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += canvas[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    out_dir = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"))
    print(f"entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
