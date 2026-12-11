"""The Fridge at 3 A.M. -- one deterministic PNG, Python stdlib only.

Story in one frame: the leftovers are holding an emergency meeting around
a plate-table (broccoli chairs it, gavel raised), while the milk carton,
on guard duty with a cap and flashlight, has just caught the cake slice
sneaking away -- a bite missing, frosting all over its mouth, hands up.
A little clock reads three. No words: the food tells it.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2                      # supersample, then box-downsample for clean edges
CW, CH = W * SS, H * SS

# palette ---------------------------------------------------------------
INK    = (24, 30, 58)       # outline navy
NIGHT  = (10, 14, 38)
NIGHT2 = (22, 30, 68)
ICE    = (196, 228, 244)
ICE2   = (148, 196, 228)
ICE3   = (226, 244, 252)
SHELF  = (240, 250, 255)
STEEL  = (120, 160, 196)
GLOW   = (255, 236, 160)
WHITE  = (252, 253, 255)
CREAM  = (255, 244, 214)
MILKBLUE = (52, 120, 216)
CAPRED = (226, 62, 72)
GREEN  = (62, 176, 92)
GREEN_D = (34, 128, 66)
GREEN_L = (120, 214, 130)
ORANGE = (248, 138, 44)
PINK   = (250, 140, 178)
PINK_D = (226, 92, 140)
CHOCO  = (122, 72, 44)
CHOCO_D = (92, 50, 30)
YELLOW = (252, 202, 64)
CHEESE = (252, 188, 52)
RED    = (228, 64, 64)
PURPLE = (138, 96, 200)
BROWN  = (160, 104, 58)
SKIN   = (255, 214, 170)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    # -- low level spans -------------------------------------------------
    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0
            b = 1.0 - a
            r, g, bl = col
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(px[i] * b + r * a)
                px[i + 1] = int(px[i + 1] * b + g * a)
                px[i + 2] = int(px[i + 2] * b + bl * a)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
        for y in range(max(0, y0), min(CH, y1 + 1)):
            t = (y - y0) / max(1, y1 - y0)
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(y, x0, x1, col)

    # -- shapes (coords in 1024 space) -----------------------------------
    def rect(self, x0, y0, x1, y1, col, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for y in range(y0, y1 + 1):
            dy = (y / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(y, (cx - dx) * SS, (cx + dx) * SS, col, alpha)

    def circle(self, cx, cy, r, col, alpha=255):
        self.ellipse(cx, cy, r, r, col, alpha)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=255):
        self.rect(x0 + r, y0, x1 - r, y1, col, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, col, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, col, alpha)

    def poly(self, pts, col, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(CH - 1, int(max(ys))) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if y1 == y2:
                    continue
                if min(y1, y2) <= y < max(y1, y2):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], col, alpha)

    def line(self, p1, p2, width, col, alpha=255):
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * width / 2, dx / ln * width / 2
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
        self.circle(x1, y1, width / 2, col, alpha)
        self.circle(x2, y2, width / 2, col, alpha)

    def outline(self, pts, width, col=INK, close=True):
        n = len(pts) if close else len(pts) - 1
        for i in range(n):
            self.line(pts[i], pts[(i + 1) % len(pts)], width, col)

    def arc(self, cx, cy, r, a0, a1, width, col, ry=None):
        ry = r if ry is None else ry
        steps = max(8, int(abs(a1 - a0) * r / 6))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + r * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev, p, width, col)
            prev = p

    def ring(self, cx, cy, rx, ry, width, col):
        self.arc(cx, cy, rx, 0, math.tau, width, col, ry=ry)


def bez(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def blob(cv, cx, cy, rx, ry, col, wobble=0.06, seed=0):
    """Slightly wobbly filled blob with an ink outline."""
    pts = []
    for i in range(40):
        a = i / 40 * math.tau
        w = 1 + wobble * math.sin(a * 5 + seed) + wobble * 0.6 * math.sin(a * 9 + seed * 2)
        pts.append((cx + rx * w * math.cos(a), cy + ry * w * math.sin(a)))
    cv.poly(pts, col)
    cv.outline(pts, 7)
    return pts


def eyes(cv, cx, cy, gap, r=17, look=(0, 0), lid=0.0):
    for s in (-1, 1):
        ex = cx + s * gap
        cv.ellipse(ex, cy, r, r * 1.18, WHITE)
        cv.ring(ex, cy, r, r * 1.18, 5, INK)
        cv.circle(ex + look[0], cy + look[1], r * 0.46, INK)
        cv.circle(ex + look[0] + r * 0.16, cy + look[1] - r * 0.18, r * 0.15, WHITE)
        if lid:
            cv.ellipse(ex, cy - r * 1.18 + lid, r + 2, lid, INK)


def brow(cv, cx, cy, gap, tilt=10, w=34):
    cv.line((cx - gap - w / 2, cy - tilt), (cx - gap + w / 2, cy + tilt), 9, INK)
    cv.line((cx + gap - w / 2, cy + tilt), (cx + gap + w / 2, cy - tilt), 9, INK)


def cheek(cv, cx, cy, gap, col=PINK):
    for s in (-1, 1):
        cv.ellipse(cx + s * gap, cy, 20, 12, col, alpha=150)


# ---------------------------------------------------------------- scene
def draw(cv):
    # night kitchen around the open fridge
    cv.vgrad(0, 0, W, H, NIGHT2, NIGHT)
    for (x, y, r) in ((60, 120, 4), (950, 90, 5), (40, 420, 3), (975, 380, 4),
                      (70, 800, 4), (960, 760, 3), (120, 60, 3), (900, 40, 3)):
        cv.circle(x, y, r, (190, 205, 255), alpha=170)
    cv.circle(52, 210, 26, (232, 238, 255))          # moon sliver at the edge
    cv.circle(66, 200, 23, NIGHT2)

    # fridge body: outer shell, icy interior
    cv.rrect(78, 36, 946, 988, 42, (58, 84, 130))
    cv.rrect(92, 50, 932, 974, 34, STEEL)
    cv.vgrad(118, 76, 906, 948, ICE3, ICE2)
    cv.rrect(118, 76, 906, 948, 24, ICE, alpha=90)
    # cold back-wall ribs
    for x in range(170, 900, 92):
        cv.rect(x, 92, x + 10, 930, WHITE, alpha=46)
    # door edge swung open on the right
    cv.poly([(906, 76), (946, 120), (946, 930), (906, 948)], (86, 122, 168))
    cv.poly([(906, 76), (946, 120), (946, 930), (906, 948)], INK, alpha=0)
    cv.line((906, 76), (906, 948), 7, INK)

    # fridge bulb + halo, top centre-left
    for r, a in ((210, 26), (150, 34), (96, 46), (56, 70)):
        cv.circle(300, 132, r, GLOW, alpha=a)
    cv.rrect(262, 84, 338, 108, 10, STEEL)
    cv.circle(300, 132, 30, (255, 248, 205))
    cv.ring(300, 132, 30, 30, 6, INK)
    for a in (0.5, 1.1, 1.7, 2.3, 2.9):
        cv.line((300 + 44 * math.cos(a), 132 + 44 * math.sin(a)),
                (300 + 62 * math.cos(a), 132 + 62 * math.sin(a)), 7, YELLOW)

    # little clock: three o'clock, top right
    cv.circle(806, 158, 62, WHITE)
    cv.ring(806, 158, 62, 62, 10, CAPRED)
    for i in range(12):
        a = i / 12 * math.tau
        cv.circle(806 + 47 * math.cos(a), 158 + 47 * math.sin(a),
                  6 if i % 3 == 0 else 3.5, INK)
    cv.line((806, 158), (806, 118), 11, INK)          # minute hand up
    cv.line((806, 158), (842, 158), 13, INK)          # hour hand on three
    cv.circle(806, 158, 9, CAPRED)

    # top shelf with sleepy jars
    shelf(cv, 300)
    jar(cv, 470, 300, 62, 96, (250, 170, 60), "jam")
    jar(cv, 585, 300, 56, 84, (120, 200, 120), "pickle")
    jar(cv, 692, 300, 58, 90, (240, 110, 130), "jam2")
    # hanging sausage links, top left corner of shelf
    for i in range(3):
        x = 168 + i * 46
        cv.ellipse(x, 226 + (i % 2) * 14, 24, 44, (196, 92, 76))
        cv.ring(x, 226 + (i % 2) * 14, 24, 44, 6, INK)
        cv.ellipse(x - 8, 206 + (i % 2) * 14, 7, 16, WHITE, alpha=90)

    # ---- meeting characters behind the table (drawn before table) ----
    broccoli(cv)      # chairman, centre
    egg(cv)           # sleepy, left of chairman
    cheese(cv)        # right of chairman, taking notes

    # the plate-table
    cv.ellipse(548, 736, 292, 104, INK)
    cv.ellipse(548, 724, 292, 104, WHITE)
    cv.ellipse(548, 720, 238, 80, (214, 236, 248))
    cv.ring(548, 720, 238, 80, 5, STEEL)
    # poker chips + cards on the table: the meeting is also a card game
    for (x, y, c) in ((452, 726, RED), (486, 744, MILKBLUE), (618, 738, GREEN),
                      (648, 716, PURPLE), (560, 756, YELLOW)):
        cv.ellipse(x, y, 24, 13, c)
        cv.ring(x, y, 24, 13, 4, WHITE)
        cv.ellipse(x, y - 6, 24, 13, c)
        cv.ring(x, y - 6, 24, 13, 4, WHITE)
    card(cv, 520, 700, -18)
    card(cv, 586, 694, 14)
    # the agenda: one sheet, three ruled lines, a big red circle round item one
    agenda = [(452, 758), (540, 744), (552, 800), (464, 814)]
    cv.poly(agenda, WHITE)
    cv.outline(agenda, 5)
    for i in range(3):
        cv.line((466, 770 + i * 15), (534, 758 + i * 15), 5, STEEL)
    cv.ring(500, 766, 34, 13, 6, RED)
    # tiny mug of something steaming
    cv.rrect(408, 676, 452, 716, 8, CAPRED)
    cv.arc(458, 696, 16, -1.2, 1.2, 7, CAPRED)
    cv.arc(424, 652, 14, math.pi * 0.9, math.pi * 1.9, 6, WHITE)
    cv.arc(442, 640, 12, math.pi * 0.9, math.pi * 1.9, 6, WHITE)

    # ---- foreground: milk guard (left) and caught cake (right) ----
    milk_guard(cv)
    cake(cv)

    # flashlight beam from milk to cake (over table, under faces' glare)
    cv.poly([(428, 600), (752, 566), (752, 706), (428, 648)], GLOW, alpha=78)
    cv.poly([(428, 610), (752, 592), (752, 682), (428, 640)], (255, 248, 205), alpha=64)
    cv.ellipse(752, 636, 24, 70, GLOW, alpha=66)

    # bottom crisper drawer with sleeping carrots
    cv.rrect(150, 856, 874, 946, 20, (170, 214, 238), alpha=210)
    cv.rrect(150, 856, 874, 946, 20, INK, alpha=0)
    cv.outline([(170, 856), (854, 856), (874, 876), (874, 926),
                (854, 946), (170, 946), (150, 926), (150, 876)], 7)
    cv.rrect(438, 868, 586, 884, 8, STEEL)
    for (x, flip) in ((300, 1), (470, -1), (640, 1)):
        carrot_sleep(cv, x, 916, flip)

    # cold mist spilling along the floor of the fridge
    for (x, y, rx) in ((240, 838, 130), (470, 852, 160), (720, 840, 140),
                       (360, 824, 100), (620, 826, 110)):
        cv.ellipse(x, y, rx, 26, WHITE, alpha=66)
    # frosting footprints: cake's escape route across the shelf
    for (x, y, a) in ((700, 828, 0.4), (656, 846, -0.3), (612, 830, 0.3)):
        cv.ellipse(x, y, 22, 11, PINK, alpha=200)
        cv.circle(x + 24, y - 6, 7, PINK, alpha=200)


def shelf(cv, y):
    cv.rect(130, y, 894, y + 16, SHELF)
    cv.rect(130, y + 16, 894, y + 24, STEEL)
    cv.line((130, y), (894, y), 6, INK)


def jar(cv, cx, base, w, h, col, kind):
    cv.rrect(cx - w / 2, base - h, cx + w / 2, base, 14, (235, 248, 255), alpha=190)
    cv.rrect(cx - w / 2 + 7, base - h + 26, cx + w / 2 - 7, base - 7, 10, col)
    cv.rrect(cx - w / 2 - 3, base - h - 16, cx + w / 2 + 3, base - h + 4, 7, CAPRED)
    cv.outline([(cx - w / 2, base - h), (cx + w / 2, base - h),
                (cx + w / 2, base), (cx - w / 2, base)], 6)
    # sleepy closed eyes
    for s in (-1, 1):
        cv.arc(cx + s * w * 0.22, base - h * 0.52, 9, 0.15 * math.pi,
               0.85 * math.pi, 6, INK)
    cv.arc(cx, base - h * 0.34, 8, 0.1 * math.pi, 0.9 * math.pi, 5, INK)
    if kind == "pickle":
        for dx in (-14, 12):
            cv.ellipse(cx + dx, base - 34, 10, 24, GREEN_D)


def broccoli(cv):
    cx, cy = 548, 470
    # stalk body in a little suit
    cv.poly([(cx - 52, 690), (cx - 38, 540), (cx + 38, 540), (cx + 52, 690)],
            (150, 214, 150))
    cv.outline([(cx - 52, 690), (cx - 38, 540), (cx + 38, 540), (cx + 52, 690)], 7)
    cv.poly([(cx - 30, 690), (cx, 566), (cx + 30, 690)], (44, 58, 96))  # jacket
    cv.poly([(cx - 14, 690), (cx, 600), (cx + 14, 690)], WHITE)          # shirt
    cv.poly([(cx, 596), (cx - 11, 618), (cx, 668), (cx + 11, 618)], CAPRED)  # tie
    # other arm pointing at the agenda (the table)
    cv.line((cx - 44, 600), (cx - 118, 656), 30, (150, 214, 150))
    cv.circle(cx - 124, 660, 20, GREEN_L)
    cv.ring(cx - 124, 660, 20, 20, 6, INK)
    # floret hair: big green afro of bumps
    bumps = [(-88, 26, 56), (-52, -34, 66), (6, -58, 72), (62, -36, 64),
             (92, 22, 54), (-30, 6, 62), (36, 2, 60), (0, -18, 66)]
    for dx, dy, r in bumps:
        cv.circle(cx + dx, cy + dy, r + 4, INK)
    for dx, dy, r in bumps:
        cv.circle(cx + dx, cy + dy, r, GREEN)
    for dx, dy, r in bumps:
        cv.circle(cx + dx - r * 0.3, cy + dy - r * 0.32, r * 0.34, GREEN_L, alpha=170)
    # face on the front floret
    eyes(cv, cx, cy + 26, 34, r=19, look=(-6, 2))
    brow(cv, cx, cy - 8, 34, tilt=12, w=40)
    # round glasses
    cv.ring(cx - 34, cy + 26, 30, 30, 6, INK)
    cv.ring(cx + 34, cy + 26, 30, 30, 6, INK)
    cv.line((cx - 4, cy + 20), (cx + 4, cy + 20), 6, INK)
    # open mouth, mid-speech
    cv.ellipse(cx, cy + 78, 24, 30, (110, 36, 44))
    cv.ring(cx, cy + 78, 24, 30, 6, INK)
    cv.ellipse(cx, cy + 94, 15, 12, PINK)
    cheek(cv, cx, cy + 62, 62)
    # arm raised with gavel, drawn over the florets so it reads
    cv.line((cx + 58, 566), (cx + 132, 472), 38, INK)
    cv.line((cx + 58, 566), (cx + 132, 472), 27, (150, 214, 150))
    cv.circle(cx + 136, 466, 21, GREEN_L)
    cv.ring(cx + 136, 466, 21, 21, 6, INK)
    cv.line((cx + 142, 460), (cx + 184, 402), 13, BROWN)                 # handle
    cv.rrect(cx + 140, 366, cx + 224, 410, 12, CHOCO)                    # gavel head
    cv.outline([(cx + 140, 366), (cx + 224, 366), (cx + 224, 410),
                (cx + 140, 410)], 7)
    cv.rect(cx + 140, 380, cx + 224, 394, YELLOW)


def egg(cv):
    cx, cy = 428, 562
    blob(cv, cx, cy, 62, 80, WHITE, wobble=0.03, seed=2)
    cv.circle(cx, cy + 58, 34, YELLOW)               # yolk belly
    cv.ring(cx, cy + 58, 34, 34, 6, INK)
    # sleep mask pushed up on forehead
    cv.rrect(cx - 58, cy - 96, cx + 58, cy - 62, 16, PURPLE)
    cv.outline([(cx - 58, cy - 96), (cx + 58, cy - 96),
                (cx + 58, cy - 62), (cx - 58, cy - 62)], 6)
    cv.circle(cx - 26, cy - 79, 7, GLOW)
    cv.circle(cx + 18, cy - 79, 5, GLOW)
    eyes(cv, cx, cy - 26, 28, r=15, look=(7, 0), lid=10)
    cv.arc(cx, cy + 2, 13, 0.15 * math.pi, 0.85 * math.pi, 6, INK)
    cheek(cv, cx, cy - 2, 50)
    # little arm holding a card fan
    cv.line((cx + 62, cy + 40), (cx + 104, cy + 78), 22, WHITE)
    card(cv, cx + 118, cy + 86, -24, small=True)
    card(cv, cx + 138, cy + 92, 10, small=True)


def cheese(cv):
    pts = [(652, 648), (652, 462), (796, 648)]       # wedge
    cv.poly(pts, CHEESE)
    cv.outline(pts, 8)
    cv.poly([(652, 648), (796, 648), (796, 672), (652, 672)], (226, 158, 36))
    cv.outline([(652, 648), (796, 648), (796, 672), (652, 672)], 7)
    for (x, y, r) in ((700, 596, 20), (752, 622, 15), (688, 530, 12), (740, 566, 10)):
        cv.circle(x, y, r, (226, 158, 36))
        cv.ring(x, y, r, r, 5, (190, 126, 26))
    eyes(cv, 706, 556, 25, r=14, look=(-7, 3))
    brow(cv, 706, 530, 25, tilt=-8, w=30)
    cv.arc(706, 588, 13, 1.15 * math.pi, 1.85 * math.pi, 6, INK)  # worried frown
    cheek(cv, 706, 584, 44, col=ORANGE)
    # pencil + notepad: taking the minutes
    cv.line((772, 616), (812, 566), 19, CHEESE)
    cv.circle(815, 562, 15, CHEESE)
    cv.ring(815, 562, 15, 15, 6, INK)
    cv.line((815, 562), (848, 512), 11, YELLOW)
    cv.poly([(848, 512), (837, 500), (826, 524)], SKIN)
    cv.circle(841, 510, 5, INK)


def card(cv, cx, cy, ang, small=False):
    w, h = (34, 48) if small else (44, 62)
    a = math.radians(ang)
    pts = []
    for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)):
        pts.append((cx + dx * math.cos(a) - dy * math.sin(a),
                    cy + dx * math.sin(a) + dy * math.cos(a)))
    cv.poly(pts, WHITE)
    cv.outline(pts, 5)
    cv.circle(cx, cy, 9 if not small else 7, RED)
    cv.circle(cx, cy - h * 0.28, 5, INK)


def milk_guard(cv):
    x0, x1, top, base = 150, 322, 372, 838
    cx = (x0 + x1) / 2
    # carton body
    cv.rrect(x0, top + 92, x1, base, 16, WHITE)
    cv.outline([(x0, top + 92), (x1, top + 92), (x1, base), (x0, base)], 8)
    # folded gable top
    gable = [(x0, top + 92), (cx - 34, top + 18), (cx + 34, top + 18), (x1, top + 92)]
    cv.poly(gable, (214, 234, 252))
    cv.outline(gable, 8)
    cv.line((cx - 34, top + 18), (cx + 34, top + 18), 10, MILKBLUE)
    cv.line((cx, top + 18), (cx, top + 92), 6, STEEL)
    # blue label band + cow spot
    cv.rect(x0 + 4, 640, x1 - 4, 742, MILKBLUE)
    cv.ellipse(cx - 42, 690, 34, 24, WHITE, alpha=235)
    cv.ellipse(cx + 40, 706, 26, 19, WHITE, alpha=235)
    cv.circle(cx, 690, 21, WHITE)
    cv.ring(cx, 690, 21, 21, 5, INK)
    cv.circle(cx - 7, 686, 3.5, INK); cv.circle(cx + 7, 686, 3.5, INK)
    cv.arc(cx, 694, 8, 0.1 * math.pi, 0.9 * math.pi, 4, INK)
    # guard cap
    cv.ellipse(cx, top + 66, 96, 40, (38, 62, 120))
    cv.rrect(cx - 96, top + 52, cx + 96, top + 92, 14, (38, 62, 120))
    cv.ellipse(cx + 66, top + 94, 62, 15, INK)       # brim toward the cake
    cv.circle(cx, top + 66, 17, YELLOW)              # badge
    cv.ring(cx, top + 66, 17, 17, 5, INK)
    cv.circle(cx, top + 66, 6, CAPRED)
    # stern face, eyes locked on the cake
    eyes(cv, cx, 556, 38, r=20, look=(9, 3))
    brow(cv, cx, 518, 38, tilt=16, w=46)
    cv.line((cx - 26, 612), (cx + 26, 606), 9, INK)  # flat unimpressed mouth
    cheek(cv, cx, 594, 64, col=(170, 200, 240))
    # arm with flashlight, aimed right at the cake
    cv.line((x1 - 8, 664), (x1 + 50, 634), 34, WHITE)
    cv.circle(x1 + 54, 630, 20, WHITE)
    cv.ring(x1 + 54, 630, 20, 20, 6, INK)
    cv.rrect(x1 + 38, 600, x1 + 104, 648, 10, CAPRED)   # torch body
    cv.outline([(x1 + 38, 600), (x1 + 104, 600), (x1 + 104, 648),
                (x1 + 38, 648)], 7)
    cv.ellipse(x1 + 104, 624, 12, 26, (255, 248, 205))
    cv.ring(x1 + 104, 624, 12, 26, 6, INK)
    # other arm: hand on hip
    cv.line((x0 + 6, 648), (x0 - 34, 716), 32, WHITE)
    cv.line((x0 - 34, 716), (x0 + 26, 748), 32, WHITE)
    cv.circle(x0 + 30, 750, 19, WHITE)
    cv.ring(x0 + 30, 750, 19, 19, 6, INK)
    # little boots
    cv.rrect(x0 + 18, base - 6, x0 + 78, base + 26, 10, INK)
    cv.rrect(x1 - 78, base - 6, x1 - 18, base + 26, 10, INK)


def cake(cv):
    # slice: tall back on the right, point toward the meeting
    body = [(700, 700), (884, 560), (884, 812), (700, 812)]
    cv.poly(body, CREAM)
    cv.outline(body, 8)
    # sponge layers
    cv.poly([(700, 700), (884, 560), (884, 612), (700, 736)], PINK)
    cv.poly([(700, 764), (884, 688), (884, 736), (700, 796)], PINK)
    cv.line((700, 736), (884, 612), 6, PINK_D)
    cv.line((700, 796), (884, 736), 6, PINK_D)
    # frosting cap with drips
    cap = [(692, 706), (876, 552), (892, 552), (892, 600)]
    for i in range(6):
        x = 892 - i * 34
        cap.append((x - 14, 600 + (26 if i % 2 else 8) + i * 4))
        cap.append((x - 30, 596 + i * 5))
    cap.append((692, 736))
    cv.poly(cap, PINK)
    cv.outline(cap, 7)
    # bite scallops bitten into the frosting's top edge
    for (bx, by) in ((838, 578), (862, 560), (884, 578)):
        cv.arc(bx, by, 17, math.pi * 0.95, math.pi * 1.95, 8, PINK_D)
        cv.arc(bx, by, 17, math.pi * 1.05, math.pi * 1.85, 5, INK)
    for (x, y) in ((820, 596), (856, 606), (884, 620)):
        cv.circle(x, y, 6, PINK_D)
    # cherry, still on duty, looking innocent too
    cv.circle(744, 574, 27, RED)
    cv.ring(744, 574, 27, 27, 7, INK)
    cv.ellipse(733, 563, 9, 6, WHITE, alpha=200)
    cv.arc(748, 550, 20, math.pi * 1.05, math.pi * 1.75, 7, GREEN_D)
    # guilty face: side-eye toward the milk, frosting moustache
    eyes(cv, 800, 668, 34, r=19, look=(-10, -2))
    brow(cv, 800, 630, 34, tilt=-12, w=40)
    for dx in (-26, -9, 9, 26):
        cv.circle(800 + dx, 714, 11, (255, 238, 246))
    cv.ellipse(800, 710, 38, 13, (255, 238, 246))
    cv.arc(800, 712, 38, 0.05 * math.pi, 0.95 * math.pi, 5, PINK_D, ry=14)
    for (x, y) in ((752, 736), (842, 742), (800, 752)):
        cv.circle(x, y, 5, CHOCO)
    cv.arc(800, 720, 16, 1.1 * math.pi, 1.9 * math.pi, 7, CHOCO_D)
    cheek(cv, 800, 700, 64)
    # hands up: caught!
    cv.line((884, 700), (936, 612), 28, CREAM)
    cv.circle(940, 602, 22, CREAM)
    cv.ring(940, 602, 22, 22, 6, INK)
    for a in (-0.9, -0.45, 0.0, 0.45):
        cv.line((940, 592), (940 + 30 * math.sin(a), 592 - 30 * math.cos(a)), 9, CREAM)
        cv.line((940, 592), (940 + 30 * math.sin(a), 592 - 30 * math.cos(a)), 4, INK)
    cv.line((706, 756), (652, 690), 28, CREAM)
    cv.circle(646, 680, 21, CREAM)
    cv.ring(646, 680, 21, 21, 6, INK)
    # tiptoe feet, mid-sneak
    cv.ellipse(748, 830, 34, 15, CHOCO)
    cv.ring(748, 830, 34, 15, 6, INK)
    cv.ellipse(852, 822, 34, 15, CHOCO)
    cv.ring(852, 822, 34, 15, 6, INK)


def carrot_sleep(cv, cx, cy, flip):
    pts = [(cx - 64 * flip, cy - 16), (cx + 52 * flip, cy - 20),
           (cx + 74 * flip, cy + 2), (cx - 44 * flip, cy + 18)]
    cv.poly(pts, ORANGE)
    cv.outline(pts, 6)
    for dx in (-30, 6, 40):
        cv.line((cx + dx * flip, cy - 12), (cx + (dx + 8) * flip, cy + 12),
                6, (206, 102, 28))
    for a in (-0.5, 0.0, 0.5):                       # leafy top
        cv.line((cx - 62 * flip, cy - 8),
                (cx - 94 * flip, cy - 8 + a * 40), 11, GREEN)
    cv.arc(cx + 44 * flip, cy - 2, 9, 0.15 * math.pi, 0.85 * math.pi, 6, INK)


# ---------------------------------------------------------------- output
def downsample(cv):
    out = bytearray(W * H * 3)
    px = cv.px
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = r0 + CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    return out


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw(cv)
    rgb = downsample(cv)
    if len(sys.argv) > 1:
        path = sys.argv[1]
    elif os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        path = "entry.png"
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    n = write_png(path, rgb)
    print(f"wrote {path} {W}x{H} {n} bytes")


if __name__ == "__main__":
    main()
