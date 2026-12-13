#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A flat-shape picture drawn pixel by pixel with the Python standard library
only (no Pillow): a prim, haloed cat sits with its paws neatly together and
its huge eyes rolled heavenward, while the goldfish from the bowl it has
just tipped over sits on top of its head.  The bowl lies on its side in a
puddle beside it.  One clue, no caption.

The scene is rendered on a 2x supersampled canvas with scanline fills and
box-downsampled to 1024x1024, then written as a PNG with zlib + struct.
Output goes to /output/entry.png (override with the ENTRY_PNG env var for
local previews).
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor for antialiased edges

# Palette: warm wall, teal floor, slate cat, one loud orange fish.
INK = (43, 38, 54)
WALL = (250, 231, 196)
ARCH = (247, 203, 156)
FLOOR = (37, 108, 104)
FLOOR_LINE = (29, 90, 87)
RUG = (233, 113, 90)
RUG_IN = (240, 133, 107)
CAT = (98, 105, 124)
CAT_DARK = (72, 79, 98)
CREAM = (255, 244, 220)
PINK = (244, 150, 160)
BLUSH = (248, 172, 166)
GOLD = (250, 190, 60)
GOLD_PALE = (255, 220, 130)
FISH = (250, 126, 34)
FISH_DARK = (222, 90, 18)
FISH_LIGHT = (255, 178, 84)
GLASS = (178, 224, 238)
GLASS_DARK = (84, 158, 192)
WATER = (104, 194, 232)
WATER_PALE = (168, 226, 246)
LEAF = (74, 160, 92)
WHITE = (255, 255, 255)


class Canvas:
    """An RGB canvas drawn in 1024-space, stored supersampled."""

    def __init__(self, size=SIZE, ss=SS):
        self.size = size
        self.ss = ss
        self.w = size * ss
        self.buf = bytearray(self.w * self.w * 3)

    def _span(self, y, x0, x1, colour):
        """Fill one device-space scanline run [x0, x1)."""
        if y < 0 or y >= self.w:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        start = (y * self.w + x0) * 3
        self.buf[start:start + (x1 - x0) * 3] = bytes(colour) * (x1 - x0)

    def rect(self, x0, y0, x1, y1, colour):
        s = self.ss
        for y in range(int(y0 * s), int(y1 * s)):
            self._span(y, int(x0 * s), int(x1 * s), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        s = self.ss
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(y, int(cx - dx), int(cx + dx) + 1, colour)

    def outlined_ellipse(self, cx, cy, rx, ry, colour, outline=INK, width=7):
        self.ellipse(cx, cy, rx + width, ry + width, outline)
        self.ellipse(cx, cy, rx, ry, colour)

    def ring(self, cx, cy, rx, ry, width, colour):
        """A true elliptical ring (halo), scanline by scanline."""
        s = self.ss
        cx, cy, rx, ry, width = cx * s, cy * s, rx * s, ry * s, width * s
        irx, iry = rx - width, ry - width
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            ti = (y - cy) / iry if iry > 0 else 2.0
            if abs(ti) >= 1.0:
                self._span(y, int(cx - dx), int(cx + dx) + 1, colour)
            else:
                dxi = irx * math.sqrt(1.0 - ti * ti)
                self._span(y, int(cx - dx), int(cx - dxi) + 1, colour)
                self._span(y, int(cx + dxi), int(cx + dx) + 1, colour)

    def polygon(self, points, colour):
        s = self.ss
        pts = [(x * s, y * s) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]) + 1, colour)

    def capsule(self, x0, y0, x1, y1, width, colour):
        """A thick line with round caps, by distance to the segment."""
        s = self.ss
        x0, y0, x1, y1 = x0 * s, y0 * s, x1 * s, y1 * s
        r = width * s / 2.0
        vx, vy = x1 - x0, y1 - y0
        length2 = vx * vx + vy * vy or 1.0
        for y in range(int(min(y0, y1) - r), int(max(y0, y1) + r) + 1):
            run_start = None
            for x in range(int(min(x0, x1) - r), int(max(x0, x1) + r) + 2):
                t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / length2))
                dx = x - (x0 + t * vx)
                dy = y - (y0 + t * vy)
                inside = dx * dx + dy * dy <= r * r
                if inside and run_start is None:
                    run_start = x
                elif not inside and run_start is not None:
                    self._span(y, run_start, x, colour)
                    run_start = None

    def polyline(self, points, width, colour):
        for i in range(len(points) - 1):
            self.capsule(points[i][0], points[i][1],
                         points[i + 1][0], points[i + 1][1], width, colour)

    def bezier(self, p0, p1, p2, p3, width, colour, steps=70):
        points = []
        for i in range(steps + 1):
            t = i / steps
            u = 1.0 - t
            x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                 + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                 + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
            points.append((x, y))
        for x, y in points:
            self.ellipse(x, y, width / 2.0, width / 2.0, colour)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, colour):
        steps = max(12, int(abs(end_deg - start_deg) / 3))
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         width / 2.0, width / 2.0, colour)

    def star(self, cx, cy, r, colour):
        """A four-point sparkle."""
        k = r * 0.22
        self.polygon([(cx, cy - r), (cx + k, cy - k), (cx + r, cy),
                      (cx + k, cy + k), (cx, cy + r), (cx - k, cy + k),
                      (cx - r, cy), (cx - k, cy - k)], colour)

    def droplet(self, cx, cy, r, colour=WATER):
        self.polygon([(cx, cy - r * 1.7), (cx + r * 0.85, cy + r * 0.4),
                      (cx - r * 0.85, cy + r * 0.4)], colour)
        self.ellipse(cx, cy + r * 0.35, r * 0.85, r * 0.8, colour)

    def downsample(self):
        """Box-average the supersampled buffer to final size."""
        s, w, size = self.ss, self.w, self.size
        out = bytearray(size * size * 3)
        for y in range(size):
            for x in range(size):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * w + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += self.buf[i]
                        g += self.buf[i + 1]
                        b += self.buf[i + 2]
                o = (y * size + x) * 3
                n = s * s
                out[o] = r // n
                out[o + 1] = g // n
                out[o + 2] = b // n
        return bytes(out)


def draw_scene(c):
    # Room: warm wall, a peach arch framing the saint, teal floor, coral rug.
    c.rect(0, 0, SIZE, SIZE, WALL)
    c.ellipse(500, 480, 440, 440, ARCH)
    c.rect(0, 736, SIZE, SIZE, FLOOR)
    for x in range(-200, SIZE + 200, 170):
        c.capsule(x, 1024, x + 90, 736, 5, FLOOR_LINE)
    c.ellipse(512, 876, 478, 122, RUG)
    c.ellipse(512, 876, 428, 98, RUG_IN)
    c.ellipse(452, 934, 330, 44, (214, 94, 76))       # soft ground shadow

    # The evidence: a puddle spreading from the tipped bowl to the cat.
    c.ellipse(690, 902, 320, 58, WATER)
    c.ellipse(660, 894, 250, 40, WATER_PALE)
    c.ellipse(408, 922, 92, 20, WATER)
    for x, y, r in [(596, 848, 13), (640, 866, 10), (884, 820, 10),
                    (520, 884, 9)]:
        c.droplet(x, y, r)

    # Fishbowl on its side, mouth facing the cat, plant and pebbles spilt.
    # The flat base is the vertical disc on the right; the remaining water
    # has pooled against that base, not the bottom, so it reads as tipped.
    c.outlined_ellipse(812, 742, 146, 146, GLASS, GLASS_DARK, 9)
    c.ellipse(878, 742, 62, 118, WATER_PALE)          # water against base
    c.ellipse(946, 742, 26, 96, GLASS_DARK)           # flat base, on edge
    c.ellipse(946, 742, 15, 80, GLASS)
    c.ellipse(678, 742, 46, 112, GLASS_DARK)          # the open mouth
    c.ellipse(678, 742, 32, 96, (52, 128, 164))
    c.ellipse(668, 742, 18, 78, (36, 104, 140))
    c.arc(812, 742, 110, 110, 195, 295, 13, WHITE)    # glass shine
    c.capsule(696, 830, 610, 910, 12, LEAF)           # spilt plant stem
    for x, y, rx, ry in [(604, 916, 34, 16), (646, 902, 29, 14),
                         (682, 874, 24, 12)]:
        c.ellipse(x, y, rx, ry, LEAF)
    c.droplet(648, 806, 11)                           # drip from the mouth
    for x, y, r, col in [(612, 900, 15, (240, 200, 120)),
                         (656, 916, 12, (210, 150, 200)),
                         (700, 906, 13, (150, 210, 170)),
                         (742, 922, 11, (240, 200, 120))]:
        c.outlined_ellipse(x, y, r, r * 0.75, col, INK, 3)

    # Body: a neat pear, cream belly, haunches either side.
    c.outlined_ellipse(420, 706, 212, 238, CAT, INK, 8)
    c.outlined_ellipse(252, 828, 82, 104, CAT, INK, 7)
    c.outlined_ellipse(588, 828, 82, 104, CAT, INK, 7)
    c.ellipse(420, 742, 124, 168, CREAM)
    for x, y in [(262, 656), (578, 656)]:             # shoulder stripes
        c.capsule(x, y, x + (20 if x < 420 else -20), y + 38, 14, CAT_DARK)

    # Tail wrapped neatly around the front of the haunches, striped,
    # cream tip tucked in at the left: very prim, very deliberate.
    c.bezier((612, 796), (696, 892), (470, 950), (252, 924), 60, INK)
    c.bezier((612, 796), (696, 892), (470, 950), (252, 924), 46, CAT)
    for x, y in [(596, 884), (492, 924), (384, 932), (292, 928)]:
        c.capsule(x, y - 19, x + 7, y + 19, 14, CAT_DARK)
    c.ellipse(252, 924, 29, 26, CREAM)                # tail tip

    # Front legs together, paws side by side: butter would not melt.
    for x in (378, 462):
        c.outlined_ellipse(x, 806, 37, 98, CAT, INK, 7)
        c.outlined_ellipse(x, 902, 54, 34, CREAM, INK, 6)
        for dx in (-18, 18):
            c.capsule(x + dx, 884, x + dx, 906, 6, INK)
    c.droplet(512, 862, 10)                           # one wet paw, denied

    # Ears tall and wide, tips clear of the fish, then the round head.
    for tip, base_l, base_r in [((252, 142), (238, 384), (430, 268)),
                                ((588, 142), (410, 268), (602, 384))]:
        c.polygon([tip, base_l, base_r], INK)
        cx = (tip[0] + base_l[0] + base_r[0]) / 3
        cy = (tip[1] + base_l[1] + base_r[1]) / 3
        inner = [(cx + (px - cx) * 0.82, cy + (py - cy) * 0.82)
                 for px, py in (tip, base_l, base_r)]
        c.polygon(inner, CAT)
        inner2 = [(cx + (px - cx) * 0.48, cy + (py - cy) * 0.48)
                  for px, py in (tip, base_l, base_r)]
        c.polygon(inner2, PINK)
    c.outlined_ellipse(420, 436, 206, 188, CAT, INK, 8)
    for dx in (-52, 0, 52):                           # forehead stripes
        c.capsule(420 + dx, 272, 420 + dx, 316, 15, CAT_DARK)
    c.ellipse(420, 522, 122, 80, CREAM)               # muzzle
    c.ellipse(292, 510, 40, 24, BLUSH)
    c.ellipse(548, 510, 40, 24, BLUSH)

    # Huge innocent eyes, rolled up and away from the bowl.
    for x in (342, 498):
        c.outlined_ellipse(x, 438, 50, 60, WHITE, INK, 6)
        c.ellipse(x - 15, 418, 27, 36, INK)
        c.ellipse(x - 24, 404, 10, 13, WHITE)
        c.arc(x, 372, 52, 30, 205, 335, 9, INK)       # raised brow
        side = -1 if x < 420 else 1                   # outer lash only;
        c.capsule(x + side * 46, 400, x + side * 72, 382, 8, INK)  # inner
        # lashes read as anger, and this cat has never done anything.

    # Tiny nose and a small, blameless mouth.
    c.polygon([(402, 500), (438, 500), (420, 522)], PINK)
    c.arc(404, 518, 17, 14, 15, 165, 7, INK)
    c.arc(436, 518, 17, 14, 15, 165, 7, INK)
    for side in (-1, 1):                              # whiskers
        for dy, tilt in [(-14, -16), (2, 0), (18, 16)]:
            c.capsule(420 + side * 92, 512 + dy,
                      420 + side * 196, 512 + dy + tilt, 5, INK)

    # Splash where the fish landed, on top of the head.
    c.ellipse(420, 260, 128, 24, WATER)
    c.ellipse(420, 254, 96, 16, WATER_PALE)
    for x, y, r in [(286, 244, 12), (556, 240, 13), (330, 214, 9),
                    (518, 208, 9)]:
        c.droplet(x, y, r)

    # The goldfish, sitting on the cat's head, staring down at it.
    c.polygon([(318, 194), (222, 120), (238, 194), (222, 270)], INK)
    c.polygon([(322, 194), (240, 138), (252, 194), (240, 252)], FISH_DARK)
    c.polygon([(392, 144), (446, 94), (500, 146)], INK)    # top fin
    c.polygon([(402, 142), (446, 108), (488, 144)], FISH_DARK)
    c.outlined_ellipse(430, 196, 138, 74, FISH, INK, 8)
    c.ellipse(448, 230, 104, 40, FISH_LIGHT)              # belly
    for x in (362, 402):                                  # scale arcs
        c.arc(x, 196, 26, 52, -70, 70, 9, FISH_DARK)
    c.arc(478, 196, 30, 58, -65, 65, 8, FISH_DARK)        # gill curve
    c.polygon([(446, 230), (490, 274), (414, 264)], FISH_DARK)  # side fin
    c.outlined_ellipse(516, 176, 27, 27, WHITE, INK, 5)   # fish eye
    c.ellipse(514, 186, 13, 13, INK)                      # pupil down at cat
    c.ellipse(519, 180, 5, 5, WHITE)
    c.ring(540, 222, 15, 15, 8, INK)                      # fish 'o' mouth

    # The halo, floating serenely above the evidence.
    c.ring(420, 60, 138, 36, 26, GOLD_PALE)
    c.ring(420, 60, 132, 32, 18, GOLD)
    for x, y, r in [(196, 120, 30), (652, 104, 26), (600, 210, 20),
                    (168, 300, 20)]:
        c.star(x, y, r, GOLD)


def write_png(path, pixels, size=SIZE):
    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)  # filter: none
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = Canvas()
    draw_scene(canvas)
    pixels = canvas.downsample()
    path = os.environ.get("ENTRY_PNG", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        written = write_png(path, pixels)
    except OSError:
        path = "entry.png"
        written = write_png(path, pixels)
    print(f"wrote {path}: {SIZE}x{SIZE}, {written} bytes")


if __name__ == "__main__":
    main()
