#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot hoists its first lopsided sourdough.
Stdlib-only procedural PNG, deterministic. Writes /output/entry.png
(or $ENTRY_OUTPUT for local testing)."""
import math, os, random, struct, zlib

W = H = 1024
buf = bytearray(W * H * 3)
rng = random.Random(20261214)

def clamp(v): return max(0, min(255, int(v)))

def px(x, y, c, a=1.0):
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if a >= 1.0:
            buf[i], buf[i+1], buf[i+2] = c
        else:
            buf[i]   = clamp(buf[i]   * (1-a) + c[0] * a)
            buf[i+1] = clamp(buf[i+1] * (1-a) + c[1] * a)
            buf[i+2] = clamp(buf[i+2] * (1-a) + c[2] * a)

def rect(x0, y0, x1, y1, c, a=1.0):
    for y in range(max(0,int(y0)), min(H,int(y1))):
        for x in range(max(0,int(x0)), min(W,int(x1))):
            px(x, y, c, a)

def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    R = max(rx, ry) + 2
    for y in range(int(cy-R), int(cy+R)+1):
        for x in range(int(cx-R), int(cx+R)+1):
            dx, dy = x-cx, y-cy
            u = dx*cr + dy*sr; v = -dx*sr + dy*cr
            if (u/rx)**2 + (v/ry)**2 <= 1.0:
                px(x, y, c, a)

def circle(cx, cy, r, c, a=1.0): ellipse(cx, cy, r, r, c, a)

def rrect(x0, y0, x1, y1, r, c, a=1.0):
    rect(x0+r, y0, x1-r, y1, c, a); rect(x0, y0+r, x1, y1-r, c, a)
    for cx, cy in ((x0+r,y0+r),(x1-r,y0+r),(x0+r,y1-r),(x1-r,y1-r)):
        circle(cx, cy, r, c, a)

def poly(pts, c, a=1.0):
    ys = [p[1] for p in pts]
    for y in range(max(0,int(min(ys))), min(H,int(max(ys))+1)):
        xs = []
        n = len(pts)
        for i in range(n):
            x1,y1 = pts[i]; x2,y2 = pts[(i+1)%n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y-y1)*(x2-x1)/(y2-y1))
        xs.sort()
        for i in range(0, len(xs)-1, 2):
            for x in range(int(xs[i]), int(xs[i+1])+1):
                px(x, y, c, a)

def line(x1, y1, x2, y2, w, c, a=1.0):
    steps = max(2, int(math.hypot(x2-x1, y2-y1)))
    for s in range(steps+1):
        t = s/steps
        circle(x1+(x2-x1)*t, y1+(y2-y1)*t, w/2, c, a)

def arc(cx, cy, rx, ry, a0, a1, w, c, alpha=1.0):
    steps = 90
    prev = None
    for s in range(steps+1):
        t = a0 + (a1-a0)*s/steps
        p = (cx+rx*math.cos(t), cy+ry*math.sin(t))
        if prev: line(prev[0], prev[1], p[0], p[1], w, c, alpha)
        prev = p

# ---------- warm kitchen ----------
for y in range(H):
    t = y / H
    c = (clamp(252-38*t), clamp(226-52*t), clamp(182-58*t))
    rect(0, y, W, y+1, c)
# sun glow + window (left)
ellipse(210, 250, 300, 300, (255, 240, 190), 0.35)
rrect(70, 90, 340, 470, 90, (255, 248, 220))
rrect(92, 112, 318, 448, 72, (255, 214, 150))
circle(150, 190, 46, (255, 236, 170))
ellipse(250, 330, 120, 60, (246, 178, 110), 0.8)
ellipse(150, 390, 130, 55, (238, 160, 100), 0.8)
line(205, 112, 205, 448, 14, (255, 248, 220))
line(92, 280, 318, 280, 14, (255, 248, 220))
# shelf + jars (right)
rect(700, 300, 980, 322, (150, 96, 58))
rect(700, 322, 980, 332, (120, 72, 42))
for jx, jc, jh in ((730,(214,90,70),86),(800,(90,150,140),110),(880,(240,180,80),76),(935,(170,110,160),96)):
    rrect(jx, 300-jh, jx+52, 300, 12, jc)
    rect(jx+6, 300-jh-14, jx+46, 300-jh, (110, 70, 44))
    ellipse(jx+26, 300-jh//2, 15, 20, (255,255,255), 0.35)
# hanging utensils
for ux in (760, 850, 940):
    line(ux, 90, ux, 150, 6, (140, 90, 55))
circle(760, 185, 38, (90, 95, 105)); circle(760, 185, 28, (130, 138, 150))
ellipse(850, 190, 26, 42, (190, 120, 70))
rrect(918, 150, 962, 225, 18, (210, 160, 90))
# bunting
for i in range(9):
    bx = 380 + i*72; by = 70 + int(26*math.sin(i*0.9))
    cols = [(226,100,80),(240,180,80),(100,170,150),(230,140,160)]
    poly([(bx,by),(bx+52,by+8),(bx+26,by+58)], cols[i % 4], 0.92)
# counter
rect(0, 820, W, H, (166, 106, 62))
rect(0, 820, W, 848, (196, 134, 80))
for i in range(7):
    line(0, 880+i*22, W, 872+i*22, 3, (140, 86, 48), 0.5)
ellipse(512, 905, 300, 42, (90, 50, 30), 0.35)   # soft shadow

# ---------- the board + lopsided loaf (held high, tilting) ----------
# arms first (behind board, in front of body drawn later overlaps bases)
# board: tilted plank
ang = -0.14
def rotp(x, y, cx=512, cy=232):
    cr, sr = math.cos(ang), math.sin(ang)
    return (cx + (x-cx)*cr - (y-cy)*sr, cy + (x-cx)*sr + (y-cy)*cr)
board = [rotp(200,214), rotp(845,214), rotp(860,254), rotp(185,254)]
poly([(x,y+14) for x,y in board], (120, 74, 40))
poly(board, (196, 140, 86))
for gy in (224, 236, 246):
    p1, p2 = rotp(225, gy), rotp(825, gy)
    line(p1[0], p1[1], p2[0], p2[1], 3, (160, 108, 60), 0.7)
circle(*rotp(815, 234), 13, (120, 74, 40))  # handle hole

# loaf: big, lopsided, drooping over the right edge
ellipse(560, 167, 262, 108, (146, 82, 38), 1.0, rot=-0.13)          # crust shadow
ellipse(552, 154, 262, 108, (196, 122, 58), 1.0, rot=-0.13)         # crust
ellipse(520, 130, 225, 84, (222, 156, 84), 1.0, rot=-0.13)          # golden top
ellipse(452, 104, 140, 46, (240, 190, 116), 0.9, rot=-0.16)         # highlight
ellipse(800, 232, 60, 92, (196, 122, 58), 1.0, rot=0.35)            # droop over edge
ellipse(808, 262, 44, 70, (222, 156, 84), 1.0, rot=0.35)
ellipse(814, 316, 28, 32, (196, 122, 58))                           # sagging tip
# flour dusting + scoring slashes on loaf
for _ in range(260):
    lx = rng.gauss(520, 150); ly = rng.gauss(124, 38)
    circle(lx, ly, rng.uniform(2, 7), (255, 250, 238), rng.uniform(0.25, 0.7))
for sx, sy in ((400,116),(500,96),(600,90),(692,106)):
    arc(sx, sy, 46, 20, 3.5, 5.9, 13, (255, 244, 214))
    arc(sx, sy+4, 46, 20, 3.5, 5.9, 6, (170, 100, 48), 0.55)
# a brave little wheat sprig stuck in the loaf
line(648, 66, 688, 18, 7, (206, 164, 74))
for k in range(4):
    ellipse(662+k*7, 50-k*11, 18, 8, (232, 190, 96), 1.0, rot=-0.7)
    ellipse(652+k*7, 58-k*11, 18, 8, (222, 176, 84), 1.0, rot=0.5)

# ---------- robot ----------
# legs + feet
rrect(430, 800, 492, 884, 20, (70, 120, 128))
rrect(540, 800, 602, 884, 20, (70, 120, 128))
ellipse(452, 896, 62, 24, (52, 92, 100)); ellipse(588, 896, 62, 24, (52, 92, 100))
ellipse(452, 886, 52, 16, (255,255,255), 0.35); ellipse(588, 886, 52, 16, (255,255,255), 0.35)
# body
rrect(368, 560, 664, 830, 90, (86, 158, 162))
rrect(368, 560, 664, 640, 80, (116, 188, 188))
ellipse(430, 640, 42, 110, (255,255,255), 0.28)
# arms hoisting the board (sleeves + mitten hands gripping underside)
line(392, 620, 292, 340, 64, (86, 158, 162))
line(640, 620, 742, 320, 64, (86, 158, 162))
line(392, 620, 292, 340, 30, (116, 188, 188))
line(640, 620, 742, 320, 30, (116, 188, 188))
circle(288, 292, 44, (248, 214, 170)); circle(746, 272, 44, (248, 214, 170))
for fx in (-26, 0, 26):
    circle(288+fx, 258, 17, (248, 214, 170))
    circle(746+fx, 238, 17, (248, 214, 170))
# apron (flour-white, proud pocket heart)
poly([(428,600),(604,600),(648,812),(384,812)], (252, 248, 240))
poly([(428,600),(604,600),(612,660),(420,660)], (244, 236, 222))
line(428, 600, 400, 520, 16, (240, 170, 90)); line(604, 600, 632, 520, 16, (240, 170, 90))
rrect(462, 716, 570, 796, 16, (240, 232, 216))
# heart on pocket
circle(496, 748, 17, (226, 96, 96)); circle(534, 748, 17, (226, 96, 96))
poly([(480,754),(550,754),(515,792)], (226, 96, 96))
# head
rrect(352, 330, 680, 580, 110, (248, 220, 182))
rrect(352, 330, 680, 420, 100, (255, 236, 204))
circle(352, 455, 34, (240, 170, 90)); circle(680, 455, 34, (240, 170, 90))  # ear knobs
circle(352, 455, 17, (200, 120, 60)); circle(680, 455, 17, (200, 120, 60))
# antenna with flour puff
line(516, 332, 516, 282, 12, (120, 130, 140))
circle(516, 268, 24, (255, 196, 84)); circle(508, 260, 9, (255, 240, 200))
# face visor
ellipse(516, 452, 128, 92, (44, 52, 72))
ellipse(516, 440, 118, 82, (58, 68, 92))
# ONE proud squinting amber eye
ellipse(516, 438, 62, 44, (255, 176, 64))
ellipse(516, 438, 62, 44, (255, 205, 110), 0.55)
ellipse(516, 408, 64, 34, (44, 52, 72))                    # heavy proud lid
arc(516, 438, 58, 40, 3.35, 6.05, 15, (120, 64, 20))       # squint crease
circle(540, 452, 11, (255, 252, 240))                      # sparkle
circle(492, 462, 6, (255, 252, 240), 0.9)
# rosy cheeks + proud little smile
ellipse(408, 512, 34, 20, (248, 150, 140), 0.75)
ellipse(624, 512, 34, 20, (248, 150, 140), 0.75)
arc(516, 500, 42, 30, 0.25, 2.9, 11, (150, 84, 60))
# flour moustache (lost the fight with the bag)
for mx, my, mr in ((470,528,26),(500,540,30),(534,540,30),(564,528,26),(516,548,28)):
    circle(mx, my, mr, (255, 252, 246), 0.95)
arc(516, 506, 34, 24, 0.3, 2.85, 9, (150, 84, 60))  # smile peeking through

# ---------- flour everywhere ----------
for _ in range(700):  # dust on robot + apron + air
    fx = rng.gauss(516, 210); fy = rng.gauss(560, 240)
    circle(fx, fy, rng.uniform(1.5, 6), (255, 252, 246), rng.uniform(0.2, 0.75))
for cx, cy, cr in ((288,250,34),(746,230,30),(380,560,26),(660,540,24),(516,300,22)):
    for k in range(6):  # puff clouds
        circle(cx+rng.uniform(-cr,cr), cy+rng.uniform(-cr*0.5,cr*0.5),
               rng.uniform(14,30), (255,252,246), 0.5)
# spilled flour + rolling pin on counter
ellipse(240, 880, 110, 26, (255, 250, 240), 0.9)
ellipse(800, 892, 90, 22, (255, 250, 240), 0.85)
line(120, 940, 330, 918, 34, (214, 164, 104))
line(96, 944, 132, 940, 16, (150, 96, 58)); line(318, 920, 356, 914, 16, (150, 96, 58))
# sparkles of triumph
for sx, sy, ss in ((250,180,26),(860,120,22),(920,470,18),(140,560,18),(700,90,16)):
    poly([(sx,sy-ss),(sx+ss*0.28,sy-ss*0.28),(sx+ss,sy),(sx+ss*0.28,sy+ss*0.28),
          (sx,sy+ss),(sx-ss*0.28,sy+ss*0.28),(sx-ss,sy),(sx-ss*0.28,sy-ss*0.28)],
         (255, 214, 110), 0.95)
# vignette
for y in range(H):
    for x in range(0, W, 4):
        d = math.hypot(x-512, y-512) / 724.0
        if d > 0.72:
            a = min(0.28, (d-0.72) * 0.9)
            for dx in range(4):
                px(x+dx, y, (90, 48, 32), a)

def write_png(path):
    raw = b"".join(b"\x00" + bytes(buf[y*W*3:(y+1)*W*3]) for y in range(H))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    print("wrote", out, write_png(out), "bytes")
