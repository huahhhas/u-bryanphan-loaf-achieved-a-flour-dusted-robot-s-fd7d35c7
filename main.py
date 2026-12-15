#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot hoists its first lopsided sourdough.

Procedural picture generator, Python standard library only. Paints bold,
thumbnail-readable shapes (rotated ellipses, capsules, polygons, bezier
strokes) into a supersampled buffer, box-downsamples to 1024x1024 and
writes a PNG to /output/entry.png (or argv[1] / $ENTRY_OUTPUT locally).
"""
import math
import os
import random
import struct
import sys
import zlib

SS = 2                      # supersampling factor
W = H = 1024
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def blend(px, py, color, alpha):
    if alpha >= 255:
        i = (py * SW + px) * 3
        buf[i], buf[i + 1], buf[i + 2] = color
    elif alpha > 0:
        i = (py * SW + px) * 3
        ia = 255 - alpha
        buf[i] = (color[0] * alpha + buf[i] * ia) // 255
        buf[i + 1] = (color[1] * alpha + buf[i + 1] * ia) // 255
        buf[i + 2] = (color[2] * alpha + buf[i + 2] * ia) // 255


def fill_span(py, xa, xb, color, alpha):
    xa = max(0, xa); xb = min(SW - 1, xb)
    if xb < xa:
        return
    if alpha >= 255:
        i = (py * SW + xa) * 3
        buf[i:(py * SW + xb + 1) * 3] = bytes(color) * (xb - xa + 1)
    elif alpha > 0:
        ia = 255 - alpha
        i = (py * SW + xa) * 3
        for _ in range(xa, xb + 1):
            buf[i] = (color[0] * alpha + buf[i] * ia) // 255
            buf[i + 1] = (color[1] * alpha + buf[i + 1] * ia) // 255
            buf[i + 2] = (color[2] * alpha + buf[i + 2] * ia) // 255
            i += 3


def ellipse(cx, cy, rx, ry, color, alpha=255, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    y0, y1 = max(0, int(cy - ext)), min(SH - 1, int(cy + ext))
    a = (cr / rx) ** 2 + (sr / ry) ** 2
    for py in range(y0, y1 + 1):
        dy = py - cy
        b = 2 * dy * cr * sr * (1 / rx ** 2 - 1 / ry ** 2)
        c = dy * dy * ((sr / rx) ** 2 + (cr / ry) ** 2) - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        xa = int(cx + (-b - sq) / (2 * a))
        xb = int(cx + (-b + sq) / (2 * a))
        fill_span(py, xa, xb, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def rrect(x, y, w, h, r, color, alpha=255):
    x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
    y0, y1 = max(0, int(y)), min(SH - 1, int(y + h))
    for py in range(y0, y1 + 1):
        cy = min(max(py, y + r), y + h - r)
        dy = py - cy
        inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
        fill_span(py, int(x + inset), int(x + w - inset), color, alpha)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(SH - 1, int(max(ys)))
    n = len(pts)
    for py in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay <= py < by) or (by <= py < ay):
                nodes.append(ax + (py - ay) * (bx - ax) / (by - ay))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            fill_span(py, int(nodes[i]), int(nodes[i + 1]), color, alpha)


def capsule(ax, ay, bx, by, r, color, alpha=255):
    ax, ay, bx, by, r = ax * SS, ay * SS, bx * SS, by * SS, r * SS
    x0 = max(0, int(min(ax, bx) - r - 1)); x1 = min(SW - 1, int(max(ax, bx) + r + 1))
    y0 = max(0, int(min(ay, by) - r - 1)); y1 = min(SH - 1, int(max(ay, by) + r + 1))
    dx, dy = bx - ax, by - ay
    ll = dx * dx + dy * dy or 1.0
    for py in range(y0, y1 + 1):
        for px in range(x0, x1 + 1):
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / ll))
            ex, ey = ax + t * dx - px, ay + t * dy - py
            if ex * ex + ey * ey <= r * r:
                blend(px, py, color, alpha)


def stroke(points, r, color, alpha=255):
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        capsule(ax, ay, bx, by, r, color, alpha)


def bezier(p0, p1, p2, p3, r, color, alpha=255, steps=42):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt*mt*t * p1[0] + 3 * mt*t*t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt*mt*t * p1[1] + 3 * mt*t*t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    stroke(pts, r, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, r, color, alpha=255, steps=36):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
    stroke(pts, r, color, alpha)


def heart(cx, cy, s, color, alpha=255):
    pts = []
    for i in range(49):
        t = 2 * math.pi * i / 48
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 16, cy - y * s / 16))
    polygon(pts, color, alpha)


def sparkle(cx, cy, s, color, alpha=255):
    polygon([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22), (cx + s, cy),
             (cx + s * 0.22, cy + s * 0.22), (cx, cy + s),
             (cx - s * 0.22, cy + s * 0.22), (cx - s, cy),
             (cx - s * 0.22, cy - s * 0.22)], color, alpha)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---- palette -------------------------------------------------------------
TEAL_D = (16, 52, 60); TEAL_M = (28, 84, 90); GLOW = (255, 196, 110)
MINT = (126, 199, 196); MINT_L = (178, 228, 220); MINT_D = (74, 148, 152)
FACE = (18, 42, 56); AMBER = (255, 183, 64); AMBER_L = (255, 219, 130)
CREAM = (252, 243, 222); FLOUR = (255, 252, 246)
CRUST = (214, 138, 58); CRUST_L = (240, 178, 92); CRUST_D = (166, 94, 36)
CRUMB = (250, 226, 178); WOOD = (146, 92, 52); WOOD_D = (104, 62, 34)
PINK = (244, 138, 140); RED = (216, 74, 74)


def background(rng):
    top, bot = (13, 44, 54), (38, 96, 96)
    for py in range(SH):
        c = lerp(top, bot, py / SH)
        row = bytes(c) * SW
        buf[py * SW * 3:(py + 1) * SW * 3] = row
    # warm radial glow behind the hero, layered soft ellipses
    for r, a in ((580, 10), (450, 12), (330, 14)):
        ellipse(512, 430, r, r * 0.92, GLOW, a)
    # arched window, left, faint warm
    rrect(58, 120, 210, 330, 100, (255, 214, 150), 52)
    rrect(76, 138, 174, 294, 84, (255, 226, 170), 60)
    capsule(163, 150, 163, 420, 6, (255, 240, 210), 55)
    capsule(84, 290, 242, 290, 6, (255, 240, 210), 55)
    circle(128, 215, 34, (255, 205, 110), 110)
    # shelf with jars, right
    rrect(806, 300, 196, 14, 6, WOOD_D, 200)
    for x, w, h, c in ((822, 42, 74, (232, 190, 120)), (878, 38, 58, (150, 205, 195)),
                       (928, 46, 84, (240, 170, 160))):
        rrect(x, 300 - h, w, h, 10, c, 165)
        rrect(x + 4, 292 - h, w - 8, 14, 6, WOOD_D, 200)
    # hanging bulbs
    for x, y in ((120, 92), (902, 78), (512, 40)):
        capsule(x, 0, x, y - 18, 3, (10, 30, 36), 220)
        circle(x, y, 46, GLOW, 34)
        circle(x, y, 24, (255, 226, 160), 235)
        circle(x - 7, y - 8, 8, FLOUR, 220)
    # bokeh dust
    for _ in range(90):
        circle(rng.uniform(0, 1024), rng.uniform(0, 880),
               rng.uniform(2, 9), (255, 230, 190), rng.randint(18, 60))


def table(rng):
    polygon([(0, 884), (1024, 884), (1024, 1024), (0, 1024)], (122, 76, 44))
    polygon([(0, 884), (1024, 884), (1024, 902), (0, 902)], (156, 102, 60))
    for y in (936, 972, 1006):
        capsule(0, y, 1024, y, 3, WOOD_D, 130)
    ellipse(512, 922, 330, 34, (60, 34, 18), 90)          # hero shadow
    for _ in range(46):                                    # flour dust on table
        ellipse(rng.uniform(10, 1014), rng.uniform(892, 1014),
                rng.uniform(3, 16), rng.uniform(1.5, 5), FLOUR, rng.randint(40, 130))


def props(rng):
    # tipped flour sack, bottom left
    polygon([(66, 892), (96, 756), (206, 726), (238, 892)], (226, 204, 168))
    polygon([(96, 756), (206, 726), (224, 786), (110, 812)], (240, 222, 190))
    ellipse(182, 746, 44, 17, FLOUR, 245, rot=-0.18)
    ellipse(150, 894, 150, 20, FLOUR, 235)
    circle(150, 826, 34, RED, 235)
    circle(150, 826, 27, CREAM, 255)
    heart(150, 826, 17, CRUST)
    # rolling pin, bottom right
    capsule(724, 934, 946, 892, 30, (232, 198, 152))
    capsule(724, 934, 946, 892, 30, (255, 240, 214), 60)
    capsule(688, 942, 730, 932, 13, WOOD_D)
    capsule(940, 894, 986, 884, 13, WOOD_D)
    ellipse(838, 908, 74, 15, FLOUR, 150, rot=-0.18)


def arms_and_body():
    # arms raised to the board (drawn before head/body overlap at shoulders)
    capsule(330, 700, 222, 392, 40, MINT_D)
    capsule(330, 700, 222, 392, 30, MINT)
    capsule(694, 700, 848, 470, 40, MINT_D)
    capsule(694, 700, 848, 470, 30, MINT)
    circle(272, 548, 34, MINT_L); circle(272, 548, 15, AMBER)
    circle(756, 584, 34, MINT_L); circle(756, 584, 15, AMBER)
    # body
    rrect(322, 664, 380, 248, 92, MINT_D)
    rrect(338, 664, 348, 248, 84, MINT)
    ellipse(512, 700, 150, 40, MINT_L, 120)
    # apron
    polygon([(408, 706), (616, 706), (652, 906), (372, 906)], CREAM)
    polygon([(408, 706), (616, 706), (626, 772), (398, 772)], (255, 250, 236))
    capsule(428, 706, 398, 646, 11, CREAM)
    capsule(596, 706, 626, 646, 11, CREAM)
    heart(512, 812, 52, RED)
    ellipse(512, 806, 60, 44, FLOUR, 46)                  # flour smear on apron
    # flour handprint on apron
    circle(600, 862, 17, FLOUR, 210)
    for dx in (-16, -6, 5, 15):
        capsule(600 + dx, 850, 600 + dx * 1.25, 824, 6, FLOUR, 210)
    # shoes
    ellipse(428, 922, 62, 24, FACE)
    ellipse(596, 922, 62, 24, FACE)
    ellipse(412, 914, 26, 9, MINT_L, 160)
    ellipse(580, 914, 26, 9, MINT_L, 160)


def head():
    # ear caps
    circle(282, 540, 40, RED); circle(282, 540, 20, AMBER)
    circle(742, 540, 40, RED); circle(742, 540, 20, AMBER)
    # shell + face
    rrect(282, 372, 460, 348, 96, MINT_D)
    rrect(296, 372, 432, 348, 90, MINT)
    ellipse(512, 404, 170, 34, MINT_L, 150)
    rrect(330, 416, 364, 264, 76, FACE)
    # flour dusted over shell top-left and face corner
    ellipse(386, 402, 92, 30, FLOUR, 225, rot=-0.18)
    ellipse(650, 424, 64, 22, FLOUR, 170, rot=0.22)
    ellipse(372, 452, 52, 20, FLOUR, 200, rot=-0.3)
    # brows: left raised, right proud arch
    arc(438, 486, 56, 40, math.pi * 1.12, math.pi * 1.88, 11, FLOUR)
    arc(598, 482, 56, 42, math.pi * 1.08, math.pi * 1.92, 11, FLOUR)
    # left eye: wide glowing amber
    circle(438, 548, 58, (92, 62, 28))
    circle(438, 548, 50, AMBER)
    circle(438, 548, 34, AMBER_L)
    circle(446, 556, 19, (58, 32, 14))
    circle(428, 532, 11, FLOUR)
    circle(458, 570, 6, FLOUR, 220)
    # right eye: squinting crescent of pride
    arc(598, 552, 52, 40, math.pi * 1.06, math.pi * 1.94, 15, AMBER)
    arc(598, 552, 52, 40, math.pi * 1.06, math.pi * 1.94, 6, AMBER_L)
    capsule(640, 520, 662, 506, 7, AMBER)                  # happy crow's-foot
    capsule(646, 540, 670, 538, 7, AMBER)
    # cheeks, flour mustache, open smile
    ellipse(384, 622, 40, 24, PINK, 205)
    ellipse(640, 622, 40, 24, PINK, 205)
    circle(513, 608, 8, PINK)
    ellipse(478, 616, 20, 7, FLOUR, 190, rot=0.35)
    ellipse(548, 616, 20, 7, FLOUR, 190, rot=-0.35)
    smile = [(512 + 44 * math.cos(math.pi * i / 24),
              622 + 36 * math.sin(math.pi * i / 24)) for i in range(25)]
    polygon(smile, (122, 42, 50))
    rrect(492, 622, 40, 9, 4, FLOUR)
    ellipse(512, 646, 23, 11, PINK)
    # stray flour specks on face
    rng = random.Random(7)
    for _ in range(26):
        circle(rng.uniform(352, 672), rng.uniform(436, 664),
               rng.uniform(2, 6), FLOUR, rng.randint(120, 230))


def board_and_loaf(rng):
    # tilted wooden peel; right side lower, loaf sliding that way
    polygon([(104, 318), (884, 392), (884, 424), (104, 350)], WOOD_D)
    polygon([(104, 306), (884, 380), (884, 398), (104, 324)], WOOD)
    polygon([(104, 306), (884, 380), (884, 388), (104, 314)], (196, 138, 84))
    capsule(884, 398, 958, 406, 17, WOOD_D)               # handle stub
    ellipse(500, 330, 300, 26, (70, 40, 20), 110, rot=0.095)   # loaf shadow
    # drooping right lobe first (behind main boule edge, over board edge)
    ellipse(778, 322, 112, 132, CRUST_D, rot=0.35)
    ellipse(770, 308, 98, 118, CRUST, rot=0.35)
    ellipse(792, 444, 48, 62, CRUST, rot=0.15)             # sagging drip
    circle(798, 502, 32, CRUST)
    ellipse(782, 478, 18, 28, CRUST_L, 160, rot=0.2)
    # main boule, lopsided: high left shoulder, sloping right
    ellipse(476, 212, 300, 164, CRUST_D, rot=0.06)
    ellipse(470, 198, 294, 160, CRUST, rot=0.06)
    ellipse(438, 160, 248, 120, CRUST_L, 105, rot=0.05)
    ellipse(396, 126, 158, 58, (250, 204, 130), 80, rot=0.04)
    ellipse(486, 324, 262, 50, CRUST_D, 110, rot=0.05)    # toasted base band
    # flour-dusted crown
    for _ in range(130):
        a = rng.uniform(0, 2 * math.pi); rr = math.sqrt(rng.uniform(0, 1))
        x = 450 + 240 * rr * math.cos(a); y = 118 + 52 * rr * math.sin(a)
        circle(x, y, rng.uniform(2, 6), FLOUR, rng.randint(50, 130))
    # scoring slashes with opened crumb "ears"
    for cx, cy, ln in ((292, 202, 54), (458, 176, 62), (616, 202, 54)):
        bezier((cx - ln, cy + 14), (cx - ln * 0.35, cy - 20),
               (cx + ln * 0.35, cy - 24), (cx + ln, cy - 2), 13, CRUST_D)
        bezier((cx - ln, cy + 8), (cx - ln * 0.35, cy - 26),
               (cx + ln * 0.35, cy - 30), (cx + ln, cy - 8), 10, CRUMB)
    # crust speckles
    for _ in range(240):
        a = rng.uniform(0, 2 * math.pi); rr = math.sqrt(rng.uniform(0, 1))
        x = 470 + 282 * rr * math.cos(a); y = 198 + 152 * rr * math.sin(a)
        circle(x, y, rng.uniform(1.6, 4.2),
               CRUST_D if rng.random() < 0.6 else CRUMB, rng.randint(70, 150))
    # steam curls + hearts
    for x, ph in ((330, 0), (512, 40), (688, 10)):
        bezier((x, 96), (x - 34, 62), (x + 34, 44), (x - 6, 8), 8, FLOUR, 165)
    heart(238, 92, 20, PINK, 230)
    heart(788, 84, 16, PINK, 220)
    heart(872, 168, 13, PINK, 200)


def hands():
    # hands gripping the board underside, fingers curled over the front edge
    for hx, hy in ((214, 372), (852, 448)):
        circle(hx, hy, 34, MINT_D)
        circle(hx, hy, 28, MINT_L)
        for dx in (-21, -7, 7, 21):
            capsule(hx + dx, hy - 6, hx + dx, hy - 30, 9, MINT_L)
            circle(hx + dx, hy - 31, 6, FLOUR, 170)        # floury fingertips
        ellipse(hx, hy + 8, 20, 12, FLOUR, 170)


def foreground(rng):
    for x, y, s in ((120, 470, 26), (910, 520, 30), (150, 640, 20),
                    (884, 668, 22), (96, 240, 18)):
        sparkle(x, y, s, (255, 224, 150), 235)
    for _ in range(70):                                    # flour motes in air
        circle(rng.uniform(0, 1024), rng.uniform(60, 900),
               rng.uniform(1.5, 4.5), FLOUR, rng.randint(60, 170))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * SW * 3
        r1 = (2 * y + 1) * SW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2)
            raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2)
            raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    rng = random.Random(20261215)
    background(rng)
    table(rng)
    props(rng)
    arms_and_body()
    head()
    board_and_loaf(rng)
    hands()
    foreground(rng)
    out = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "ENTRY_OUTPUT", "/output/entry.png")
    print(out, write_png(out))


if __name__ == "__main__":
    main()
