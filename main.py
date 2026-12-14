#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot hoists its first lopsided sourdough.

Stdlib-only procedural PNG (1024x1024). Deterministic.
Writes /output/entry.png (override with ENTRY_OUTPUT for local tests).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor for smooth edges
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, color, alpha=1.0):
    if 0 <= x < SW and 0 <= y < SH and alpha > 0:
        i = (y * SW + x) * 3
        if alpha >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = color
        else:
            buf[i] = clamp(buf[i] * (1 - alpha) + color[0] * alpha)
            buf[i + 1] = clamp(buf[i + 1] * (1 - alpha) + color[1] * alpha)
            buf[i + 2] = clamp(buf[i + 2] * (1 - alpha) + color[2] * alpha)


def lerp(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---- shapes (coordinates in final 1024 space, scaled internally) ----

def rect(x0, y0, x1, y1, color, alpha=1.0):
    xa, xb = max(0, int(x0 * SS)), min(SW, int(x1 * SS))
    if alpha >= 1.0:
        row = bytes(color) * max(0, xb - xa)
        for y in range(max(0, int(y0 * SS)), min(SH, int(y1 * SS))):
            i = (y * SW + xa) * 3
            buf[i:i + len(row)] = row
    else:
        for y in range(int(y0 * SS), int(y1 * SS)):
            for x in range(xa, xb):
                blend(x, y, color, alpha)


def _span(y, xa, xb, color, alpha):
    xa, xb = max(0, xa), min(SW - 1, xb)
    if xb < xa or not (0 <= y < SH):
        return
    if alpha >= 1.0:
        i = (y * SW + xa) * 3
        buf[i:i + (xb - xa + 1) * 3] = bytes(color) * (xb - xa + 1)
    else:
        ia = 1 - alpha
        r, g, b = color[0] * alpha, color[1] * alpha, color[2] * alpha
        i = (y * SW + xa) * 3
        for _ in range(xa, xb + 1):
            buf[i] = int(buf[i] * ia + r)
            buf[i + 1] = int(buf[i + 1] * ia + g)
            buf[i + 2] = int(buf[i + 2] * ia + b)
            i += 3


def _ellipse_rows(cx, cy, rx, ry, rot):
    """Yield (y_pixel, x_start_pixel, x_end_pixel, v_centre) scanline spans."""
    r = max(rx, ry)
    ca, sa = math.cos(rot), math.sin(rot)
    A = (ca / rx) ** 2 + (sa / ry) ** 2
    for y in range(int((cy - r) * SS), int((cy + r) * SS) + 1):
        dy = y / SS - cy
        B = 2 * dy * sa * ca * (1 / rx ** 2 - 1 / ry ** 2)
        C = dy * dy * ((sa / rx) ** 2 + (ca / ry) ** 2) - 1
        disc = B * B - 4 * A * C
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        xa = int((cx + (-B - sq) / (2 * A)) * SS)
        xb = int((cx + (-B + sq) / (2 * A)) * SS)
        yield y, xa, xb, dy * ca / ry


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    for y, xa, xb, _v in _ellipse_rows(cx, cy, rx, ry, rot):
        _span(y, xa, xb, color, alpha)


def ellipse_grad(cx, cy, rx, ry, top, bottom, rot=0.0, alpha=1.0):
    for y, xa, xb, v in _ellipse_rows(cx, cy, rx, ry, rot):
        t = min(1.0, max(0.0, (v + 1) / 2))
        _span(y, xa, xb, lerp(top, bottom, t), alpha)


def ring(cx, cy, rx, ry, width, color, alpha=1.0, a0=0.0, a1=2 * math.pi, rot=0.0):
    steps = max(60, int(max(rx, ry) * 4))
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        px = cx + ex * math.cos(rot) - ey * math.sin(rot)
        py = cy + ex * math.sin(rot) + ey * math.cos(rot)
        ellipse(px, py, width / 2, width / 2, color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    for y in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        fy = y / SS
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= fy < y2) or (y2 <= fy < y1):
                nodes.append(x1 + (fy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for j in range(0, len(nodes) - 1, 2):
            _span(y, int(nodes[j] * SS), int(nodes[j + 1] * SS), color, alpha)


def rrect(x0, y0, x1, y1, rad, color, alpha=1.0):
    rect(x0 + rad, y0, x1 - rad, y1, color, alpha)
    rect(x0, y0 + rad, x1, y1 - rad, color, alpha)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        ellipse(cx, cy, rad, rad, color, alpha)


def line(x1, y1, x2, y2, width, color, alpha=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 1.4))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, color, alpha)


def curve(points, width, color, alpha=1.0):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, color, alpha)


def bez(p0, p1, p2, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]))
    return pts


def sparkle(cx, cy, r, color, alpha=0.95):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
             (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
             (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
             (cx - r * 0.22, cy - r * 0.22)], color, alpha)


def heart(cx, cy, s, color, alpha=0.9):
    ellipse(cx - s * 0.45, cy - s * 0.25, s * 0.55, s * 0.55, color, alpha)
    ellipse(cx + s * 0.45, cy - s * 0.25, s * 0.55, s * 0.55, color, alpha)
    polygon([(cx - s * 0.95, cy), (cx + s * 0.95, cy), (cx, cy + s * 1.15)],
            color, alpha)


# ---- palette ----
CREAM = (255, 243, 214)
PEACH = (255, 205, 155)
WALL_B = (247, 168, 118)
WOOD = (146, 90, 52)
WOOD_D = (110, 64, 36)
WOOD_L = (190, 130, 80)
TEAL = (64, 165, 160)
TEAL_D = (38, 118, 118)
TEAL_L = (140, 220, 205)
METAL = (226, 238, 236)
INK = (43, 52, 64)
FACE = (32, 44, 58)
AMBER = (255, 190, 64)
CRUST_T = (244, 178, 92)
CRUST_B = (176, 96, 38)
CRUST_D = (140, 70, 28)
FLOUR = (255, 252, 244)
APRON = (255, 238, 205)
RED = (219, 84, 72)
PINK = (255, 158, 148)


def background():
    for y in range(SH):
        t = y / SH
        c = lerp(CREAM, WALL_B, t ** 1.25)
        row = bytes(c) * SW
        buf[y * SW * 3:(y + 1) * SW * 3] = row
    # soft sun glow upper left
    for r, a in ((430, 0.10), (320, 0.12), (220, 0.14)):
        ellipse(150, 150, r, r, (255, 236, 180), a)
    # arched window left
    rrect(66, 92, 292, 470, 100, (255, 250, 226), 0.95)
    rrect(84, 110, 274, 452, 84, (255, 224, 160))
    ellipse(150, 205, 52, 52, (255, 196, 92))
    ellipse(150, 205, 38, 38, (255, 220, 130))
    polygon([(84, 452), (84, 360), (160, 300), (230, 356), (274, 330),
             (274, 452)], (242, 170, 104), 0.75)
    line(179, 112, 179, 452, 10, (255, 250, 226), 0.9)
    line(86, 286, 272, 286, 10, (255, 250, 226), 0.9)
    # shelf right with jars
    rect(742, 252, 968, 270, WOOD)
    rect(742, 252, 968, 258, WOOD_L)
    for jx, jc, jh in ((770, (255, 214, 150), 92), (842, (196, 226, 200), 72),
                       (908, (255, 190, 170), 104)):
        rrect(jx, 252 - jh, jx + 52, 252, 12, jc)
        rrect(jx + 4, 252 - jh - 14, jx + 48, 252 - jh + 4, 7, WOOD_D)
        ellipse(jx + 16, 252 - jh + 26, 9, 20, FLOUR, 0.45)
    rect(756, 420, 962, 437, WOOD)
    for jx, jc in ((782, RED), (850, TEAL), (918, AMBER)):
        rrect(jx, 372, jx + 44, 420, 9, jc)
        ellipse(jx + 13, 388, 7, 12, FLOUR, 0.4)
    # bunting across the top
    pts = bez((300, 46), (512, 128), (724, 46), 60)
    curve(pts, 4, WOOD_D, 0.65)
    cols = [RED, AMBER, TEAL, PINK, (150, 196, 120)]
    for i in range(9):
        t = 0.06 + i * 0.11
        x = (1 - t) ** 2 * 300 + 2 * (1 - t) * t * 512 + t * t * 724
        y = (1 - t) ** 2 * 46 + 2 * (1 - t) * t * 128 + t * t * 46
        polygon([(x - 20, y), (x + 20, y + 3), (x, y + 44)], cols[i % 5], 0.92)
    # hanging lamp right
    line(866, 0, 866, 66, 6, WOOD_D)
    polygon([(806, 128), (926, 128), (892, 62), (840, 62)], RED)
    ellipse(866, 132, 60, 13, (255, 214, 130))
    ellipse(866, 150, 90, 40, (255, 224, 150), 0.22)
    # counter
    rect(0, 842, 1024, 1024, WOOD)
    rect(0, 842, 1024, 862, WOOD_L)
    for i, yy in enumerate((896, 946, 994)):
        line(0, yy, 1024, yy + (6 if i % 2 else -4), 4, WOOD_D, 0.45)
    for xx in (120, 360, 640, 880):
        ellipse(xx, 920 + (xx % 50), 42, 7, WOOD_D, 0.28)


def flour_sack():
    # spilled sack, lower left: the scene of the crime
    ellipse(150, 884, 150, 30, (90, 50, 30), 0.30)
    polygon([(78, 856), (96, 716), (196, 700), (228, 856)], (232, 204, 160))
    polygon([(96, 716), (196, 700), (206, 742), (88, 758)], (214, 182, 132))
    ellipse(148, 712, 58, 20, FLOUR)
    ellipse(128, 704, 34, 16, FLOUR)
    polygon([(112, 792), (188, 786), (184, 832), (116, 838)], (255, 246, 226))
    ellipse(150, 810, 17, 13, CRUST_T)          # little loaf stamp
    line(140, 806, 160, 806, 4, CRUST_D, 0.7)
    # spill + footprints of flour
    ellipse(268, 878, 96, 22, FLOUR, 0.92)
    ellipse(330, 902, 58, 15, FLOUR, 0.85)
    for fx, fy, fr in ((392, 926, 0.4), (452, 948, -0.3), (610, 950, 0.3),
                       (672, 928, -0.4)):
        ellipse(fx, fy, 26, 12, FLOUR, 0.55, rot=fr)
    # rolling pin right
    line(776, 884, 946, 852, 34, (222, 178, 124))
    line(748, 890, 782, 883, 15, WOOD_D)
    line(940, 853, 976, 846, 15, WOOD_D)
    ellipse(852, 866, 60, 12, FLOUR, 0.5, rot=-0.18)
    # wheat stalks in a jug, right
    for dx, lean in ((-26, -0.35), (0, -0.05), (26, 0.3)):
        top = (902 + dx + lean * 90, 560)
        curve(bez((902 + dx, 760), (902 + dx + lean * 40, 660), top, 24),
              5, (196, 150, 70))
        for k in range(5):
            gy = top[1] + k * 22
            gx = top[0] - lean * k * 5
            ellipse(gx - 13, gy, 15, 8, (232, 186, 96), 0.95, rot=-0.7)
            ellipse(gx + 13, gy, 15, 8, (240, 198, 110), 0.95, rot=0.7)
    polygon([(856, 756), (948, 756), (934, 864), (870, 864)], TEAL_D)
    polygon([(856, 756), (948, 756), (944, 790), (860, 790)], TEAL)
    ellipse(902, 824, 20, 15, FLOUR, 0.35)


def robot():
    cx = 512
    # ground shadow
    ellipse(cx, 918, 225, 34, (90, 50, 30), 0.32)
    ellipse(cx, 912, 165, 25, (90, 50, 30), 0.25)
    # legs + big shoes
    rrect(cx - 92, 806, cx - 38, 884, 20, TEAL_D)
    rrect(cx + 38, 806, cx + 92, 884, 20, TEAL_D)
    ellipse(cx - 76, 892, 62, 26, RED)
    ellipse(cx + 76, 892, 62, 26, RED)
    ellipse(cx - 96, 882, 26, 12, (255, 170, 150), 0.8)
    ellipse(cx + 56, 882, 26, 12, (255, 170, 150), 0.8)
    ellipse(cx - 60, 900, 30, 9, FLOUR, 0.75)
    ellipse(cx + 92, 902, 26, 8, FLOUR, 0.75)
    # arms raised high, holding the board (drawn before body top)
    curve(bez((cx - 138, 640), (cx - 238, 540), (cx - 218, 392), 40), 46, TEAL_D)
    curve(bez((cx + 138, 640), (cx + 242, 532), (cx + 226, 372), 40), 46, TEAL_D)
    curve(bez((cx - 138, 640), (cx - 238, 540), (cx - 218, 392), 40), 30, TEAL)
    curve(bez((cx + 138, 640), (cx + 242, 532), (cx + 226, 372), 40), 30, TEAL)
    # elbow joints
    ellipse(cx - 214, 516, 27, 27, AMBER)
    ellipse(cx + 220, 506, 27, 27, AMBER)
    ellipse(cx - 214, 516, 13, 13, (255, 220, 140))
    ellipse(cx + 220, 506, 13, 13, (255, 220, 140))
    # body: round belly
    ellipse_grad(cx, 690, 168, 158, TEAL_L, TEAL)
    ellipse(cx - 62, 612, 58, 84, FLOUR, 0.28, rot=0.5)     # sheen
    # apron
    polygon([(cx - 104, 600), (cx + 104, 600), (cx + 128, 820),
             (cx - 128, 820)], APRON)
    ellipse(cx, 820, 128, 26, APRON)
    line(cx - 104, 600, cx + 104, 600, 8, (232, 204, 160))
    # apron straps + bow
    line(cx - 96, 606, cx - 128, 556, 15, APRON)
    line(cx + 96, 606, cx + 128, 556, 15, APRON)
    ellipse(cx - 142, 700, 30, 17, RED, rot=0.6)
    ellipse(cx - 142, 734, 30, 17, RED, rot=-0.6)
    ellipse(cx - 132, 717, 13, 13, (190, 60, 52))
    # pocket with a tiny wheat sprig + spoon
    rrect(cx - 58, 724, cx + 58, 800, 16, (255, 246, 226))
    line(cx - 58, 744, cx + 58, 744, 5, (232, 204, 160))
    heart(cx, 772, 17, RED, 0.9)
    line(cx + 34, 730, cx + 52, 688, 9, WOOD_L)
    ellipse(cx + 55, 680, 13, 17, WOOD_L, rot=0.4)
    # chest light peeking above apron
    ellipse(cx, 578, 17, 17, AMBER)
    ellipse(cx, 578, 9, 9, (255, 232, 170))
    # flour handprints on apron
    for hx, hy in ((cx - 78, 668), (cx + 82, 700)):
        ellipse(hx, hy, 17, 20, FLOUR, 0.85)
        for f in range(4):
            ellipse(hx - 14 + f * 9, hy - 24, 5, 10, FLOUR, 0.85)
    ellipse(cx - 30, 806, 52, 13, FLOUR, 0.7)
    ellipse(cx + 70, 640, 30, 11, FLOUR, 0.6, rot=-0.4)
    # neck
    rrect(cx - 34, 520, cx + 34, 566, 12, TEAL_D)
    # ears / side dials
    ellipse(cx - 158, 452, 30, 42, AMBER)
    ellipse(cx + 158, 452, 30, 42, AMBER)
    ellipse(cx - 158, 452, 15, 24, (255, 220, 140))
    ellipse(cx + 158, 452, 15, 24, (255, 220, 140))
    # head: big friendly dome, tilted with pride
    ellipse_grad(cx, 442, 162, 142, (245, 250, 248), (196, 222, 218))
    ellipse(cx - 66, 366, 62, 40, FLOUR, 0.55, rot=-0.4)
    # antenna with a wheat tuft instead of a ball
    curve(bez((cx + 40, 312), (cx + 66, 262), (cx + 96, 238), 24), 9, TEAL_D)
    for k in range(4):
        gx, gy = cx + 96 + k * 4, 238 - k * 16
        ellipse(gx - 14, gy, 16, 8, (232, 186, 96), rot=-0.8)
        ellipse(gx + 14, gy, 16, 8, (240, 198, 110), rot=0.8)
    ellipse(cx + 40, 314, 15, 15, AMBER)
    # face screen
    rrect(cx - 122, 368, cx + 122, 540, 58, FACE)
    rrect(cx - 122, 368, cx + 122, 540, 58, FACE)
    ellipse(cx - 58, 402, 52, 24, (120, 170, 190), 0.35, rot=-0.35)
    # ONE big glowing eye, squinting with pride (happy half-moon + lid)
    ellipse(cx, 448, 66, 62, (255, 214, 110), 0.35)          # glow
    ellipse(cx, 448, 50, 47, AMBER)
    ellipse(cx, 448, 36, 34, (255, 222, 140))
    ellipse(cx + 4, 452, 17, 20, INK)                        # pupil looking up at loaf
    ellipse(cx + 10, 440, 7, 9, FLOUR)
    # squinting upper lid, proudly lowered
    polygon([(cx - 54, 424), (cx + 54, 414), (cx + 54, 372), (cx - 54, 372)], FACE)
    curve(bez((cx - 52, 426), (cx, 408), (cx + 52, 416), 30), 9, INK)
    # raised proud brow
    curve(bez((cx - 58, 392), (cx - 6, 372), (cx + 56, 386), 30), 10, FLOUR, 0.9)
    # tiny open smile under the eye
    ellipse(cx, 516, 26, 17, (255, 190, 150))
    ellipse(cx, 510, 26, 12, FACE)
    curve(bez((cx - 30, 502), (cx, 528), (cx + 30, 502), 30), 8, AMBER)
    # rosy cheeks, one dusted white
    ellipse(cx - 88, 500, 24, 15, PINK, 0.85)
    ellipse(cx + 88, 500, 24, 15, PINK, 0.85)
    ellipse(cx + 92, 492, 20, 12, FLOUR, 0.8)
    # flour dusted all over the face + head
    for fx, fy, fr in ((cx - 118, 352, 34), (cx - 84, 330, 24), (cx + 118, 366, 28),
                       (cx + 132, 420, 20), (cx - 140, 430, 18), (cx - 30, 318, 22),
                       (cx + 66, 330, 18)):
        ellipse(fx, fy, fr, fr * 0.62, FLOUR, 0.92)
    for fx, fy in ((cx - 104, 470), (cx - 96, 486), (cx + 108, 462),
                   (cx + 60, 540), (cx - 66, 544)):
        ellipse(fx, fy, 9, 7, FLOUR, 0.85)
    # a flour moustache it hasn't noticed
    ellipse(cx - 26, 492, 28, 10, FLOUR, 0.95, rot=0.25)
    ellipse(cx + 26, 492, 28, 10, FLOUR, 0.95, rot=-0.25)


def loaf_and_board():
    cx = 512
    # tilted wooden board hoisted overhead
    board = [(cx - 268, 368), (cx + 282, 318), (cx + 292, 356), (cx - 256, 408)]
    polygon(board, WOOD)
    polygon([(cx - 268, 368), (cx + 282, 318), (cx + 286, 334),
             (cx - 262, 384)], WOOD_L)
    for t in (0.25, 0.55, 0.82):
        x1 = cx - 262 + t * 548
        line(x1, 372 - t * 48, x1 + 8, 398 - t * 48, 4, WOOD_D, 0.5)
    ellipse(cx - 40, 366, 120, 12, FLOUR, 0.55, rot=-0.09)
    # the hilariously lopsided sourdough: tall proud left, sagging right
    # shadow on board
    ellipse(cx + 6, 348, 228, 26, (90, 50, 30), 0.35, rot=-0.06)
    # main dome, leaning
    ellipse_grad(cx - 28, 252, 218, 118, CRUST_T, CRUST_B, rot=-0.10)
    # sagging lobe sliding off to the right, drooping over the board edge
    ellipse_grad(cx + 168, 300, 104, 82, (238, 164, 82), CRUST_D, rot=0.35)
    ellipse_grad(cx + 216, 348, 52, 62, (232, 152, 72), CRUST_D, rot=0.2)
    ellipse(cx + 228, 402, 26, 34, CRUST_B)                  # drip of dough
    ellipse(cx + 232, 436, 13, 16, CRUST_T)
    # proud tall peak on the left
    ellipse_grad(cx - 150, 196, 96, 84, (250, 192, 106), (206, 122, 52), rot=-0.25)
    # crust shading + toasted patches
    ellipse(cx - 120, 300, 120, 44, CRUST_D, 0.35, rot=-0.1)
    ellipse(cx + 40, 180, 90, 34, (255, 214, 140), 0.55, rot=-0.15)
    ellipse(cx + 150, 262, 46, 26, CRUST_D, 0.4, rot=0.3)
    # flour dusting on top
    ellipse(cx - 90, 166, 96, 22, FLOUR, 0.55, rot=-0.12)
    ellipse(cx + 60, 180, 66, 17, FLOUR, 0.45, rot=-0.06)
    ellipse(cx - 176, 206, 44, 18, FLOUR, 0.8, rot=-0.3)
    ellipse(cx + 168, 252, 40, 16, FLOUR, 0.55, rot=0.3)
    # scoring slashes (the baker's signature, slightly wobbly)
    for sx, sy, ln in ((cx - 150, 216, 74), (cx - 52, 196, 86), (cx + 52, 204, 78)):
        curve(bez((sx - ln / 2, sy + 12), (sx, sy - 16), (sx + ln / 2, sy + 8), 30),
              13, (255, 236, 196))
        curve(bez((sx - ln / 2, sy + 18), (sx, sy - 8), (sx + ln / 2, sy + 14), 30),
              5, CRUST_D, 0.55)
    # one slash on the sagging lobe, sliding downhill
    curve(bez((cx + 120, 300), (cx + 168, 282), (cx + 214, 306), 24),
          11, (255, 236, 196), 0.9)
    # hands gripping the board edges (over board, under loaf drip)
    for hx, hy in ((cx - 218, 392), (cx + 226, 372)):
        ellipse(hx, hy, 34, 30, TEAL)
        ellipse(hx, hy - 4, 34, 24, TEAL_L, 0.55)
        for f in (-20, -7, 7, 20):
            ellipse(hx + f, hy - 26, 9, 15, TEAL)
            ellipse(hx + f, hy - 34, 7, 8, FLOUR, 0.8)
        ellipse(hx - 8, hy + 8, 16, 10, FLOUR, 0.75)


def foreground():
    # steam hearts + sparkles of triumph
    heart(330, 150, 20, PINK, 0.85)
    heart(700, 120, 16, PINK, 0.8)
    heart(648, 196, 12, (255, 190, 170), 0.8)
    for sx, sy, sr in ((238, 250, 22), (796, 210, 26), (856, 330, 18),
                       (176, 560, 16), (848, 560, 20), (300, 96, 15),
                       (742, 84, 15)):
        sparkle(sx, sy, sr, (255, 214, 110))
    # flour puffs drifting
    for px, py, pr in ((250, 640, 30), (286, 612, 20), (772, 630, 34),
                       (736, 600, 20), (420, 150, 16), (620, 140, 14)):
        ellipse(px, py, pr, pr * 0.66, FLOUR, 0.5)
    # scattered flour dots in the air
    dots = [(210, 480), (300, 420), (720, 440), (810, 480), (380, 300),
            (660, 310), (180, 640), (850, 680), (470, 110), (560, 96)]
    for dx, dy in dots:
        ellipse(dx, dy, 6, 6, FLOUR, 0.8)
    # gentle corner vignette
    for vx, vy in ((0, 0), (1024, 0), (0, 1024), (1024, 1024)):
        ellipse(vx, vy, 300, 300, (140, 80, 40), 0.05)
        ellipse(vx, vy, 190, 190, (140, 80, 40), 0.05)


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            o = (y * W + x) * 3
            n = SS * SS
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    flour_sack()
    robot()
    loaf_and_board()
    foreground()
    path = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    size = write_png(path, downscale())
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
