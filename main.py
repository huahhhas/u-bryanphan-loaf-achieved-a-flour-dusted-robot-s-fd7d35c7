#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot hoists its first lopsided sourdough.

Procedural 1024x1024 PNG, Python standard library only. Bold shapes,
one huge hopeful face, one sagging loaf: readable at thumbnail size.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, color, a=1.0):
    if a <= 0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        buf[i], buf[i + 1], buf[i + 2] = color
    else:
        b = 1.0 - a
        buf[i] = clamp(buf[i] * b + color[0] * a)
        buf[i + 1] = clamp(buf[i + 1] * b + color[1] * a)
        buf[i + 2] = clamp(buf[i + 2] * b + color[2] * a)


def span(y, x0, x1, color, a=1.0):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(math.ceil(x0)))
    x1 = min(W - 1, int(math.floor(x1)))
    if x1 < x0:
        return
    if a >= 1.0:
        row = bytes(color) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        buf[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, color, a)


def ellipse(cx, cy, rx, ry, color, a=1.0):
    for y in range(max(0, int(cy - ry)), min(H - 1, int(cy + ry) + 1)):
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        # soft edge: outer 2px at half alpha
        span(y, cx - dx, cx + dx, color, a)


def rellipse(cx, cy, rx, ry, ang, color, a=1.0, shade=None):
    """Rotated ellipse, optional vertical shade fn(u,v)->color override."""
    ca, sa = math.cos(ang), math.sin(ang)
    ext = math.hypot(rx, ry) + 2
    for y in range(max(0, int(cy - ext)), min(H - 1, int(cy + ext) + 1)):
        for x in range(max(0, int(cx - ext)), min(W - 1, int(cx + ext) + 1)):
            dx, dy = x - cx, y - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = u * u + v * v
            if d <= 1.0:
                c = shade(u, v) if shade else color
                edge = min(1.0, (1.0 - math.sqrt(d)) * min(rx, ry) / 2.0 + 0.5)
                blend(x, y, c, a * edge)


def rrect(cx, cy, hw, hh, r, color, a=1.0, ang=0.0, shade=None):
    ca, sa = math.cos(ang), math.sin(ang)
    ext = math.hypot(hw, hh) + 2
    for y in range(max(0, int(cy - ext)), min(H - 1, int(cy + ext) + 1)):
        for x in range(max(0, int(cx - ext)), min(W - 1, int(cx + ext) + 1)):
            dx, dy = x - cx, y - cy
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            qx, qy = abs(u) - (hw - r), abs(v) - (hh - r)
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
            if d <= 0.5:
                c = shade(u / hw, v / hh) if shade else color
                blend(x, y, c, a * min(1.0, 0.5 - d + 0.5))


def capsule(x0, y0, x1, y1, r, color, a=1.0, shade=None):
    ext = r + 2
    vx, vy = x1 - x0, y1 - y0
    L2 = vx * vx + vy * vy or 1
    for y in range(max(0, int(min(y0, y1) - ext)), min(H - 1, int(max(y0, y1) + ext) + 1)):
        for x in range(max(0, int(min(x0, x1) - ext)), min(W - 1, int(max(x0, x1) + ext) + 1)):
            t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / L2))
            d = math.hypot(x - (x0 + t * vx), y - (y0 + t * vy))
            if d <= r + 0.5:
                c = shade(t, d / r) if shade else color
                blend(x, y, c, a * min(1.0, r + 0.5 - d))


def poly(pts, color, a=1.0):
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys)) + 1)):
        nodes = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], color, a)


def arc(cx, cy, rx, ry, a0, a1, r, color, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, color, alpha)
        prev = p


def mix(c0, c1, t):
    return tuple(clamp(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))


def hash2(x, y):
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


# ---------------------------------------------------------------- palette
TEAL_D = (16, 52, 66)
TEAL = (23, 84, 99)
GLOW = (255, 186, 92)
CREAM = (255, 240, 214)
METAL = (168, 216, 214)
METAL_D = (74, 138, 146)
INK = (24, 38, 48)
AMBER = (255, 176, 32)
RED = (214, 64, 52)
RED_D = (158, 38, 36)
CRUST = (214, 138, 54)
CRUST_D = (146, 82, 28)
CRUST_L = (246, 190, 96)
FLOUR = (255, 250, 238)
WOOD = (150, 96, 52)
WOOD_D = (104, 62, 32)
PINK = (255, 138, 128)


def background():
    # analytic warm radial glow + vignette in one pass (fast, no banding)
    for y in range(H):
        t = y / H
        base = mix((13, 44, 58), (38, 102, 104), t) if t < 0.75 else \
            mix((38, 102, 104), (24, 66, 70), (t - 0.75) / 0.25)
        dy = (y - 470) / 560.0
        row = bytearray(W * 3)
        for x in range(W):
            dx = (x - 512) / 580.0
            d2 = dx * dx + dy * dy
            g = max(0.0, 1.0 - d2) ** 1.6 * 0.62
            vig = 1.0 - 0.34 * max(0.0, d2 - 0.55)
            i = x * 3
            row[i] = clamp((base[0] + (255 - base[0]) * g * 0.92) * vig)
            row[i + 1] = clamp((base[1] + (196 - base[1]) * g * 0.72) * vig)
            row[i + 2] = clamp((base[2] + (110 - base[2]) * g * 0.42) * vig)
        buf[y * W * 3:(y + 1) * W * 3] = row
    # hanging bulbs + bokeh
    for bx, by, br in [(120, 96, 26), (905, 82, 22), (838, 190, 13), (178, 205, 12)]:
        capsule(bx, 0, bx, by - br, 3, (10, 34, 42))
        ellipse(bx, by, br * 2.1, br * 2.1, GLOW, 0.16)
        ellipse(bx, by, br, br * 1.15, (255, 224, 150))
        ellipse(bx - br * 0.3, by - br * 0.35, br * 0.32, br * 0.32, (255, 252, 235))
    for i in range(46):
        x = hash2(i, 7) * W
        y = hash2(i, 13) * 620
        r = 3 + hash2(i, 21) * 9
        ellipse(x, y, r, r, (255, 220, 160), 0.10 + hash2(i, 3) * 0.14)
    # back shelf silhouettes (kept quiet, edges only)
    for sx, sy in [(28, 330), (856, 318)]:
        span(sy, sx, sx + 140, (14, 48, 58))
        span(sy + 8, sx, sx + 140, (10, 38, 48))
        for j, (jw, jh, jc) in enumerate([(30, 52, (196, 120, 70)),
                                          (24, 38, (120, 170, 150)),
                                          (34, 60, (220, 170, 90))]):
            jx = sx + 12 + j * 44
            rrect(jx + jw / 2, sy - jh / 2, jw / 2, jh / 2, 7, jc, 0.85)
            span(sy - jh - 7, jx + 3, jx + jw - 3, WOOD_D)
    # counter
    poly([(0, 884), (W, 884), (W, H), (0, H)], (94, 58, 34))
    span(884, 0, W - 1, (196, 138, 80))
    span(892, 0, W - 1, (150, 98, 54))
    for i in range(7):
        y = 918 + i * 16
        span(y, 0, W - 1, (80, 48, 28), 0.55)
    ellipse(512, 910, 360, 34, (40, 22, 12), 0.35)  # hero shadow


def steam(cx, cy, s, flip=1):
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((cx + flip * math.sin(t * 5.2) * 26 * s * (0.4 + t),
                    cy - t * 150 * s))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        capsule(x0, y0, x1, y1, 6 * s, (255, 246, 226), 0.38)


def heart(cx, cy, s, color, a=1.0):
    ellipse(cx - 0.42 * s, cy - 0.25 * s, 0.46 * s, 0.46 * s, color, a)
    ellipse(cx + 0.42 * s, cy - 0.25 * s, 0.46 * s, 0.46 * s, color, a)
    poly([(cx - 0.85 * s, cy - 0.05 * s), (cx + 0.85 * s, cy - 0.05 * s),
          (cx, cy + 0.95 * s)], color, a)


def loaf_and_board():
    ang = math.radians(10)  # board tips down to the right: the joke
    # steam first (behind loaf)
    steam(360, 150, 0.85, 1)
    steam(560, 118, 1.0, -1)
    steam(740, 168, 0.8, 1)
    heart(452, 74, 20, (255, 150, 140), 0.9)
    heart(668, 58, 15, (255, 170, 150), 0.85)

    # board (tilted), drawn before loaf
    rrect(512, 372, 448, 30, 26, WOOD, ang=ang,
          shade=lambda u, v: mix(WOOD, WOOD_D, 0.5 + 0.5 * v))
    rrect(512, 362, 448, 12, 10, (196, 138, 80), 0.9, ang=ang)
    for gx in (-300, -150, 0, 150, 300):  # grain ticks along board
        x = 512 + gx * math.cos(ang)
        y = 372 + gx * math.sin(ang)
        capsule(x - 34 * math.cos(ang), y - 34 * math.sin(ang),
                x + 34 * math.cos(ang), y + 34 * math.sin(ang), 3, WOOD_D, 0.5)

    # ---- the lopsided loaf: huge, sagging over the right edge
    def crust(u, v):
        # golden top -> deep mahogany bottom, darker at the sagging tip
        t = max(0.0, min(1.0, 0.5 + 0.62 * v))
        c = mix(CRUST_L, CRUST, min(1.0, t * 1.6)) if t < 0.62 else \
            mix(CRUST, CRUST_D, (t - 0.62) / 0.38)
        if u > 0.55:
            c = mix(c, CRUST_D, (u - 0.55) * 0.9)
        return c
    # main dome, leaning right
    rellipse(498, 238, 308, 152, math.radians(9), CRUST, shade=crust)
    # sagging blob drooping past the board edge
    rellipse(778, 330, 82, 104, math.radians(24), CRUST,
             shade=lambda u, v: mix(CRUST, CRUST_D, 0.35 + 0.45 * max(0, v)))
    rellipse(826, 414, 44, 56, math.radians(18), CRUST,
             shade=lambda u, v: mix(CRUST, CRUST_D, 0.45 + 0.4 * max(0, v)))
    # pale belly where it stretches
    rellipse(738, 338, 40, 68, math.radians(28), (244, 206, 150), 0.8)
    # flour dusting across the crown (soft white cap, broken edge)
    for i in range(90):
        t = hash2(i, 31)
        x = 250 + t * 500
        y = 150 + hash2(i, 37) * 62 - abs(t - 0.45) * 46
        r = 16 + hash2(i, 41) * 30
        ellipse(x, y, r, r * 0.55, FLOUR, 0.34)
    ellipse(420, 152, 165, 34, FLOUR, 0.38)
    ellipse(620, 188, 115, 28, FLOUR, 0.32)
    # scoring slashes: pale opened cuts with dark rim
    for sx, sy, sa in [(322, 222, -0.5), (466, 196, -0.42), (606, 216, -0.34)]:
        rellipse(sx, sy, 62, 19, sa, CRUST_D, 0.9)
        rellipse(sx, sy - 4, 54, 13, sa, (250, 222, 168))
        rellipse(sx, sy - 7, 44, 6, sa, (255, 240, 200))
    # crust speckle
    for i in range(260):
        x = 210 + hash2(i, 51) * 620
        y = 150 + hash2(i, 53) * 210
        u = (x - 512) / 330
        v = (y - 252) / 128
        if u * u + v * v < 0.92:
            r = 2 + hash2(i, 57) * 4
            ellipse(x, y, r, r * 0.7,
                    CRUST_D if hash2(i, 59) > 0.5 else CRUST_L, 0.35)
    # a brave crumb mid-fall + motion ticks by the sag
    ellipse(872, 512, 15, 12, CRUST_L)
    ellipse(866, 506, 7, 5, FLOUR, 0.8)
    for mx, my in [(918, 330), (932, 396), (922, 462)]:
        capsule(mx, my, mx + 34, my + 14, 6, (255, 226, 170), 0.85)


def robot():
    # ---- raised arms (behind board, hands grip its underside)
    for side in (-1, 1):
        sx, sy = 512 + side * 196, 700          # shoulder
        ex, ey = 512 + side * 300, 540          # elbow out
        hx, hy = 512 + side * 258, 372 + side * 46 + 34  # hand under tilted board
        capsule(sx, sy, ex, ey, 40, METAL_D)
        capsule(sx, sy, ex, ey, 31, METAL)
        capsule(ex, ey, hx, hy, 34, METAL_D)
        capsule(ex, ey, hx, hy, 26, METAL)
        ellipse(ex, ey, 40, 40, METAL_D)
        ellipse(ex, ey, 30, 30, (196, 230, 226))
        ellipse(ex, ey, 12, 12, AMBER)
        # mitten hand + fingers curled under board
        ellipse(hx, hy, 44, 38, METAL_D)
        ellipse(hx, hy - 4, 36, 30, (196, 230, 226))
        for f in (-1, 0, 1):
            capsule(hx + f * 24, hy - 18, hx + f * 26, hy - 48, 11, METAL_D)
            capsule(hx + f * 24, hy - 18, hx + f * 26, hy - 48, 8, (210, 238, 234))
        # flour on hands
        ellipse(hx - 12, hy - 14, 22, 13, FLOUR, 0.85)
        ellipse(hx + 16, hy + 6, 15, 9, FLOUR, 0.7)

    # ---- body: squat tin torso + apron
    rrect(512, 792, 196, 128, 64, METAL_D,
          shade=lambda u, v: mix(METAL, METAL_D, 0.25 + 0.55 * abs(u)))
    # apron
    poly([(408, 706), (616, 706), (648, 918), (376, 918)], CREAM)
    poly([(408, 706), (616, 706), (624, 776), (400, 776)], (255, 248, 232))
    capsule(452, 706, 470, 648, 13, RED)   # straps
    capsule(572, 706, 554, 648, 13, RED)
    span(700, 404, 620, RED)
    for y in range(700, 712):
        span(y, 404, 620, RED)
    heart(512, 812, 52, RED)
    ellipse(496, 790, 16, 10, (255, 170, 160), 0.8)
    # flour handprint on apron
    ellipse(596, 862, 20, 24, FLOUR, 0.9)
    for f in range(4):
        capsule(578 + f * 12, 846, 574 + f * 13, 818, 6, FLOUR, 0.9)
    ellipse(424, 876, 30, 16, FLOUR, 0.75)
    # feet
    ellipse(420, 932, 62, 24, INK)
    ellipse(604, 932, 62, 24, INK)
    ellipse(404, 924, 30, 10, (70, 96, 110))

    # ---- head: the hero. Big rounded tin, cream face plate.
    # ears / side knobs
    for side in (-1, 1):
        ellipse(512 + side * 238, 560, 40, 52, METAL_D)
        ellipse(512 + side * 244, 560, 26, 36, RED)
        ellipse(512 + side * 248, 548, 10, 14, (255, 150, 140))
    # antenna with flour puff + tiny flag of triumph
    capsule(512, 392, 512, 330, 10, METAL_D)
    ellipse(512, 322, 26, 26, AMBER)
    ellipse(503, 313, 10, 10, (255, 236, 180))
    for px, py, pr in [(486, 300, 20), (516, 288, 24), (544, 302, 17)]:
        ellipse(px, py, pr, pr * 0.8, FLOUR, 0.9)
    rrect(512, 566, 238, 188, 92, METAL_D,
          shade=lambda u, v: mix((196, 232, 228), METAL_D,
                                 0.15 + 0.6 * abs(u) ** 1.5 + 0.18 * max(0, v)))
    # face plate
    rrect(512, 578, 196, 146, 76, (30, 52, 66),
          shade=lambda u, v: mix((44, 74, 90), (22, 40, 54), 0.5 + 0.5 * v))
    rrect(512, 578, 196, 146, 76, (255, 255, 255), 0.0)
    # rivets
    for rx, ry in [(322, 440), (702, 440), (322, 700), (702, 700)]:
        ellipse(rx, ry, 9, 9, METAL_D)
        ellipse(rx - 3, ry - 3, 4, 4, (230, 248, 246))

    # eyes: left wide + glowing with pride, right squinting (the brief)
    ellipse(424, 548, 62, 72, AMBER, 0.35)          # glow halo
    ellipse(424, 548, 46, 56, (255, 214, 110))
    ellipse(424, 556, 30, 38, AMBER)
    ellipse(424, 562, 17, 24, (120, 62, 8))
    ellipse(410, 528, 13, 17, (255, 252, 240))
    ellipse(438, 578, 7, 9, (255, 240, 200))
    # squint: happy crescent, thick amber arc + lashes
    arc(606, 556, 52, 40, math.radians(195), math.radians(345), 15, AMBER)
    arc(606, 556, 52, 40, math.radians(210), math.radians(330), 7,
        (255, 226, 150))
    for lx, ly, la in [(552, 532, -0.7), (660, 532, 0.7)]:
        capsule(lx, ly, lx + 26 * math.sin(la), ly - 22, 7, AMBER)
    # raised proud brows (flour-white)
    arc(424, 486, 56, 30, math.radians(200), math.radians(330), 11, FLOUR)
    arc(606, 492, 54, 28, math.radians(205), math.radians(335), 11, FLOUR)
    # cheeks
    ellipse(372, 634, 42, 26, PINK, 0.75)
    ellipse(656, 634, 42, 26, PINK, 0.75)
    # nose rivet
    ellipse(514, 606, 13, 11, (255, 150, 110))
    ellipse(509, 601, 5, 4, (255, 220, 190))
    # open delighted smile with tongue
    rellipse(514, 664, 62, 44, 0, (96, 30, 34))
    rellipse(514, 650, 62, 32, 0, (44, 74, 90))  # carve top -> crescent mouth
    rellipse(514, 680, 36, 20, 0, (255, 128, 128))
    rellipse(514, 690, 36, 12, 0, (230, 96, 104))
    # flour mustache + dusting: lost the fight with the bag
    for side in (-1, 1):
        rellipse(514 + side * 54, 622, 50, 13, side * 0.32, FLOUR, 0.95)
        rellipse(514 + side * 78, 640, 30, 12, side * 0.6, FLOUR, 0.9)
    for i in range(38):
        x = 300 + hash2(i, 61) * 430
        y = 400 + hash2(i, 67) * 330
        # keep the eyes clear
        if math.hypot(x - 424, y - 548) < 78 or math.hypot(x - 606, y - 548) < 74:
            continue
        r = 4 + hash2(i, 71) * 11
        ellipse(x, y, r, r * 0.7, FLOUR, 0.75 + hash2(i, 73) * 0.25)
    ellipse(356, 452, 62, 30, FLOUR, 0.8)   # big splat on forehead corner
    ellipse(676, 466, 48, 24, FLOUR, 0.75)
    ellipse(512, 404, 120, 26, FLOUR, 0.65)  # dusted crown under board
    # sweat-drop of effort, flying
    rellipse(770, 470, 17, 26, 0.5, (150, 220, 245))
    ellipse(762, 458, 6, 9, (240, 252, 255))


def flour_bag_and_props():
    # tipped flour sack, bottom-left, spilling a white puddle
    ellipse(150, 916, 150, 30, FLOUR, 0.95)
    ellipse(268, 926, 90, 20, FLOUR, 0.9)
    poly([(52, 918), (86, 768), (196, 740), (238, 852), (222, 918)],
         (232, 206, 164))
    poly([(86, 768), (196, 740), (208, 800), (96, 826)], (246, 226, 188))
    poly([(52, 918), (86, 768), (120, 762), (104, 918)], (204, 172, 128))
    ellipse(150, 846, 46, 40, RED, 0.92)          # sack label
    ellipse(150, 846, 36, 30, CREAM)
    # wheat stalk on label
    capsule(150, 868, 150, 826, 4, CRUST_D)
    for i in range(4):
        capsule(150, 862 - i * 10, 134, 850 - i * 10, 5, CRUST)
        capsule(150, 862 - i * 10, 166, 850 - i * 10, 5, CRUST)
    ellipse(206, 772, 44, 26, FLOUR)              # flour bursting from mouth
    ellipse(238, 796, 30, 20, FLOUR, 0.95)
    # rolling pin, bottom-right
    capsule(756, 922, 946, 884, 30, (222, 176, 116))
    capsule(756, 922, 946, 884, 30, (0, 0, 0), 0.0)
    capsule(716, 930, 762, 920, 13, WOOD_D)
    capsule(940, 886, 986, 876, 13, WOOD_D)
    ellipse(820, 902, 60, 16, FLOUR, 0.55)
    # scattered flour + sparkles of triumph
    for i in range(90):
        x = hash2(i, 83) * W
        y = 700 + hash2(i, 89) * 300
        r = 2 + hash2(i, 97) * 6
        ellipse(x, y, r, r * 0.7, FLOUR, 0.35 + hash2(i, 101) * 0.45)
    for sx, sy, ss in [(150, 470, 26), (884, 250, 30), (120, 640, 20),
                       (906, 640, 22), (250, 250, 18)]:
        poly([(sx, sy - ss), (sx + ss * 0.28, sy - ss * 0.28),
              (sx + ss, sy), (sx + ss * 0.28, sy + ss * 0.28),
              (sx, sy + ss), (sx - ss * 0.28, sy + ss * 0.28),
              (sx - ss, sy), (sx - ss * 0.28, sy - ss * 0.28)],
             (255, 226, 150), 0.95)


FONT = {
    'L': ["100", "100", "100", "100", "111"],
    'O': ["111", "101", "101", "101", "111"],
    'A': ["010", "101", "111", "101", "101"],
    'F': ["111", "100", "110", "100", "100"],
    'C': ["111", "100", "100", "100", "111"],
    'H': ["101", "101", "111", "101", "101"],
    'I': ["111", "010", "010", "010", "111"],
    'E': ["111", "100", "110", "100", "111"],
    'V': ["101", "101", "101", "101", "010"],
    'D': ["110", "101", "101", "101", "110"],
    '!': ["010", "010", "010", "000", "010"],
    ' ': ["000"] * 5,
}


def sign():
    text = "LOAF ACHIEVED!"
    cell = 9
    tw = len(text) * 4 * cell - cell
    x0 = (W - tw) // 2
    y0 = 954
    rrect(512, y0 + 30, tw // 2 + 44, 42, 18, WOOD_D)
    rrect(512, y0 + 26, tw // 2 + 44, 42, 18, WOOD,
          shade=lambda u, v: mix((176, 118, 66), WOOD, 0.5 + 0.5 * v))
    for n, ch in enumerate(text):
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    px = x0 + (n * 4 + gx) * cell
                    py = y0 + gy * cell
                    for yy in range(py, py + cell - 2):
                        span(yy, px, px + cell - 3, (255, 240, 200))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    loaf_and_board()
    robot()
    flour_bag_and_props()
    sign()
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    n = write_png(out)
    print(f"wrote {out} {n} bytes {W}x{H}")


if __name__ == "__main__":
    main()
