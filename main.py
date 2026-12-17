#!/usr/bin/env python3
"""Sofa Fluff Denial - original deterministic stdlib renderer.
A giant golden retriever swears innocence amid an exploded sofa.
"""
import math, os, random, struct, zlib

SS = 2
W = H = 1024 * SS
px = bytearray(W * H * 3)
rng = random.Random(48346)

def C(hexs):
    return tuple(int(hexs[i:i+2], 16) for i in (0, 2, 4))
def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def blend(dst, src, a):
    return tuple(int(dst[i] * (1 - a) + src[i] * a) for i in range(3))

def put(x, y, col, alpha=1.0):
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            px[i:i+3] = bytes(col)
        else:
            px[i]   = int(px[i]   * (1-alpha) + col[0]*alpha)
            px[i+1] = int(px[i+1] * (1-alpha) + col[1]*alpha)
            px[i+2] = int(px[i+2] * (1-alpha) + col[2]*alpha)

def span(x0, x1, y, col, alpha=1.0):
    if y < 0 or y >= H: return
    x0, x1 = max(0, int(x0)), min(W-1, int(x1))
    if x1 < x0: return
    if alpha >= 1.0:
        row = bytes(col) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        px[i:i+len(row)] = row
    else:
        for x in range(x0, x1+1): put(x, y, col, alpha)

def poly(points, c_top, c_bot=None, alpha=1.0):
    """Scanline polygon in 1024-space, vertical gradient."""
    if c_bot is None: c_bot = c_top
    pts = [(x*SS, y*SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1+1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]; x2, yy2 = pts[(i+1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        if len(xs) >= 2:
            xs.sort()
            t = 0 if y1 == y0 else (y - y0) / (y1 - y0)
            col = lerp(c_top, c_bot, t)
            for k in range(0, len(xs)-1, 2):
                span(xs[k], xs[k+1], y, col, alpha)

def ellipse(cx, cy, rx, ry, c_top, c_bot=None, alpha=1.0, rot=0.0):
    if c_bot is None: c_bot = c_top
    cx, cy, rx, ry = cx*SS, cy*SS, rx*SS, ry*SS
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt(rx*rx + ry*ry)
    for y in range(int(cy-ext), int(cy+ext)+1):
        t = (y - (cy-ext)) / (2*ext) if ext else 0
        col = lerp(c_top, c_bot, min(1, max(0, t)))
        # solve x range: sample ends via quadratic in rotated frame
        dy = y - cy
        # ( (dx cr + dy sr)/rx )^2 + ( (-dx sr + dy cr)/ry )^2 = 1
        A = (cr/rx)**2 + (sr/ry)**2
        B = 2*dy*(cr*sr/rx**2 - sr*cr/ry**2)
        Cc = (dy*sr/rx)**2 + (dy*cr/ry)**2 - 1
        disc = B*B - 4*A*Cc
        if disc < 0: continue
        sq = math.sqrt(disc)
        span(cx + (-B-sq)/(2*A), cx + (-B+sq)/(2*A), y, col, alpha)

def circle(cx, cy, r, ct, cb=None, alpha=1.0):
    ellipse(cx, cy, r, r, ct, cb, alpha)

def thick_line(p1, p2, width, col, alpha=1.0, cap=True):
    x1, y1 = p1[0]*SS, p1[1]*SS; x2, y2 = p2[0]*SS, p2[1]*SS
    w = width*SS/2
    steps = max(2, int(math.hypot(x2-x1, y2-y1)/2))
    for s in range(steps+1):
        t = s/steps
        cx, cy = x1+(x2-x1)*t, y1+(y2-y1)*t
        for y in range(int(cy-w), int(cy+w)+1):
            dx = math.sqrt(max(0, w*w-(y-cy)**2))
            span(cx-dx, cx+dx, y, col, alpha)

def polyline(points, width, col, alpha=1.0):
    for a, b in zip(points, points[1:]):
        thick_line(a, b, width, col, alpha)

def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
    pts = []
    for i in range(41):
        a = a0 + (a1-a0)*i/40
        pts.append((cx+rx*math.cos(a), cy+ry*math.sin(a)))
    polyline(pts, width, col, alpha)

def blob(cx, cy, r, ct, cb, seed, jag=0.38, squash=0.78, outline=None):
    """Jagged fibrous fluff blob."""
    r2 = random.Random(seed)
    pts = []
    n = 26
    for i in range(n):
        a = 2*math.pi*i/n
        rr = r * (1 - jag/2 + jag * r2.random())
        pts.append((cx + rr*math.cos(a), cy + rr*squash*math.sin(a)))
    if outline:
        big = [(cx+(x-cx)*1.07, cy+(y-cy)*1.09) for x, y in pts]
        poly(big, outline, outline)
    poly(pts, ct, cb)
    # fiber strokes
    for _ in range(int(r*0.55)):
        a = r2.random()*2*math.pi; d = r2.random()*r*0.72
        x, y = cx+d*math.cos(a), cy+d*squash*math.sin(a)
        ln = 7 + r2.random()*13; ang = a + (r2.random()-0.5)*1.2
        thick_line((x, y), (x+ln*math.cos(ang), y+ln*math.sin(ang)*0.7),
                   2.2, lerp(cb, ct, r2.random()), 0.55)
    return pts

def fur(cx, cy, rx, ry, cols, count, seed, ang0=0.4, ang1=1.2, ln=(14, 30)):
    r2 = random.Random(seed)
    for _ in range(count):
        a = r2.random()*2*math.pi; d = math.sqrt(r2.random())
        x, y = cx+rx*d*math.cos(a), cy+ry*d*math.sin(a)
        ang = ang0 + r2.random()*(ang1-ang0)
        L = ln[0] + r2.random()*(ln[1]-ln[0])
        thick_line((x, y), (x+L*math.cos(ang)*0.35, y+L*math.sin(ang)),
                   2.6, cols[r2.randrange(len(cols))], 0.34)

# stroke font, unit box 0..1 (y down)
FONT = {
 'N': [[(0,1),(0,0),(1,1),(1,0)]],
 'O': [[(0.15,0),(0.85,0),(1,0.25),(1,0.75),(0.85,1),(0.15,1),(0,0.75),(0,0.25),(0.15,0)]],
 'T': [[(0,0),(1,0)],[(0.5,0),(0.5,1)]],
 'M': [[(0,1),(0,0),(0.5,0.55),(1,0),(1,1)]],
 'E': [[(1,0),(0,0),(0,1),(1,1)],[(0,0.5),(0.8,0.5)]],
 '!': [[(0.5,0),(0.5,0.68)],[(0.5,0.92),(0.5,0.98)]],
 'G': [[(0.95,0.25),(0.7,0),(0.25,0),(0,0.3),(0,0.75),(0.3,1),(0.85,1),(1,0.8),(1,0.55),(0.55,0.55)]],
 'D': [[(0,1),(0,0),(0.55,0),(1,0.35),(1,0.65),(0.55,1),(0,1)]],
 'B': [[(0,1),(0,0),(0.65,0),(0.9,0.2),(0.85,0.42),(0.6,0.5),(0,0.5)],
       [(0.6,0.5),(0.95,0.62),(0.9,0.85),(0.6,1),(0,1)]],
 'Y': [[(0,0),(0.5,0.45),(1,0)],[(0.5,0.45),(0.5,1)]],
 ' ': [],
}
def text(s, cx, cy, size, col, width=None, rot=0.0, tracking=0.72):
    if width is None: width = size*0.16
    total = size*tracking*len(s)
    x = cx - total/2
    cr, sr = math.cos(rot), math.sin(rot)
    def xf(px_, py_):
        dx, dy = px_-cx, py_-cy
        return (cx+dx*cr-dy*sr, cy+dx*sr+dy*cr)
    for ch in s:
        for stroke in FONT.get(ch, []):
            pts = [xf(x+u*size*0.62, cy-size/2+v*size) for u, v in stroke]
            polyline(pts, width, col)
        x += size*tracking

def spring(cx, cy, h, wdt, col, lean=0.0):
    pts = []
    for i in range(61):
        t = i/60
        pts.append((cx + lean*t + wdt*math.sin(t*math.pi*7), cy - h*t))
    polyline(pts, 9, C('3a3f4a'))
    polyline([(x-2, y-2) for x, y in pts], 4, col)

# ---------- palette ----------
INK   = C('2b1a12')
WALL_T, WALL_B = C('175e63'), C('0d3d47')
FLOOR_T, FLOOR_B = C('8a5a33'), C('5d3a1f')
SOFA_T, SOFA_B = C('a63d40'), C('6e2329')
SOFA_D = C('571a20')
GOLD_T, GOLD_B = C('f2b04e'), C('d9822b')
GOLD_D = C('b45f16')
CREAM_T, CREAM_B = C('fff3d6'), C('f3d9a4')
FLUFF_T, FLUFF_B = C('ffffff'), C('cfdce8')
FLUFF_O = C('9fb4c6')

# ---------- room ----------
poly([(0,0),(1024,0),(1024,700),(0,700)], WALL_T, WALL_B)
# wall panel stripes + glow behind dog
for i in range(9):
    x = i*128
    poly([(x,0),(x+58,0),(x+58,700),(x,700)], C('1b6a70'), C('11454f'), 0.5)
ellipse(512, 430, 470, 430, C('2b7f83'), C('175e63'), 0.45)
poly([(0,700),(1024,700),(1024,1024),(0,1024)], FLOOR_T, FLOOR_B)
for i in range(7):  # floor planks perspective
    y = 712 + i*i*7 + i*16
    thick_line((0,y),(1024,y), 3, C('4a2c15'), 0.55)
for i in range(-4, 9):
    thick_line((512+i*70, 700), (512+i*190, 1024), 3, C('4a2c15'), 0.4)
# tilted picture frame with paw print
def rot_pts(pts, cx, cy, a):
    cr, sr = math.cos(a), math.sin(a)
    return [(cx+(x-cx)*cr-(y-cy)*sr, cy+(x-cx)*sr+(y-cy)*cr) for x, y in pts]
frame = rot_pts([(96,84),(300,84),(300,252),(96,252)], 198, 168, -0.10)
poly(frame, C('6b4423'), C('4a2c15'))
inner = rot_pts([(116,104),(280,104),(280,232),(116,232)], 198, 168, -0.10)
poly(inner, C('f6e7c8'), C('e8cf9f'))
ellipse(198, 188, 34, 27, C('8a5a33'), C('6b4423'))
for dx, dy in [(-44,-30),(-16,-44),(16,-44),(44,-30)]:
    ellipse(198+dx, 168+dy, 13, 17, C('8a5a33'), C('6b4423'))
# crack on wall right
polyline([(880,60),(858,120),(888,168),(862,232)], 4, C('0a2e36'), 0.8)
polyline([(858,120),(822,148)], 3, C('0a2e36'), 0.7)

poly([(0,676),(1024,676),(1024,702),(0,702)], C('0a2e36'), C('0a2e36'), 0.85)
# rug
ellipse(512, 930, 470, 118, C('7e2a35'), C('571a20'))
ellipse(512, 930, 420, 96, C('93333f'), C('6e2329'))
ellipse(512, 930, 350, 74, C('7e2a35'), C('5d1d24'))

# ---------- wrecked sofa (behind dog) ----------
# back frame, tilted
poly([(48,420),(976,384),(986,760),(38,790)], SOFA_D, C('3f1218'))
poly([(64,402),(960,368),(968,724),(54,754)], SOFA_T, SOFA_B)
# two torn back cushions
for (cx, cy, tilt) in [(238, 486, -0.06), (786, 470, 0.08)]:
    cush = rot_pts([(cx-185,cy-128),(cx+185,cy-128),(cx+172,cy+128),(cx-172,cy+128)], cx, cy, tilt)
    poly(cush, C('b84a4d'), C('7e2a30'))
    inner_c = rot_pts([(cx-158,cy-102),(cx+158,cy-102),(cx+146,cy+102),(cx-146,cy+102)], cx, cy, tilt)
    poly(inner_c, C('a63d40'), C('6e2329'))
    # torn opening: dark jagged hole + fluff bursting
    hole = []
    r2 = random.Random(int(cx))
    for i in range(18):
        a = 2*math.pi*i/18
        rr = 78 + r2.random()*46
        hole.append((cx+rr*1.35*math.cos(a), cy+rr*0.72*math.sin(a)))
    poly(hole, C('2e0d10'), C('1c0709'))
    blob(cx-88, cy-34, 52, FLUFF_T, FLUFF_B, int(cx)+1, outline=FLUFF_O)
    blob(cx+92, cy+30, 46, FLUFF_T, FLUFF_B, int(cx)+2, outline=FLUFF_O)
    blob(cx-6, cy-92, 40, FLUFF_T, FLUFF_B, int(cx)+3, outline=FLUFF_O)
    # seam stitching dashes
    for i in range(11):
        x = cx-150+i*30
        thick_line((x, cy-96), (x+14, cy-96), 4, C('e8a0a0'), 0.7)
# seat cushions sagging
poly([(96,690),(470,672),(486,786),(110,806)], C('93333f'), C('5d1d24'))
poly([(540,668),(928,650),(944,772),(556,790)], C('93333f'), C('5d1d24'))
# arms
ellipse(88, 616, 80, 168, C('b84a4d'), C('6e2329'), rot=0.10)
ellipse(936, 600, 80, 168, C('b84a4d'), C('6e2329'), rot=-0.12)
ellipse(88, 486, 76, 50, C('c65a5c'), C('93333f'))
ellipse(936, 468, 76, 50, C('c65a5c'), C('93333f'))
# springs leaping out
spring(196, 470, 190, 30, C('c8d2dc'), lean=-46)
spring(838, 452, 215, 32, C('c8d2dc'), lean=52)
spring(700, 470, 130, 24, C('c8d2dc'), lean=30)
# fluff volcano framing behind dog
for (x, y, r, s) in [(140,712,66,11),(240,664,54,12),(884,700,68,13),(792,652,52,14),
                     (330,360,52,16),(694,350,54,17),(96,828,58,18),(928,820,60,19)]:
    blob(x, y, r, FLUFF_T, FLUFF_B, s, outline=FLUFF_O)

# ---------- THE DOG (giant, ~70% of frame) ----------
# tail sweeping right with fluff stuck
poly([(700,860),(920,800),(968,862),(760,940)], GOLD_T, GOLD_B)
fur(830, 870, 110, 42, [GOLD_D, C('ffc46b')], 60, 21, 0.2, 0.9)
blob(936, 838, 40, FLUFF_T, FLUFF_B, 22, outline=FLUFF_O)
# haunches / sitting body
ellipse(330, 850, 175, 150, GOLD_T, GOLD_B, rot=0.25)
ellipse(694, 850, 175, 150, GOLD_T, GOLD_B, rot=-0.25)
poly([(330,520),(694,520),(760,960),(264,960)], GOLD_T, GOLD_B)
ellipse(512, 740, 252, 300, GOLD_T, GOLD_B)
fur(512, 760, 230, 280, [GOLD_D, C('ffc46b'), C('e89a35')], 260, 23)
# cream chest, jagged lower edge
chest = [(512,560),(640,640),(628,830)]
r2 = random.Random(31)
for i in range(9):
    chest.append((628-i*29, 852 + (26 if i % 2 else -6)))
chest += [(396,830),(384,640)]
poly(chest, CREAM_T, CREAM_B)
fur(512, 730, 105, 150, [C('e8c98a'), C('fff8e6')], 90, 32, 1.1, 1.8)
# hind paws bottom
for cx in (322, 702):
    ellipse(cx, 966, 104, 52, C('f7c05e'), GOLD_B)
    for dx in (-52, 0, 52):
        ellipse(cx+dx, 940, 30, 34, C('f9cd7c'), C('e89a35'))
        thick_line((cx+dx-16, 922), (cx+dx-16, 952), 5, GOLD_D, 0.8)
    blob(cx+70, 952, 30, FLUFF_T, FLUFF_B, int(cx), outline=FLUFF_O)

# ears (long floppy, behind head)
poly([(330,300),(252,344),(228,470),(244,604),(306,672),(366,612),(384,470),(392,380)], C('c97a24'), GOLD_D)
poly([(694,300),(772,344),(796,470),(780,604),(718,672),(658,612),(640,470),(632,380)], C('c97a24'), GOLD_D)
fur(306, 480, 52, 150, [C('9a5410'), C('e89a35')], 90, 41, 1.2, 1.9)
fur(718, 480, 52, 150, [C('9a5410'), C('e89a35')], 90, 42, 1.2, 1.9)
blob(258, 612, 44, FLUFF_T, FLUFF_B, 43, outline=FLUFF_O)   # fluff on ear tip
blob(770, 600, 38, FLUFF_T, FLUFF_B, 44, outline=FLUFF_O)

# huge head, tilted innocent (drawn as layered ellipses)
ellipse(512, 392, 252, 228, GOLD_T, GOLD_B)
ellipse(512, 340, 238, 190, C('f7bd58'), C('e89a35'))
fur(512, 330, 215, 160, [GOLD_D, C('ffc46b')], 150, 51, 0.9, 1.6, (10, 22))
# forehead tuft
poly([(440,196),(478,138),(512,190),(548,132),(584,196),(540,222),(484,222)], C('f7bd58'), GOLD_B)
# muzzle
ellipse(512, 500, 158, 112, CREAM_T, CREAM_B)
ellipse(512, 470, 128, 84, C('fff8e6'), CREAM_T)
ellipse(292, 430, 42, 150, GOLD_D, GOLD_D, 0.28, rot=0.18)
ellipse(732, 430, 42, 150, GOLD_D, GOLD_D, 0.28, rot=-0.18)
ellipse(512, 214, 170, 52, C('ffd27a'), C('ffd27a'), 0.5)
# nose, big
ellipse(512, 448, 62, 44, C('3a2418'), C('1c100a'))
ellipse(488, 430, 20, 11, C('ffffff'), C('ffffff'), 0.75, rot=-0.4)
ellipse(486, 456, 13, 9, C('0d0705'), C('0d0705'))
ellipse(538, 456, 13, 9, C('0d0705'), C('0d0705'))
thick_line((512, 488), (512, 516), 7, INK)

# grin: wide, teeth showing, tongue lolling right
mouth = [(372,512),(512,556),(652,508),(632,606),(512,652),(392,610)]
poly(mouth, C('5d1d24'), C('3a0f14'))
# teeth row
for i in range(6):
    x = 406 + i*36
    top = 534 + abs(i-2.5)*4
    poly([(x,top),(x+37,top-2),(x+35,top+44),(x+2,top+46)], C('ffffff'), C('d9e2ea'))
    thick_line((x+36, top+2), (x+35, top+42), 2.5, C('c3d2de'))
# fangs
poly([(400,524),(428,520),(414,574)], C('ffffff'), C('d9e2ea'))
poly([(624,518),(596,522),(610,572)], C('ffffff'), C('d9e2ea'))
# tongue
ellipse(584, 622, 58, 38, C('f28ba0'), C('d95d78'), rot=0.35)
thick_line((556,596),(600,628), 5, C('c24a63'), 0.8)
polyline([(372,512),(348,496)], 9, INK)
polyline([(652,508),(678,490)], 9, INK)
# cheek blush
ellipse(356, 500, 40, 24, C('f2a65e'), C('f2a65e'), 0.55, rot=0.3)
ellipse(668, 500, 40, 24, C('f2a65e'), C('f2a65e'), 0.55, rot=-0.3)

# eyes: side-glance hard left toward the spring
for (cx, cy) in [(408, 372), (616, 372)]:
    ellipse(cx, cy, 56, 62, C('ffffff'), C('e6edf3'))
    ellipse(cx, cy, 58, 64, INK, INK, 0.0)  # noop keep order
    arc(cx, cy, 56, 62, math.pi*0.95, math.pi*2.05, 10, INK)   # upper lid
    arc(cx, cy, 56, 62, math.pi*0.1, math.pi*0.9, 6, GOLD_D)   # lower lid
    # iris shoved left-up
    circle(cx-26, cy-14, 27, C('6b4423'), C('3a2418'))
    circle(cx-26, cy-14, 15, C('140b06'), C('140b06'))
    circle(cx-34, cy-24, 7, C('ffffff'), C('ffffff'))
    circle(cx-16, cy-2, 3.5, C('ffffff'), C('ffffff'), 0.9)
# asymmetric brows: left high innocent, right flat
arc(408, 300, 62, 34, math.pi*1.08, math.pi*1.92, 15, GOLD_D)
polyline([(556,318),(616,306),(676,316)], 15, GOLD_D)
# fluff eyebrows (evidence!) jagged white over brows
blob(398, 288, 46, FLUFF_T, FLUFF_B, 61, jag=0.55, squash=0.42, outline=FLUFF_O)
blob(626, 306, 40, FLUFF_T, FLUFF_B, 62, jag=0.55, squash=0.42, outline=FLUFF_O)
# fluff beard around chin/jaw
for (x, y, r, s) in [(366,620,44,71),(434,668,46,72),(512,684,48,73),(592,668,46,74),(660,618,42,75)]:
    blob(x, y, r, FLUFF_T, FLUFF_B, s, jag=0.5, outline=FLUFF_O)
blob(330, 520, 40, FLUFF_T, FLUFF_B, 76, jag=0.5, outline=FLUFF_O)
blob(694, 520, 40, FLUFF_T, FLUFF_B, 77, jag=0.5, outline=FLUFF_O)

arc(838, 640, 108, 118, math.pi*0.15, math.pi*0.95, 6, INK, 0.45)
# medal: GOOD BOY, ribbon V
poly([(446,636),(512,766),(484,776),(412,664)], C('c0392b'), C('922b21'))
poly([(578,636),(512,766),(540,776),(612,664)], C('2471a3'), C('1a5276'))
circle(512, 826, 92, C('8a6d1f'), C('8a6d1f'))
circle(512, 826, 86, C('f9d976'), C('d4a017'))
circle(512, 826, 72, C('fbe89a'), C('e8bc3a'))
arc(512, 826, 79, 79, 0, 2*math.pi, 4, C('b8860b'))
# star on medal top
star = []
for i in range(10):
    a = -math.pi/2 + i*math.pi/5
    rr = 20 if i % 2 == 0 else 8.5
    star.append((512+rr*math.cos(a), 784+rr*math.sin(a)))
poly(star, C('b8860b'), C('8a6d1f'))
text("GOOD", 512, 826, 40, C('7a5c0e'))
text("BOY", 512, 870, 40, C('7a5c0e'))

# swear paw on chest (left), clutching torn sofa fabric
poly([(300,740),(402,648),(458,706),(364,830)], GOLD_T, GOLD_B)  # foreleg diagonal
fur(410, 700, 60, 70, [GOLD_D, C('ffc46b')], 50, 81)
# fabric scrap under paw
scrap = [(352,640),(448,618),(474,696),(408,744),(348,700)]
poly(scrap, C('a63d40'), C('6e2329'))
for i in range(4):
    thick_line((366+i*22, 644), (374+i*22, 704), 3, C('e8a0a0'), 0.7)
ellipse(428, 688, 60, 52, C('f7c05e'), GOLD_B, rot=-0.4)
for dx, dy in [(-38,-26),(-6,-40),(28,-30)]:
    ellipse(428+dx, 688+dy, 19, 23, C('f9cd7c'), C('e89a35'))
for dx in (-22, 8):
    thick_line((428+dx, 652), (428+dx, 682), 5, GOLD_D, 0.85)
blob(392, 746, 30, FLUFF_T, FLUFF_B, 82, outline=FLUFF_O)

# STOP paw toward viewer (right foreground, huge)
poly([(660,700),(800,640),(856,724),(724,830)], GOLD_T, GOLD_B)  # arm
fur(760, 730, 70, 60, [GOLD_D, C('ffc46b')], 50, 91)
ellipse(838, 640, 108, 118, C('f7c05e'), GOLD_B, rot=0.12)
for (dx, dy) in [(-84,-96),(-30,-122),(30,-122),(84,-92)]:
    ellipse(838+dx, 640+dy, 34, 44, C('f9cd7c'), C('e89a35'))
    ellipse(838+dx, 640+dy+8, 19, 25, C('a85b4a'), C('7e3b2e'))  # toe pads
ellipse(838, 672, 56, 48, C('b4654f'), C('7e3b2e'))               # main pad
ellipse(838, 656, 34, 24, C('c97a63'), C('a85b4a'), 0.8)
blob(748, 730, 36, FLUFF_T, FLUFF_B, 92, outline=FLUFF_O)

# ---------- foreground sign NOT ME! ----------
thick_line((196, 1024), (210, 862), 26, C('6b4423'))
board = rot_pts([(28,742),(392,742),(392,892),(28,892)], 210, 817, -0.055)
poly([(x+8,y+10) for x, y in board], C('000000'), C('000000'), 0.28)
poly(board, C('fdf6e0'), C('f0dfae'))
border = rot_pts([(46,760),(374,760),(374,874),(46,874)], 210, 817, -0.055)
for a, b in zip(border, border[1:]+border[:1]):
    thick_line(a, b, 7, C('c0392b'))
text("NOT ME!", 210, 817, 80, C('c0392b'), width=15, rot=-0.055, tracking=0.60)
for (x, y) in [(52,762),(368,756),(56,872),(372,866)]:
    circle(x, y, 8, C('8a6d1f'), C('6b5410'))

# floor fluff piles + paw prints + floating bits
for (x, y, r, s) in [(100,958,46,101),(884,968,50,103),
                     (52,706,36,106),(972,722,38,107),(512,996,34,105)]:
    blob(x, y, r, FLUFF_T, FLUFF_B, s, outline=FLUFF_O)
for (x, y, a) in [(66,884,0.4),(958,884,-0.3)]:
    ellipse(x, y, 20, 15, C('4a2c15'), C('4a2c15'), 0.5, rot=a)
    for dx, dy in [(-24,-16),(-8,-24),(10,-24),(24,-14)]:
        ellipse(x+dx, y+dy, 7, 9, C('4a2c15'), C('4a2c15'), 0.5)
r2 = random.Random(201)
for _ in range(46):
    x, y = r2.random()*1024, 60+r2.random()*760
    if 280 < x < 760 and 160 < y < 700: continue
    blob(x, y, 9+r2.random()*15, FLUFF_T, FLUFF_B, r2.randrange(10**6), jag=0.5, outline=FLUFF_O)
# motion arcs near springs
arc(150, 300, 66, 66, math.pi*0.7, math.pi*1.5, 6, C('ffffff'), 0.65)
arc(884, 268, 70, 70, math.pi*1.5, math.pi*2.3, 6, C('ffffff'), 0.65)

# downsample 2x2 -> 1024
out = bytearray(1024*1024*3)
for y in range(1024):
    for x in range(1024):
        i = ((2*y)*W + 2*x)*3; j = (y*1024+x)*3
        for ch in range(3):
            out[j+ch] = (px[i+ch] + px[i+3+ch] + px[i+W*3+ch] + px[i+W*3+3+ch] + 2)//4


for y in range(1024):
    for x in range(1024):
        dx = (x/1024-0.5)*2; dy = (y/1024-0.5)*2
        d = dx*dx+dy*dy
        j = (y*1024+x)*3
        if d > 0.55:
            f = 1 - 0.20*min(1, (d-0.55)/0.9)
            out[j] = int(out[j]*f); out[j+1] = int(out[j+1]*f); out[j+2] = int(out[j+2]*f)

def chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag+data) & 0xffffffff)
raw = b''.join(b'\x00' + bytes(out[y*1024*3:(y+1)*1024*3]) for y in range(1024))
png = (b'\x89PNG\r\n\x1a\n'
       + chunk(b'IHDR', struct.pack('>IIBBBBB', 1024, 1024, 8, 2, 0, 0, 0))
       + chunk(b'IDAT', zlib.compress(raw, 9))
       + chunk(b'IEND', b''))

def main():
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'entry.png'), 'wb') as f:
        f.write(png)

if __name__ == '__main__':
    main()
