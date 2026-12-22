#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A procedural flat illustration rendered with the Python standard library
only (no PIL, no network, no randomness). The scene is drawn with a small
scanline rasterizer at 2048x2048 (2x supersampling), box-downscaled to
exactly 1024x1024, and written as a PNG via zlib/struct.

An orange tabby sits bolt upright beside a tipped-over coffee mug,
front paws placed neatly together, tail curled tidily in front, eyes
wide and staring up and away from the spill. A trail of coffee paw
prints leads from the puddle straight to the cat. The cat, clearly,
did not knock over that mug.
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor
W = SIZE * SS
H = SIZE * SS

# ---------------------------------------------------------------- palette
OUTLINE = (92, 53, 30)
WALL_TOP = (251, 238, 210)
WALL_BOT = (244, 216, 168)
BASEBOARD = (232, 196, 148)
TABLE = (178, 118, 68)
TABLE_EDGE = (204, 144, 86)
TABLE_LINE = (148, 92, 50)
TABLE_GRAIN = (192, 132, 80)
WINDOW_GLASS = (186, 226, 238)
WINDOW_SKY = (214, 240, 244)
SUN = (252, 214, 110)
HILL = (150, 198, 140)
FRAME = (255, 250, 238)

CAT = (244, 148, 56)
CAT_LIGHT = (251, 182, 96)
CAT_DARK = (206, 102, 32)
CAT_CREAM = (255, 240, 214)
PINK = (245, 152, 152)
BLUSH = (250, 186, 152)
EYE_GREEN = (64, 158, 92)
BLACK = (38, 28, 24)
WHITE = (255, 255, 255)

MUG = (36, 152, 162)
MUG_DARK = (24, 114, 126)
MUG_LIGHT = (96, 196, 202)
MUG_BAND = (252, 214, 110)
COFFEE = (94, 54, 29)
COFFEE_DARK = (64, 35, 17)
COFFEE_LIGHT = (154, 100, 58)
STEAM = (255, 252, 244)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ------------------------------------------------------------- rasterizer
class Canvas:
    """RGB canvas drawn in 1024-space coordinates, stored at SS scale."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = y * W * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill_all(self, color):
        self.px[:] = bytes(color) * (W * H)

    def rect(self, x, y, w, h, color):
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), color)

    def ellipse_alpha(self, cx, cy, rx, ry, color, alpha):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        inv = 1.0 - alpha
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            if yy < 0 or yy >= H:
                continue
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            x0 = max(0, int(cx - dx))
            x1 = min(W - 1, int(cx + dx))
            base = yy * W * 3
            for xx in range(x0, x1 + 1):
                i = base + xx * 3
                self.px[i] = int(self.px[i] * inv + color[0] * alpha)
                self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha)
                self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha)

    def polygon(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) / (y2 - y1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def capsule(self, x1, y1, x2, y2, r, color):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * r, dx / length * r
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, r, color)
        self.circle(x2, y2, r, color)

    def polyline(self, points, r, color):
        for i in range(len(points) - 1):
            self.capsule(points[i][0], points[i][1],
                         points[i + 1][0], points[i + 1][1], r, color)

    def bezier(self, p0, p1, p2, p3, r, color, steps=36):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        self.polyline(pts, r, color)
        return pts

    def arc(self, cx, cy, rx, ry, a0, a1, r, color, steps=40):
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, r, color)

    def rotated_ellipse(self, cx, cy, ra, rb, angle_deg, color):
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(64):
            t = 2 * math.pi * i / 64
            ex, ey = ra * math.cos(t), rb * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color)

    def rounded_rect(self, x, y, w, h, r, color):
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for i in range(9):
                a = math.radians(a0 + 90 * i / 8)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polygon(pts, color)


# ------------------------------------------------------------------ scene
def draw_background(c):
    # Warm kitchen wall, gentle vertical gradient.
    for yy in range(0, 700 * SS):
        c._span(yy, 0, W - 1, lerp(WALL_TOP, WALL_BOT, yy / (700 * SS)))

    # Morning window, top right. Hills are polygons clipped to the
    # window interior so they never spill onto the wall.
    c.rounded_rect(696, 66, 256, 270, 20, WINDOW_SKY)
    c.circle(884, 140, 40, SUN)
    for cx, cy, rx, ry, color in ((790, 348, 140, 58, HILL),
                                  (912, 356, 110, 50, (128, 184, 124))):
        pts = []
        for i in range(25):
            x = 702 + (944 - 702) * i / 24
            t = (x - cx) / rx
            y = cy - ry * math.sqrt(max(0.0, 1 - t * t)) if abs(t) < 1 else 330
            pts.append((x, min(y, 330)))
        pts += [(944, 330), (702, 330)]
        c.polygon(pts, color)
    c.rect(816, 66, 14, 270, FRAME)
    c.rect(696, 192, 256, 14, FRAME)
    c.rect(688, 58, 272, 14, FRAME)
    c.rect(688, 330, 272, 14, FRAME)
    c.rect(688, 58, 14, 286, FRAME)
    c.rect(946, 58, 14, 286, FRAME)
    c.rect(676, 344, 296, 16, BASEBOARD)  # sill

    # Small framed fish picture, top left.
    c.rounded_rect(52, 84, 138, 112, 10, OUTLINE)
    c.rounded_rect(60, 92, 122, 96, 8, (222, 240, 242))
    c.ellipse(112, 140, 36, 20, (96, 178, 200))
    c.polygon([(140, 140), (168, 122), (168, 158)], (96, 178, 200))
    c.circle(96, 134, 5, BLACK)
    c.circle(150, 112, 6, (170, 216, 228))
    c.circle(166, 100, 4, (170, 216, 228))

    # Baseboard and wooden table surface (bottom third).
    c.rect(0, 664, 1024, 36, BASEBOARD)
    c.rect(0, 664, 1024, 6, (214, 172, 120))
    c.rect(0, 700, 1024, 324, TABLE)
    c.rect(0, 700, 1024, 26, TABLE_EDGE)
    c.rect(0, 726, 1024, 5, TABLE_LINE)
    for y in (806, 888, 968):
        c.rect(0, y, 1024, 4, TABLE_LINE)
    # A few quiet wood-grain strokes.
    for x, y, ln in ((90, 762, 150), (560, 762, 120), (150, 848, 110),
                     (860, 848, 110), (70, 930, 130), (880, 930, 100)):
        c.capsule(x, y, x + ln, y, 3, TABLE_GRAIN)


def draw_puddle(c):
    # Spilled coffee spreading from the mug toward the cat.
    c.ellipse(648, 928, 196, 50, COFFEE)
    c.ellipse(500, 946, 104, 34, COFFEE)
    c.ellipse(768, 912, 118, 40, COFFEE)
    c.ellipse(596, 904, 96, 30, COFFEE)
    # Glossy highlights and bubbles.
    c.capsule(540, 922, 660, 912, 7, COFFEE_LIGHT)
    c.capsule(660, 946, 760, 940, 6, COFFEE_LIGHT)
    c.capsule(470, 950, 540, 944, 5, COFFEE_LIGHT)
    for x, y, r in ((700, 924, 8), (606, 938, 6), (800, 906, 6), (520, 928, 5)):
        c.circle(x, y, r, COFFEE_LIGHT)
    # Splash droplets.
    for x, y, r in ((428, 918, 9), (452, 972, 7), (852, 952, 8),
                    (884, 900, 6), (586, 982, 7), (716, 976, 6)):
        c.ellipse(x, y, r, r * 0.7, COFFEE)


def draw_paw_print(c, x, y, angle_deg, scale=1.0):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def rot(dx, dy):
        return (x + (dx * ca - dy * sa) * scale,
                y + (dx * sa + dy * ca) * scale)

    px, py = rot(0, 8)
    c.rotated_ellipse(px, py, 15 * scale, 12 * scale, angle_deg, COFFEE_DARK)
    for dx, dy in ((-16, -8), (0, -14), (16, -8)):
        tx, ty = rot(dx, dy)
        c.circle(tx, ty, 6.5 * scale, COFFEE_DARK)


def draw_cat(c):
    # Soft shadow on the table.
    c.ellipse_alpha(352, 916, 238, 42, (90, 50, 24), 0.35)

    # Ears (outline pass, then fill, then inner ear).
    for ear, inner in (
        ([(218, 326), (234, 156), (372, 250)],
         [(242, 288), (254, 192), (338, 248)]),
        ([(482, 326), (466, 156), (328, 250)],
         [(458, 288), (446, 192), (362, 248)]),
    ):
        cx = sum(p[0] for p in ear) / 3
        cy = sum(p[1] for p in ear) / 3
        big = [(cx + (x - cx) * 1.14, cy + (y - cy) * 1.14) for x, y in ear]
        c.polygon(big, OUTLINE)
        c.polygon(ear, CAT)
        c.polygon(inner, PINK)

    # Sitting body: pear shape, haunches, cream chest.
    c.ellipse(350, 664, 206, 256, OUTLINE)
    c.ellipse(350, 660, 198, 248, CAT)
    c.ellipse(188, 822, 100, 116, OUTLINE)
    c.ellipse(188, 818, 92, 108, CAT)
    c.ellipse(512, 822, 100, 116, OUTLINE)
    c.ellipse(512, 818, 92, 108, CAT)
    c.ellipse(350, 700, 118, 192, CAT_CREAM)

    # Tabby stripes on the haunches and body sides.
    for x, y, x2, y2 in ((150, 760, 196, 778), (142, 816, 192, 830),
                         (550, 760, 504, 778), (558, 816, 508, 830),
                         (176, 640, 214, 652), (524, 640, 486, 652)):
        c.capsule(x, y, x2, y2, 9, CAT_DARK)

    # Front legs: two neat verticals, paws together like a statue.
    for x in (312, 388):
        c.capsule(x, 648, x, 872, 34, OUTLINE)
        c.capsule(x, 648, x, 872, 27, CAT_LIGHT)
    for x in (312, 388):
        c.ellipse(x, 890, 44, 28, OUTLINE)
        c.ellipse(x, 888, 38, 23, CAT_CREAM)
        c.capsule(x - 13, 876, x - 13, 894, 3, OUTLINE)
        c.capsule(x + 13, 876, x + 13, 894, 3, OUTLINE)

    # Tail curled tidily across the front of the paws.
    tail = c.bezier((528, 852), (560, 948), (300, 972), (196, 916),
                    30, OUTLINE)
    c.bezier((528, 852), (560, 948), (300, 972), (196, 916), 23, CAT)
    # Tail rings.
    for i in (6, 12, 18, 24, 30):
        x, y = tail[i]
        c.capsule(x - 4, y - 20, x + 4, y + 20, 8, CAT_DARK)
    c.circle(196, 916, 23, CAT_LIGHT)  # pale tail tip
    # One incriminating coffee drop on the tail, near the puddle side.
    c.ellipse(540, 908, 11, 15, COFFEE_DARK)
    c.circle(536, 900, 4, COFFEE_LIGHT)

    # Head.
    c.ellipse(350, 378, 192, 172, OUTLINE)
    c.ellipse(350, 374, 185, 165, CAT)
    # Cream muzzle / chin.
    c.ellipse(350, 462, 96, 62, CAT_CREAM)
    # Forehead tabby stripes.
    for x, y2 in ((292, 272), (326, 258), (350, 252), (374, 258), (408, 272)):
        c.capsule(x, 228, x, y2, 8, CAT_DARK)
    # Cheek stripes.
    for x, y, x2, y2 in ((196, 420, 238, 430), (202, 462, 242, 464),
                         (504, 420, 462, 430), (498, 462, 458, 464)):
        c.capsule(x, y, x2, y2, 7, CAT_DARK)
    # Blush.
    c.ellipse_alpha(238, 452, 34, 20, BLUSH, 0.75)
    c.ellipse_alpha(462, 452, 34, 20, BLUSH, 0.75)

    # Raised innocent eyebrows.
    c.arc(278, 322, 46, 30, 200, 340, 7, OUTLINE)
    c.arc(422, 322, 46, 30, 200, 340, 7, OUTLINE)

    # Very wide eyes staring up and away from the mug (up-left).
    for ex in (278, 422):
        c.ellipse(ex, 382, 46, 56, OUTLINE)
        c.ellipse(ex, 382, 41, 51, WHITE)
        c.circle(ex - 15, 358, 27, EYE_GREEN)
        c.circle(ex - 17, 355, 14, BLACK)
        c.circle(ex - 24, 346, 7, WHITE)
        c.circle(ex - 6, 366, 4, WHITE)

    # Nose and a tiny "o" mouth of pure innocence.
    c.polygon([(332, 440), (368, 440), (350, 462)], PINK)
    c.capsule(350, 462, 350, 476, 4, OUTLINE)
    c.ellipse(350, 494, 15, 18, OUTLINE)
    c.ellipse(350, 494, 10, 13, (122, 62, 48))

    # Whiskers.
    for x, y, x2, y2 in ((268, 448, 150, 424), (266, 470, 146, 472),
                         (272, 492, 164, 520), (432, 448, 550, 424),
                         (434, 470, 554, 472), (428, 492, 536, 520)):
        c.capsule(x, y, x2, y2, 3.5, (128, 84, 52))


def draw_mug(c):
    # Soft shadow.
    c.ellipse_alpha(778, 936, 168, 34, (90, 50, 24), 0.35)

    # Mug lying on its side: opening at A (facing the cat), base at B.
    ax, ay = 668, 848
    bx, by = 856, 762
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length          # along the mug
    px, py = -uy, ux                            # across the mug (down side)

    def pt(t, s):
        """Point at fraction t along the mug, s px across it."""
        return (ax + dx * t + px * s, ay + dy * t + py * s)

    # Handle looping up from the top side, behind the body.
    h1, h2 = pt(0.30, -96), pt(0.82, -92)
    mid = ((h1[0] + h2[0]) / 2 - 46, (h1[1] + h2[1]) / 2 - 118)
    c.bezier(h1, (h1[0] - 30, h1[1] - 108), (h2[0] - 66, h2[1] - 96), h2,
             25, OUTLINE)
    c.bezier(h1, (h1[0] - 30, h1[1] - 108), (h2[0] - 66, h2[1] - 96), h2,
             17, MUG)

    # Body: outline pass slightly larger, then the teal body.
    c.polygon([pt(-0.03, -110), pt(1.02, -104), pt(1.02, 104), pt(-0.03, 110)],
              OUTLINE)
    c.polygon([pt(0, -102), pt(1, -96), pt(1, 96), pt(0, 102)], MUG)
    # Sunny band near the base and a soft top highlight.
    c.polygon([pt(0.66, -99), pt(0.82, -97), pt(0.82, 97), pt(0.66, 99)],
              MUG_BAND)
    c.polygon([pt(0.04, -102), pt(0.62, -99), pt(0.62, -58), pt(0.04, -58)],
              MUG_LIGHT)
    # Base cap.
    angle = math.degrees(math.atan2(uy, ux))
    c.rotated_ellipse(bx, by, 30, 96, angle, MUG_DARK)
    c.rotated_ellipse(bx, by, 20, 78, angle, MUG)

    # Open mouth of the mug, dark coffee still inside.
    c.rotated_ellipse(ax, ay, 42, 104, angle, OUTLINE)
    c.rotated_ellipse(ax, ay, 36, 97, angle, FRAME)
    c.rotated_ellipse(ax + ux * 6, ay + uy * 6, 29, 86, angle, COFFEE_DARK)
    c.rotated_ellipse(ax - 6, ay - 34, 12, 34, angle, COFFEE_LIGHT)


def draw_steam(c):
    # Two lazy steam wisps curling up from the spill.
    for x, top in ((566, 632), (632, 668)):
        c.bezier((x, 884), (x - 40, 806), (x + 40, 726), (x - 6, top),
                 8, STEAM)


def render():
    c = Canvas()
    draw_background(c)
    draw_puddle(c)
    draw_cat(c)
    draw_mug(c)
    # The evidence: coffee paw prints from the puddle to the cat's paw.
    draw_paw_print(c, 524, 988, -30, 1.0)
    draw_paw_print(c, 460, 994, -30, 0.92)
    draw_steam(c)
    return c


# ------------------------------------------------------------------- PNG
def downscale(c):
    """Box-downscale the SS canvas to SIZE x SIZE, return raw RGB rows."""
    src = c.px
    out = bytearray(SIZE * SIZE * 3)
    stride = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * SIZE * 3
        for x in range(SIZE):
            i = x * 6
            j = o + x * 3
            out[j] = (src[r0 + i] + src[r0 + i + 3] +
                      src[r1 + i] + src[r1 + i + 3]) >> 2
            out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] +
                          src[r1 + i + 1] + src[r1 + i + 4]) >> 2
            out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] +
                          src[r1 + i + 2] + src[r1 + i + 5]) >> 2
    return out


def png_bytes(rgb):
    raw = bytearray()
    row = SIZE * 3
    for y in range(SIZE):
        raw.append(0)  # filter: none
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main(argv):
    data = png_bytes(downscale(render()))
    if len(argv) > 1:
        path = argv[1]
        with open(path, "wb") as fh:
            fh.write(data)
        print(f"wrote {path} ({len(data)} bytes, {SIZE}x{SIZE})")
        return 0
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as fh:
            fh.write(data)
        print(f"wrote /output/entry.png ({len(data)} bytes, {SIZE}x{SIZE})")
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)
        print(f"wrote entry.png ({len(data)} bytes, {SIZE}x{SIZE})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
