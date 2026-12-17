# SPDX-License-Identifier: MIT
"""Deny Everything: The Cat on the Keyboard.

A pure-stdlib procedural renderer. Draws one 1024x1024 frame: a huge
orange tabby caught sitting on a chunky keyboard, one paw still planted
on the keys, the other raised in a shrug, wide innocent eyes on the
viewer, a tilted halo, and a monitor behind it glowing with gibberish.
Deterministic: same bytes on every run.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def _blend_px(i, r, g, b, a):
    if a >= 255:
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
    elif a > 0:
        ia = 255 - a
        buf[i] = (r * a + buf[i] * ia) // 255
        buf[i + 1] = (g * a + buf[i + 1] * ia) // 255
        buf[i + 2] = (b * a + buf[i + 2] * ia) // 255


def span(y, x0, x1, col, a=255):
    """Horizontal span with fractional-coverage anti-aliased ends."""
    if y < 0 or y >= H or x1 <= 0 or x0 >= W:
        return
    r, g, b = col
    ix0 = int(math.floor(x0))
    ix1 = int(math.ceil(x1)) - 1
    base = y * W * 3
    for x in range(max(ix0, 0), min(ix1, W - 1) + 1):
        cov = min(x + 1.0, x1) - max(float(x), x0)
        if cov <= 0:
            continue
        _blend_px(base + x * 3, r, g, b, int(a * min(cov, 1.0)))


def fill_rect(x0, y0, x1, y1, col, a=255):
    for y in range(max(int(y0), 0), min(int(math.ceil(y1)), H)):
        span(y, x0, x1, col, a)


def ellipse(cx, cy, rx, ry, col, a=255):
    y0 = max(int(math.floor(cy - ry)), 0)
    y1 = min(int(math.ceil(cy + ry)), H - 1)
    for y in range(y0, y1 + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        span(y, cx - dx, cx + dx, col, a)


def polygon(pts, col, a=255):
    ys = [p[1] for p in pts]
    y0 = max(int(math.floor(min(ys))), 0)
    y1 = min(int(math.ceil(max(ys))), H - 1)
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], col, a)


def rot_ellipse(cx, cy, rx, ry, ang, col, a=255):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(56):
        t = i / 56.0 * math.tau
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    polygon(pts, col, a)


def rrect(x0, y0, x1, y1, rad, col, a=255):
    fill_rect(x0 + rad, y0, x1 - rad, y1, col, a)
    fill_rect(x0, y0 + rad, x1, y1 - rad, col, a)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        ellipse(cx, cy, rad, rad, col, a)


def thick_line(pts, width, col, a=255):
    """Stroke a polyline by stamping discs along it."""
    r = width / 2.0
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(int(dist / max(r * 0.45, 1.0)), 1)
        for s in range(steps + 1):
            t = s / steps
            ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col, a)


def arc_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def lerp_col(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


# ---------------------------------------------------------------- palette
INK = (43, 30, 38)          # warm near-black outline
WALL_TOP = (38, 52, 66)     # deep teal night wall
WALL_BOT = (84, 55, 48)     # warm brown low
LAMP = (255, 190, 110)
DESK = (122, 76, 52)
DESK_D = (92, 54, 38)
BEZEL = (30, 32, 44)
SCREEN = (196, 240, 232)    # pale mint glow
SCREEN_D = (150, 214, 206)
GLYPH = (24, 74, 84)
GLYPH_R = (206, 64, 70)
FUR = (242, 150, 62)        # orange tabby
FUR_L = (250, 182, 96)
FUR_D = (205, 106, 38)
STRIPE = (186, 88, 30)
CREAM = (255, 238, 214)
PINK = (244, 140, 150)
PINK_D = (222, 96, 112)
GREEN = (64, 168, 96)
GOLD = (255, 205, 74)
KEY = (246, 238, 222)
KEY_D = (214, 198, 172)
KEY_TEAL = (64, 168, 164)
KEY_RED = (222, 84, 80)
WHITE = (255, 252, 246)

rng = random.Random(20261217)


def draw_background():
    for y in range(H):
        t = y / H
        c = lerp_col(WALL_TOP, WALL_BOT, t * t * 0.9 + t * 0.1)
        span(y, 0, W, c)
    # warm lamp glow, upper left
    for r in range(430, 0, -14):
        ellipse(96, 70, r, r * 0.82, LAMP, 7)
    ellipse(96, 66, 40, 40, (255, 226, 170), 110)
    # faint wall stars / dust dots so the wall is not flat
    for _ in range(90):
        x = rng.uniform(0, W)
        y = rng.uniform(0, 640)
        ellipse(x, y, rng.uniform(1.5, 3.5), rng.uniform(1.5, 3.5),
                (255, 230, 190), rng.randint(28, 80))
    # desk
    polygon([(0, 806), (W, 782), (W, H), (0, H)], DESK)
    polygon([(0, 806), (W, 782), (W, 800), (0, 824)], DESK_D)
    for i in range(7):  # wood grain strokes
        yy = 838 + i * 27 + rng.uniform(-4, 4)
        pts = [(x, yy + 5 * math.sin(x / 130.0 + i)) for x in range(-10, W + 11, 64)]
        thick_line(pts, 3, DESK_D, 90)


# ---------------------------------------------------------------- monitor
GLYPHS = "asdfjkl;qwertyuiopzxcvbnm1234567890!?#@$%&*"


def glyph_block(x, y, w, h, col):
    """One chunky pseudo-letter: a few strokes inside a cell."""
    kind = rng.randrange(6)
    lw = max(h * 0.20, 3.0)
    if kind == 0:      # vertical + top bar
        thick_line([(x + w * 0.3, y + h), (x + w * 0.3, y)], lw, col)
        thick_line([(x + w * 0.3, y + lw / 2), (x + w * 0.9, y + lw / 2)], lw, col)
    elif kind == 1:    # zigzag
        thick_line([(x, y + h), (x + w * 0.35, y), (x + w * 0.65, y + h),
                    (x + w, y)], lw, col)
    elif kind == 2:    # ring
        pts = arc_pts(x + w / 2, y + h / 2, w * 0.36, h * 0.42, 0, math.tau, 22)
        thick_line(pts, lw, col)
    elif kind == 3:    # cross / x
        thick_line([(x, y), (x + w, y + h)], lw, col)
        thick_line([(x + w, y), (x, y + h)], lw, col)
    elif kind == 4:    # three bars
        for k in range(3):
            yy = y + h * (0.15 + 0.35 * k)
            thick_line([(x, yy), (x + w, yy)], lw, col)
    else:              # hook
        thick_line([(x + w * 0.85, y), (x + w * 0.85, y + h * 0.7),
                    (x + w * 0.2, y + h)], lw, col)


def draw_monitor():
    # stand + neck (mostly behind the cat)
    polygon([(452, 470), (572, 470), (596, 560), (428, 560)], BEZEL)
    ellipse(512, 566, 150, 26, BEZEL)
    # bezel + screen
    rrect(64, 44, 960, 500, 34, INK)
    rrect(74, 54, 950, 490, 28, BEZEL)
    rrect(102, 82, 922, 448, 18, SCREEN)
    # screen gradient sheen
    for i in range(26):
        t = i / 26.0
        fill_rect(102, 82 + i * 7, 922, 89 + i * 7,
                  lerp_col((232, 252, 244), SCREEN, t), 120)
    polygon([(150, 82), (430, 82), (250, 448), (102, 448)], (255, 255, 255), 34)
    # window chrome: title bar + three dots
    fill_rect(102, 82, 922, 126, SCREEN_D)
    for i, c in enumerate((KEY_RED, GOLD, KEY_TEAL)):
        ellipse(140 + i * 44, 104, 13, 13, c)
        ellipse(140 + i * 44, 104, 13, 13, INK, 0)
    fill_rect(300, 96, 560, 112, (255, 255, 255), 130)
    # gibberish lines: big chunky glyphs, denser toward the bottom
    y = 146
    row = 0
    while y < 420:
        gh = 30 + row * 2.2
        x = 128 + (row % 3) * 18
        while x < 880:
            gw = gh * rng.uniform(0.55, 0.8)
            if rng.random() < 0.14:
                x += gw * 0.9  # space
                continue
            col = GLYPH_R if rng.random() < 0.10 else GLYPH
            glyph_block(x, y, gw, gh, col)
            x += gw + 7
        y += gh + 17
        row += 1
    # blinking cursor block, bottom right of the text
    fill_rect(852, 398, 884, 438, GLYPH)
    fill_rect(852, 398, 884, 406, (255, 255, 255), 90)
    # power light
    ellipse(512, 470, 7, 7, (120, 255, 190))


# ---------------------------------------------------------------- keyboard
def key_cap(cx, cy, w, h, col, letter=True, tilt=0.0):
    """One chunky keycap with a darker skirt and a letter smudge."""
    ca, sa = math.cos(tilt), math.sin(tilt)

    def tr(dx, dy):
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    skirt = [tr(-w / 2, -h / 2 + 7), tr(w / 2, -h / 2 + 7),
             tr(w / 2 - 4, h / 2 + 8), tr(-w / 2 + 4, h / 2 + 8)]
    polygon(skirt, lerp_col(col, INK, 0.45))
    top = [tr(-w / 2, -h / 2), tr(w / 2, -h / 2),
           tr(w / 2 - 5, h / 2), tr(-w / 2 + 5, h / 2)]
    polygon(top, col)
    face = [tr(-w / 2 + 7, -h / 2 + 5), tr(w / 2 - 7, -h / 2 + 5),
            tr(w / 2 - 11, h / 2 - 4), tr(-w / 2 + 11, h / 2 - 4)]
    polygon(face, lerp_col(col, WHITE, 0.35))
    if letter and w > 34:
        lx, ly = tr(rng.uniform(-3, 3), rng.uniform(-2, 2))
        glyph_block(lx - w * 0.14, ly - h * 0.20, w * 0.28, h * 0.40,
                    lerp_col(col, INK, 0.62))


def draw_keyboard():
    # board slab in slight perspective, foreground so the keys read
    polygon([(16, 1014), (52, 826), (972, 800), (1008, 1014)], INK)
    polygon([(30, 1004), (64, 836), (960, 810), (994, 1004)],
            (52, 58, 78))
    polygon([(30, 1004), (64, 836), (960, 810), (994, 1004)],
            (70, 78, 104), 160)
    rows = [
        # (y, key h, count, x inset)
        (856, 38, 13, 88),
        (900, 42, 12, 76),
        (946, 46, 11, 66),
        (990, 40, 9, 58),
    ]
    specials = {(0, 0): KEY_RED, (0, 12): KEY_TEAL, (1, 0): KEY_TEAL,
                (2, 10): KEY_RED, (3, 0): KEY_TEAL, (3, 8): GOLD}
    for ri, (cy, kh, count, inset) in enumerate(rows):
        span_w = W - inset * 2
        kw = span_w / count
        for ci in range(count):
            cx = inset + kw * (ci + 0.5)
            if ri == 3 and ci == 4:
                continue  # spacebar drawn below
            col = specials.get((ri, ci), KEY)
            jitter = rng.uniform(-1.5, 1.5)
            key_cap(cx, cy + jitter, kw - 9, kh, col)
    # long spacebar, front centre, slightly squashed on the right end
    key_cap(512, 990, 330, 40, KEY, letter=False)
    thick_line([(430, 990), (596, 990)], 5, KEY_D)
    # a couple of caps already popped loose on the desk
    key_cap(72, 1006, 56, 38, KEY_TEAL, tilt=0.5)
    key_cap(954, 1008, 52, 36, KEY, tilt=-0.4)


# ---------------------------------------------------------------- the cat
def draw_tail():
    pts = arc_pts(838, 760, 150, 120, math.pi * 0.95, math.pi * 1.95, 42)
    thick_line(pts, 74, INK)
    thick_line(pts, 60, FUR)
    for t in (0.18, 0.42, 0.66, 0.88):
        i = int(t * (len(pts) - 1))
        ellipse(pts[i][0], pts[i][1], 30, 30, STRIPE, 170)
    ellipse(pts[-1][0], pts[-1][1], 32, 32, CREAM)


def draw_body():
    # haunches + belly, sitting ON the board
    ellipse(512, 730, 372, 286, INK)
    ellipse(512, 724, 358, 274, FUR)
    ellipse(512, 790, 238, 196, CREAM)          # belly
    ellipse(512, 786, 220, 180, lerp_col(CREAM, FUR_L, 0.25))
    # side stripes on the haunches
    for side in (-1, 1):
        for k in range(3):
            cx = 512 + side * (268 + k * 26)
            cy = 700 + k * 52
            pts = arc_pts(cx, cy, 58, 88, -0.7 if side > 0 else math.pi - 0.7,
                          0.7 if side > 0 else math.pi + 0.7, 20)
            thick_line(pts, 17, STRIPE, 200)
    # chest fluff zigzag
    pts = []
    for i in range(9):
        pts.append((392 + i * 30, 640 + (26 if i % 2 else 0)))
    thick_line(pts, 16, CREAM)


def draw_ear(side):
    base_x = 512 + side * 238
    tip = (512 + side * 318, 96 if side < 0 else 78)
    outer = [(base_x - side * 108, 330), tip, (base_x + side * 96, 286)]
    polygon([(x + (6 if side < 0 else -6), y + 4) for x, y in outer], INK)
    polygon(outer, FUR)
    inner = [(base_x - side * 58, 312), (512 + side * 292, 150 if side < 0 else 134),
             (base_x + side * 52, 282)]
    polygon(inner, PINK)
    inner2 = [(base_x - side * 30, 300), (512 + side * 276, 188 if side < 0 else 174),
              (base_x + side * 26, 284)]
    polygon(inner2, PINK_D, 160)
    # ear tuft
    thick_line([tip, (tip[0] + side * 26, tip[1] - 30)], 9, FUR_D)


def draw_head():
    draw_ear(-1)
    draw_ear(1)
    # cheeks: wide round head with a slightly squashed chin
    ellipse(512, 452, 342, 298, INK)
    ellipse(512, 446, 330, 286, FUR)
    # lighter face mask + muzzle
    ellipse(512, 520, 252, 196, FUR_L, 210)
    ellipse(512, 584, 168, 104, CREAM)
    ellipse(512, 640, 96, 52, CREAM)
    # forehead tabby stripes (the classic M)
    for dx, tilt in ((-104, -0.30), (-36, -0.08), (36, 0.08), (104, 0.30)):
        pts = [(512 + dx + tilt * s, 188 + s) for s in range(0, 62, 10)]
        thick_line(pts, 17, STRIPE, 200)
    # cheek stripes
    for side in (-1, 1):
        for k in range(3):
            y = 486 + k * 44
            pts = [(512 + side * (316 - k * 14), y),
                   (512 + side * (238 - k * 10), y + 16)]
            thick_line(pts, 15, STRIPE, 190)
    # blush
    ellipse(282, 566, 52, 30, PINK, 120)
    ellipse(742, 566, 52, 30, PINK, 120)


def draw_eye(cx, cy, look_dx, look_dy):
    # huge innocent eye: white, green iris, giant pupil, double highlight
    ellipse(cx, cy, 84, 102, INK)
    ellipse(cx, cy, 76, 94, WHITE)
    ellipse(cx + look_dx, cy + look_dy, 52, 66, GREEN)
    ellipse(cx + look_dx, cy + look_dy, 44, 58, lerp_col(GREEN, (16, 60, 40), 0.35))
    ellipse(cx + look_dx, cy + look_dy + 4, 30, 44, (18, 16, 24))
    ellipse(cx + look_dx - 16, cy + look_dy - 26, 17, 22, WHITE)
    ellipse(cx + look_dx + 18, cy + look_dy + 22, 9, 12, WHITE, 230)
    # upper lid line, raised high (caught!)
    pts = arc_pts(cx, cy - 6, 80, 98, math.pi * 1.08, math.pi * 1.92, 30)
    thick_line(pts, 13, INK)
    # lower waterline sheen
    pts = arc_pts(cx, cy + 8, 68, 84, math.pi * 0.18, math.pi * 0.82, 24)
    thick_line(pts, 6, PINK, 110)


def draw_face():
    # raised innocent brows, high and arched
    for side in (-1, 1):
        cx = 512 + side * 128
        pts = arc_pts(cx, 330, 74, 40, math.pi * 1.12, math.pi * 1.88, 24)
        thick_line(pts, 15, STRIPE)
    draw_eye(384, 448, -8, -14)
    draw_eye(640, 448, -8, -14)
    # nose: small pink triangle, slightly upturned
    polygon([(488, 566), (536, 566), (512, 596)], INK)
    polygon([(493, 569), (531, 569), (512, 592)], PINK_D)
    ellipse(503, 575, 7, 4, (255, 210, 216))
    # tiny guilty "o" mouth under the nose, off-centre, one fang peeking
    thick_line([(512, 596), (512, 608)], 7, INK)
    pts = arc_pts(494, 606, 18, 13, math.pi * 0.08, math.pi * 0.92, 16)
    thick_line(pts, 6, INK)
    ellipse(534, 626, 17, 21, INK)
    ellipse(534, 626, 11, 15, (120, 44, 52))
    ellipse(530, 619, 4, 5, (255, 180, 180), 200)
    polygon([(484, 616), (498, 614), (490, 636)], WHITE)
    # whiskers: bold, fanned, slightly drooping on the guilty side
    for side in (-1, 1):
        for k, (dy, droop) in enumerate(((-34, -30), (-4, -2), (26, 30))):
            x0 = 512 + side * 168
            y0 = 578 + dy
            pts = [(x0, y0),
                   (512 + side * 268, y0 + droop * 0.45),
                   (512 + side * 368, y0 + droop)]
            thick_line(pts, 8, INK, 120)
            thick_line([(x, y - 3) for x, y in pts], 6, WHITE, 235)
    # sweat drop flying off the temple: caught!
    drop = [(806, 300), (838, 368), (806, 404), (774, 368)]
    polygon(drop, (120, 205, 240))
    ellipse(806, 372, 30, 32, (120, 205, 240))
    ellipse(794, 356, 9, 14, WHITE, 220)
    thick_line(arc_pts(806, 368, 31, 34, 0, math.tau, 26), 5, INK, 140)


def draw_halo():
    # tilted halo, slipping: innocence, allegedly
    cx, cy, rx, ry, ang = 512, 108, 148, 40, -0.16
    pts = []
    for i in range(49):
        t = i / 48.0 * math.tau
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * math.cos(ang) - ey * math.sin(ang),
                    cy + ex * math.sin(ang) + ey * math.cos(ang)))
    thick_line(pts, 30, GOLD, 70)     # glow
    thick_line(pts, 17, GOLD)
    thick_line([(x, y - 4) for x, y in pts], 6, (255, 240, 180))
    for sx, sy in ((356, 66), (676, 52), (612, 150)):
        thick_line([(sx - 16, sy), (sx + 16, sy)], 6, GOLD)
        thick_line([(sx, sy - 16), (sx, sy + 16)], 6, GOLD)


def draw_paws():
    # LEFT paw raised in a shrug, pads to the viewer: "who, me?"
    thick_line([(300, 700), (216, 640)], 96, INK)
    thick_line([(300, 700), (216, 640)], 82, FUR)
    ellipse(196, 618, 82, 88, INK)
    ellipse(196, 614, 74, 80, FUR_L)
    for dx, dy in ((-46, -56), (-16, -70), (16, -70), (46, -54)):
        ellipse(196 + dx, 614 + dy, 21, 26, INK)
        ellipse(196 + dx, 614 + dy, 17, 22, FUR_L)
        ellipse(196 + dx, 620 + dy, 10, 13, PINK)
    ellipse(196, 640, 40, 34, PINK)   # main pad
    ellipse(184, 628, 13, 10, (255, 205, 212), 200)
    # RIGHT foreleg coming down onto the keys, thick and diagonal
    thick_line([(664, 672), (740, 836)], 132, INK)
    thick_line([(664, 672), (740, 836)], 116, FUR)
    for k in range(3):  # leg stripes
        yy = 716 + k * 42
        thick_line([(664 + k * 16, yy), (736 + k * 16, yy - 12)], 15, STRIPE, 200)
    # the planted paw: big, cream, toes splayed over squashed keys
    rot_ellipse(758, 908, 128, 84, -0.10, INK)
    rot_ellipse(758, 900, 118, 76, -0.10, CREAM)
    rot_ellipse(758, 892, 104, 62, -0.10, lerp_col(CREAM, FUR_L, 0.3))
    for i, dx in enumerate((-78, -28, 24, 74)):
        ty = 856 + abs(dx) * 0.16
        ellipse(758 + dx, ty, 27, 30, CREAM)
        thick_line(arc_pts(758 + dx, ty, 27, 30, math.pi * 1.05,
                           math.pi * 1.95, 16), 6, INK, 150)
        ellipse(758 + dx, ty + 12, 12, 10, PINK, 190)  # toe bean hint
    # claws just peeking: the crime is ongoing
    for dx in (-28, 24):
        polygon([(758 + dx - 7, 884), (758 + dx + 7, 884),
                 (758 + dx, 908)], WHITE)


def draw_flying_keys():
    # caps popped off by the typing frenzy, with motion arcs
    for (cx, cy, tilt, col) in ((150, 700, 0.6, KEY), (884, 664, -0.7, KEY_RED),
                                (828, 560, 0.35, KEY_TEAL)):
        key_cap(cx, cy, 66, 50, col, tilt=tilt)
    # impact starbursts where the paw lands
    for cx, cy in ((618, 838), (902, 852)):
        for k in range(6):
            a = k / 6.0 * math.tau + 0.3
            thick_line([(cx + 16 * math.cos(a), cy + 16 * math.sin(a)),
                        (cx + 40 * math.cos(a), cy + 40 * math.sin(a))],
                       7, GOLD)


def fur_texture():
    """Short deterministic fur strokes + soft blotches: kills flat vector."""
    for _ in range(46):
        x = rng.uniform(150, 880)
        y = rng.uniform(180, 940)
        ellipse(x, y, rng.uniform(30, 90), rng.uniform(16, 44),
                FUR_L if rng.random() < 0.5 else FUR_D, 26)
    for _ in range(950):
        # sample inside head or body ellipse
        if rng.random() < 0.55:
            cx, cy, rx, ry = 512, 446, 322, 278
        else:
            cx, cy, rx, ry = 512, 724, 348, 264
        t = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.random()) * 0.97
        x = cx + rx * rr * math.cos(t)
        y = cy + ry * rr * math.sin(t)
        if y > 800:
            continue
        ang = math.atan2(y - cy, x - cx) + rng.uniform(-0.5, 0.5) + 1.2
        ln = rng.uniform(9, 22)
        col = STRIPE if rng.random() < 0.34 else (
            FUR_L if rng.random() < 0.5 else FUR_D)
        thick_line([(x, y), (x + ln * math.cos(ang), y + ln * math.sin(ang))],
                    rng.uniform(2.2, 3.6), col, rng.randint(36, 84))


def grain_and_vignette():
    # vignette darkening toward corners
    for y in range(H):
        dy = (y - 512) / 512.0
        base = y * W * 3
        for x in range(W):
            dx = (x - 512) / 512.0
            d = dx * dx + dy * dy
            if d > 0.55:
                f = 1.0 - 0.30 * min((d - 0.55) / 1.45, 1.0)
                i = base + x * 3
                buf[i] = int(buf[i] * f)
                buf[i + 1] = int(buf[i + 1] * f)
                buf[i + 2] = int(buf[i + 2] * f)
    # fine deterministic grain in 2x2 blocks: paper texture without
    # blowing the PNG past the 1 MiB gate
    noise = random.Random(987654321).randbytes((W // 2) * (H // 2))
    amp = 15
    for by in range(H // 2):
        for bx in range(W // 2):
            d = (noise[by * (W // 2) + bx] - 128) * amp // 128
            if d == 0:
                continue
            for yy in (by * 2, by * 2 + 1):
                i = (yy * W + bx * 2) * 3
                for _ in range(2):
                    buf[i] = min(255, max(0, buf[i] + d))
                    buf[i + 1] = min(255, max(0, buf[i + 1] + d))
                    buf[i + 2] = min(255, max(0, buf[i + 2] + d))
                    i += 3


def render():
    draw_background()
    draw_monitor()
    draw_tail()
    draw_body()
    draw_head()
    fur_texture()
    draw_keyboard()
    draw_face()
    draw_halo()
    draw_paws()
    draw_flying_keys()
    grain_and_vignette()


def write_png(path):
    raw = bytearray()
    stride = W * 3
    prev = bytes(stride)
    for y in range(H):
        row = bytes(buf[y * stride:(y + 1) * stride])
        # Paeth-ish choice: try Sub filter, keep whichever sums smaller
        sub = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 0xFF
        up = bytearray(stride)
        for i in range(stride):
            up[i] = (row[i] - prev[i]) & 0xFF
        def cost(b):
            return sum(v if v < 128 else 256 - v for v in b[::7])
        best = min(((cost(row), 0, row), (cost(sub), 1, bytes(sub)),
                    (cost(up), 2, bytes(up))))
        raw.append(best[1])
        raw.extend(best[2])
        prev = row

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    os.makedirs(OUT_DIR, exist_ok=True)
    write_png(os.path.join(OUT_DIR, "entry.png"))


if __name__ == "__main__":
    main()
