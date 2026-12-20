#!/usr/bin/env python3
"""Proudly Serving the Burglar.

Entry for the make.fun bounty "World's Worst Guard Dog: The
Snack Heist" (slug
u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a).

The gag is wordless: a guard dog in a peaked cap with a big
gold star badge on its chest sits in a moonlit kitchen,
eyes shut in dopey pride, tongue out, one paw waving while
the other paw offers a tray of cookies to a masked raccoon
standing on the counter beside the cookie jar, already
eating one. The two thumbnail markers are the gold star and
the raccoon's black mask, kept large and high-contrast.

Program contract (program/v1): draw the 1024x1024 picture
and write it to entry.png in the output directory, which is
/output when that directory exists, otherwise a local output
folder, so the same file runs unchanged in the judge
sandbox and on a laptop. No input, no network, no text in
the picture. Only the Python standard library is used: the
scene is rasterised by the small span painter below at twice
size and box-averaged down, and the PNG is encoded with
zlib, so nothing needs to be installed.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for antialiased edges
INK = (38, 30, 46)
WALL = (31, 58, 74)
WALL_DARK = (23, 43, 57)
FLOOR = (92, 62, 44)
COUNTER = (146, 96, 58)
COUNTER_TOP = (186, 130, 80)
CREAM = (248, 232, 200)
TAN = (222, 168, 102)
TAN_DARK = (186, 128, 70)
NAVY = (30, 44, 92)
GOLD = (250, 196, 52)
PINK = (244, 130, 140)
GRAY = (150, 156, 168)
GRAY_DARK = (96, 102, 116)
BLACK = (24, 22, 30)
COOKIE = (214, 154, 84)
CHOC = (96, 54, 32)
MOON = (250, 240, 200)
GLASS = (168, 214, 226)


class Canvas:
    """Tiny span painter with a Pillow-like drawing surface."""

    def __init__(self, width, height, colour):
        self.w = width * SS
        self.h = height * SS
        self.px = bytearray(bytes(colour) * (self.w * self.h))

    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        if len(colour) == 4 and colour[3] < 255:
            a = colour[3] / 255.0
            r, g, b = colour[:3]
            for i in range(base, base + (x1 - x0 + 1) * 3, 3):
                self.px[i] = int(self.px[i] * (1 - a) + r * a)
                self.px[i + 1] = int(self.px[i + 1] * (1 - a) + g * a)
                self.px[i + 2] = int(self.px[i + 2] * (1 - a) + b * a)
        else:
            self.px[base:base + (x1 - x0 + 1) * 3] = \
                bytes(colour[:3]) * (x1 - x0 + 1)

    def _rows(self, box):
        return range(int(box[1] * SS), int(box[3] * SS) + 1)

    def rectangle(self, box, fill=None, outline=None, width=1):
        x0, y0, x1, y1 = [v * SS for v in box]
        if fill:
            for y in range(int(y0), int(y1) + 1):
                self._span(y, x0, x1, fill)
        if outline:
            w = width * SS
            for y in range(int(y0), int(y1) + 1):
                if y < y0 + w or y > y1 - w:
                    self._span(y, x0, x1, outline)
                else:
                    self._span(y, x0, x0 + w - 1, outline)
                    self._span(y, x1 - w + 1, x1, outline)

    def _ellipse_span(self, box, y):
        x0, y0, x1, y1 = [v * SS for v in box]
        cy, ry = (y0 + y1) / 2, max(1.0, (y1 - y0) / 2)
        t = (y - cy) / ry
        if abs(t) > 1:
            return None
        dx = (x1 - x0) / 2 * math.sqrt(1 - t * t)
        cx = (x0 + x1) / 2
        return cx - dx, cx + dx

    def ellipse(self, box, fill=None, outline=None, width=1):
        for y in self._rows(box):
            span = self._ellipse_span(box, y)
            if not span:
                continue
            if fill:
                self._span(y, span[0], span[1], fill)
            if outline:
                inner = [box[0] + width, box[1] + width,
                         box[2] - width, box[3] - width]
                isp = self._ellipse_span(inner, y) \
                    if inner[2] > inner[0] and inner[3] > inner[1] \
                    else None
                if isp:
                    self._span(y, span[0], isp[0] - 1, outline)
                    self._span(y, isp[1] + 1, span[1], outline)
                else:
                    self._span(y, span[0], span[1], outline)

    def rounded_rectangle(self, box, radius, fill=None,
                          outline=None, width=1):
        x0, y0, x1, y1 = box
        for y in self._rows(box):
            yy = y / SS
            inset = 0.0
            for edge in (y0 + radius, y1 - radius):
                if (yy < edge and edge == y0 + radius) or \
                        (yy > edge and edge == y1 - radius):
                    dy = abs(yy - edge)
                    if dy < radius:
                        inset = radius - math.sqrt(radius ** 2 - dy ** 2)
            if fill:
                self._span(y, (x0 + inset) * SS, (x1 - inset) * SS, fill)
            if outline:
                inner = [x0 + width, y0 + width,
                         x1 - width, y1 - width]
                if y0 + width <= yy <= y1 - width:
                    # side walls only; caps drawn by the row test below
                    self._span(y, (x0 + inset) * SS,
                               (x0 + inset + width) * SS, outline)
                    self._span(y, (x1 - inset - width) * SS,
                               (x1 - inset) * SS, outline)
                if yy < y0 + width or yy > y1 - width:
                    self._span(y, (x0 + inset) * SS,
                               (x1 - inset) * SS, outline)

    def polygon(self, pts, fill=None, outline=None, width=1):
        pts = [(x * SS, y * SS) for x, y in pts]
        if fill:
            ys = [p[1] for p in pts]
            for y in range(int(min(ys)), int(max(ys)) + 1):
                nodes = []
                for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                    if (ay <= y < by) or (by <= y < ay):
                        nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
                nodes.sort()
                for i in range(0, len(nodes) - 1, 2):
                    self._span(y, nodes[i], nodes[i + 1], fill)
        if outline:
            for a, b in zip(pts, pts[1:] + pts[:1]):
                self._capsule(a, b, width * SS, outline)

    def _capsule(self, a, b, width, colour):
        r = width / 2
        x0, x1 = int(min(a[0], b[0]) - r), int(max(a[0], b[0]) + r)
        y0, y1 = int(min(a[1], b[1]) - r), int(max(a[1], b[1]) + r)
        dx, dy = b[0] - a[0], b[1] - a[1]
        length2 = dx * dx + dy * dy or 1.0
        for y in range(y0, y1 + 1):
            lo = hi = None
            for x in range(x0, x1 + 1):
                t = max(0.0, min(1.0, ((x - a[0]) * dx +
                                        (y - a[1]) * dy) / length2))
                px, py = a[0] + t * dx, a[1] + t * dy
                if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                    lo = x if lo is None else lo
                    hi = x
            if lo is not None:
                self._span(y, lo, hi, colour)

    def line(self, pts, fill, width=1):
        a = (pts[0] * SS, pts[1] * SS)
        b = (pts[2] * SS, pts[3] * SS)
        self._capsule(a, b, width * SS, fill)

    def _angle_ok(self, deg, start, end):
        deg %= 360
        if start <= end:
            return start <= deg <= end
        return deg >= start or deg <= end

    def arc(self, box, start, end, fill, width=1):
        x0, y0, x1, y1 = [v * SS for v in box]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = max(1.0, (x1 - x0) / 2), max(1.0, (y1 - y0) / 2)
        w = width * SS
        for y in range(int(y0 - w), int(y1 + w) + 1):
            lo = prev = None
            for x in range(int(x0 - w), int(x1 + w) + 2):
                hit = False
                if x <= x1 + w:
                    q = math.hypot((x - cx) / rx, (y - cy) / ry)
                    hit = abs(q - 1) * min(rx, ry) <= w / 2 and \
                        self._angle_ok(
                            math.degrees(math.atan2(y - cy, x - cx)),
                            start, end)
                if hit and lo is None:
                    lo = x
                if not hit and lo is not None:
                    self._span(y, lo, prev, fill)
                    lo = None
                prev = x

    def pieslice(self, box, start, end, fill=None,
                 outline=None, width=1):
        x0, y0, x1, y1 = [v * SS for v in box]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for y in self._rows(box):
            span = self._ellipse_span(box, y)
            if not span:
                continue
            if self._angle_ok(math.degrees(math.atan2(y - cy, 1)),
                              start, end) or y <= cy:
                if fill:
                    self._span(y, span[0], span[1], fill)
        if outline:
            self.arc(box, start, end, outline, width)

    def downscale_png(self):
        """Box-average SSxSS blocks and encode an RGB PNG."""
        raw = bytearray()
        w, h = self.w // SS, self.h // SS
        for y in range(h):
            raw.append(0)
            for x in range(w):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]
                        g += self.px[i + 1]
                        b += self.px[i + 2]
                n = SS * SS
                raw += bytes((r // n, g // n, b // n))

        def chunk(kind, data):
            return (struct.pack(">I", len(data)) + kind + data +
                    struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))

        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
                chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
                chunk(b"IEND", b""))


def ellipse(d, box, fill, outline=INK, width=7):
    d.ellipse(box, fill=fill, outline=outline, width=width)


def circle(d, cx, cy, r, fill, outline=INK, width=7):
    ellipse(d, [cx - r, cy - r, cx + r, cy + r], fill, outline, width)


def star(d, cx, cy, r_out, r_in, fill=GOLD):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(pts, fill=fill, outline=INK, width=6)


def cookie(d, cx, cy, r):
    circle(d, cx, cy, r, COOKIE, width=5)
    for dx, dy in ((-0.4, -0.3), (0.35, -0.45), (0.05, 0.1),
                   (-0.45, 0.4), (0.45, 0.35)):
        circle(d, cx + dx * r, cy + dy * r, max(4, r // 6),
               CHOC, outline=CHOC, width=1)


def background(d):
    d.rectangle([0, 0, W, H], fill=WALL)
    for x in range(0, W, 128):
        d.line([x, 0, x, 760], fill=WALL_DARK, width=4)
    # window with moon, top right
    d.rounded_rectangle([700, 70, 960, 360], 24,
                        fill=(16, 30, 58), outline=INK, width=9)
    circle(d, 880, 150, 46, MOON, width=5)
    for sx, sy in ((750, 130), (800, 220), (740, 290), (905, 285)):
        star(d, sx, sy, 13, 6, fill=MOON)
    d.line([830, 70, 830, 360], fill=INK, width=8)
    d.line([700, 215, 960, 215], fill=INK, width=8)
    # hanging lamp glow over the counter, soft and translucent
    d.polygon([(438, 0), (466, 0), (660, 600), (250, 600)],
              fill=(255, 226, 150, 70))
    d.polygon([(444, 0), (460, 0), (590, 600), (330, 600)],
              fill=(255, 232, 170, 60))
    # floor and counter
    d.rectangle([0, 760, W, H], fill=FLOOR)
    d.rectangle([560, 600, W, 790], fill=COUNTER)
    d.rectangle([540, 575, W, 615], fill=COUNTER_TOP,
                outline=INK, width=7)
    for x in (640, 790, 930):
        d.rounded_rectangle([x, 645, x + 105, 745], 12,
                            outline=INK, width=6)


def cookie_jar(d):
    # open jar on the counter behind the raccoon
    d.rounded_rectangle([858, 430, 990, 580], 26,
                        fill=GLASS, outline=INK, width=8)
    cookie(d, 905, 520, 34)
    cookie(d, 950, 545, 30)
    d.ellipse([848, 408, 1000, 452], fill=NAVY,
              outline=INK, width=7)
    # lid tipped on the counter
    d.ellipse([800, 552, 880, 586], fill=NAVY,
              outline=INK, width=6)
    circle(d, 840, 552, 13, GOLD, width=5)


def raccoon(d):
    # striped tail curling up behind, drawn as thick segments
    tail = [(852, 540), (920, 520), (962, 462), (968, 392),
            (946, 330)]
    for a, b in zip(tail, tail[1:]):
        d.line([a[0], a[1], b[0], b[1]], fill=GRAY_DARK, width=46)
    d.line([962, 462, 968, 392], fill=BLACK, width=46)
    d.line([946, 330, 940, 306], fill=GRAY_DARK, width=40)
    # body standing on the counter
    ellipse(d, [700, 430, 850, 600], GRAY)
    ellipse(d, [735, 480, 815, 590], CREAM, width=5)
    # feet
    ellipse(d, [705, 575, 770, 605], GRAY_DARK, width=5)
    ellipse(d, [790, 575, 855, 605], GRAY_DARK, width=5)
    # head with big black mask
    circle(d, 775, 385, 92, GRAY)
    for ex in (705, 845):
        d.polygon([(ex - 34, 330), (ex, 262), (ex + 38, 322)],
                  fill=GRAY, outline=INK, width=7)
        d.polygon([(ex - 16, 322), (ex, 288), (ex + 18, 318)],
                  fill=PINK)
    ellipse(d, [688, 348, 862, 428], BLACK, outline=BLACK, width=1)
    ellipse(d, [726, 412, 824, 478], CREAM, width=5)
    circle(d, 742, 388, 15, (255, 255, 255), outline=INK, width=4)
    circle(d, 808, 388, 15, (255, 255, 255), outline=INK, width=4)
    circle(d, 746, 392, 7, BLACK, outline=BLACK, width=1)
    circle(d, 804, 392, 7, BLACK, outline=BLACK, width=1)
    ellipse(d, [760, 424, 790, 446], BLACK, outline=BLACK, width=1)
    d.arc([742, 428, 808, 478], start=15, end=165,
          fill=INK, width=7)
    # arm bringing a cookie to its mouth, thoroughly pleased;
    # a bite is already missing from the cookie
    d.line([725, 515, 688, 472], fill=GRAY_DARK, width=40)
    cookie(d, 676, 458, 38)
    circle(d, 644, 438, 20, WALL, outline=WALL, width=1)
    circle(d, 700, 488, 21, GRAY_DARK, width=5)
    # other paw resting smugly on its belly
    d.line([838, 505, 812, 552], fill=GRAY_DARK, width=38)
    circle(d, 808, 556, 22, GRAY_DARK, width=5)
    # crumbs on the counter
    for cx, cy in ((648, 592), (700, 600), (866, 596)):
        circle(d, cx, cy, 7, COOKIE, width=3)


def dog(d):
    # sitting body, left of the counter
    ellipse(d, [150, 520, 520, 940], TAN)
    ellipse(d, [235, 590, 445, 920], CREAM, width=5)
    # haunches and feet
    ellipse(d, [120, 800, 300, 945], TAN_DARK)
    ellipse(d, [400, 800, 560, 945], TAN_DARK)
    ellipse(d, [150, 905, 310, 962], CREAM)
    ellipse(d, [390, 905, 550, 962], CREAM)
    for fx in (205, 255, 445, 495):
        d.line([fx, 918, fx, 948], fill=INK, width=6)
    # tail thumping on the floor
    d.arc([40, 760, 230, 950], start=100, end=300,
          fill=TAN_DARK, width=46)
    # waving paw, raised high
    d.line([205, 600, 118, 430], fill=TAN, width=76)
    circle(d, 112, 408, 58, CREAM)
    for dx, dy in ((-34, -30), (0, -44), (34, -30)):
        circle(d, 112 + dx, 408 + dy, 17, PINK, width=4)
    ellipse(d, [88, 402, 136, 442], PINK, width=4)
    # head
    circle(d, 340, 400, 168, TAN)
    # floppy ears
    ellipse(d, [168, 300, 258, 540], TAN_DARK)
    ellipse(d, [428, 300, 518, 540], TAN_DARK)
    # muzzle, nose, tongue
    ellipse(d, [252, 428, 428, 548], CREAM, width=5)
    ellipse(d, [306, 436, 374, 486], BLACK, outline=BLACK, width=1)
    d.arc([272, 452, 408, 548], start=10, end=170,
          fill=INK, width=8)
    d.rounded_rectangle([312, 512, 372, 596], 28,
                        fill=PINK, outline=INK, width=6)
    d.line([342, 528, 342, 578], fill=INK, width=5)
    # eyes shut in dopey pride
    d.arc([238, 356, 312, 412], start=15, end=165,
          fill=INK, width=11)
    d.arc([368, 356, 442, 412], start=15, end=165,
          fill=INK, width=11)
    # blush
    ellipse(d, [212, 452, 262, 484], PINK, outline=PINK, width=1)
    ellipse(d, [420, 452, 470, 484], PINK, outline=PINK, width=1)
    # guard cap with gold band and brim
    d.pieslice([196, 196, 484, 420], start=180, end=360,
               fill=NAVY, outline=INK, width=8)
    d.rectangle([196, 300, 484, 338], fill=NAVY)
    d.rectangle([196, 322, 484, 344], fill=GOLD,
                outline=INK, width=5)
    d.ellipse([176, 330, 504, 384], fill=(20, 30, 66),
              outline=INK, width=7)
    star(d, 340, 268, 34, 15)
    # the big gold badge on the chest: thumbnail marker one
    star(d, 340, 672, 86, 38)
    circle(d, 340, 672, 24, GOLD, width=5)
    # serving paw stretched out with the tray
    d.line([470, 640, 618, 580], fill=TAN, width=72)
    circle(d, 626, 576, 44, CREAM)
    d.ellipse([540, 512, 800, 566], fill=(196, 204, 214),
              outline=INK, width=7)
    cookie(d, 612, 506, 42)
    cookie(d, 686, 498, 46)
    cookie(d, 752, 510, 38)


def draw():
    canvas = Canvas(W, H, WALL)
    background(canvas)
    cookie_jar(canvas)
    raccoon(canvas)
    dog(canvas)
    return canvas


def output_directory():
    """Return /output in the sandbox, else ./output locally."""
    if os.path.isdir("/output"):
        return "/output"
    return "output"


def main():
    png = draw().downscale_png()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    directory = output_directory()
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "entry.png")
    with open(path, "wb") as handle:
        handle.write(png)
    print(path, len(png))


if __name__ == "__main__":
    main()
