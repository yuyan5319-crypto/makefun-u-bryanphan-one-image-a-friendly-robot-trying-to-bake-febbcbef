#!/usr/bin/env python3
"""A tiny flour-dusted robot proudly presenting a lopsided sourdough loaf.

Pure-standard-library raster illustration: shapes are drawn on a 2x
supersampled canvas and box-downsampled to a 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


CREAM = C("FFF3DC")
PEACH = C("FFD9AE")
WALL = C("FBE3BC")
SUN = C("FFF8E8")
WOOD = C("B9743F")
WOOD_D = C("8F5228")
TEAL = C("2E8C8A")
TEAL_D = C("1F6668")
MINT = C("BFE8DD")
SHELL = C("FFFDF6")
INK = C("263238")
PINK = C("FF9D9D")
CRUST = C("D98E3B")
CRUST_D = C("A85F22")
CRUST_L = C("F2B45C")
FLOUR = C("FFFFFF")
RED = C("E4574D")
GOLD = C("F4C542")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0))
        x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(col) * n
        else:
            a = alpha / 255.0
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(self.px[i] * (1 - a) + col[0] * a)
                self.px[i + 1] = int(self.px[i + 1] * (1 - a) + col[1] * a)
                self.px[i + 2] = int(self.px[i + 2] * (1 - a) + col[2] * a)

    def gradient(self, top, bottom):
        for y in range(CH):
            t = y / (CH - 1)
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, CW - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, col, alpha)

    def circle(self, cx, cy, r, col, alpha=255):
        self.ellipse(cx, cy, r, r, col, alpha)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=255):
        x0, y0, x1, y1, r = [v * SS for v in (x0, y0, x1, y1, r)]
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + r:
                dy = y0 + r - y
                inset = r - math.sqrt(max(0, r * r - dy * dy))
            elif y > y1 - r:
                dy = y - (y1 - r)
                inset = r - math.sqrt(max(0, r * r - dy * dy))
            else:
                inset = 0
            self.span(y, x0 + inset, x1 - inset, col, alpha)

    def poly(self, pts, col, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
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
                self.span(y, nodes[i], nodes[i + 1], col, alpha)

    def line(self, x0, y0, x1, y1, width, col, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=255):
        steps = 90
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, col, alpha)
            prev = p

    def rot_ellipse(self, cx, cy, rx, ry, deg, col, alpha=255):
        """Ellipse rotated by deg, with a lopsided bulge baked in by caller."""
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.hypot(rx, ry)
        for yy in range(int((cy - ext) * SS), int((cy + ext) * SS) + 1):
            y = yy / SS - cy
            run = None
            for xx in range(int((cx - ext) * SS), int((cx + ext) * SS) + 1):
                x = xx / SS - cx
                u = x * ca + y * sa
                v = -x * sa + y * ca
                inside = (u / rx) ** 2 + (v / ry) ** 2 <= 1
                if inside and run is None:
                    run = xx
                elif not inside and run is not None:
                    self.span(yy, run, xx - 1, col, alpha)
                    run = None
            if run is not None:
                self.span(yy, run, int((cx + ext) * SS), col, alpha)


def sparkle(cv, x, y, s, col=GOLD):
    cv.poly([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
             (x + s * 0.28, y + s * 0.28), (x, y + s),
             (x - s * 0.28, y + s * 0.28), (x - s, y),
             (x - s * 0.28, y - s * 0.28)], col)


def heart(cv, x, y, s, col=RED):
    cv.circle(x - s * 0.45, y - s * 0.25, s * 0.52, col)
    cv.circle(x + s * 0.45, y - s * 0.25, s * 0.52, col)
    cv.poly([(x - s * 0.92, y - s * 0.05), (x + s * 0.92, y - s * 0.05),
             (x, y + s)], col)


def flour_dust(cv, spots):
    for x, y, r in spots:
        cv.circle(x, y, r, FLOUR, 235)
        cv.circle(x + r * 0.8, y + r * 0.35, r * 0.62, FLOUR, 220)
        cv.circle(x - r * 0.75, y + r * 0.3, r * 0.5, FLOUR, 210)


def draw():
    cv = Canvas()
    cv.gradient(CREAM, PEACH)

    # Sunny arched kitchen window behind the hero.
    cv.rrect(212, 70, 812, 860, 300, SUN)
    cv.rrect(212, 70, 812, 860, 300, SUN)
    cv.arc(512, 372, 300, 302, 180, 360, 14, C("EFC98F"))
    cv.line(212, 372, 212, 860, 14, C("EFC98F"))
    cv.line(812, 372, 812, 860, 14, C("EFC98F"))
    cv.line(512, 78, 512, 850, 8, C("F3D9A8"))
    cv.line(220, 470, 804, 470, 8, C("F3D9A8"))
    cv.circle(660, 225, 62, C("FFE29A"))
    cv.circle(660, 225, 46, C("FFD166"))

    # A few quiet wall tiles and hanging tools at the edges.
    for x in (92, 932):
        cv.line(x, 150, x, 250, 8, TEAL_D)
        cv.circle(x, 285, 34, TEAL)
        cv.circle(x, 285, 20, MINT)
    cv.line(120, 430, 120, 540, 16, WOOD)
    cv.ellipse(120, 405, 24, 42, C("C98B54"))
    cv.line(904, 430, 904, 540, 16, WOOD)
    cv.rrect(876, 372, 932, 438, 18, C("C98B54"))

    # Counter the little baker stands on.
    cv.rrect(-20, 848, 1044, 1044, 24, WOOD)
    cv.rrect(-20, 848, 1044, 892, 20, C("D18A4E"))
    for x in range(70, 1024, 150):
        cv.line(x, 916, x + 90, 916, 7, WOOD_D, 120)
    cv.ellipse(512, 884, 300, 30, C("7A451F"), 90)

    # ---- Robot body (behind the loaf) ----
    cv.line(430, 800, 415, 868, 42, TEAL_D)      # legs
    cv.line(594, 800, 609, 868, 42, TEAL_D)
    cv.ellipse(408, 878, 58, 22, RED)             # shoes
    cv.ellipse(616, 878, 58, 22, RED)
    cv.rrect(398, 640, 626, 838, 86, TEAL)        # torso
    cv.rrect(448, 688, 576, 812, 52, MINT)        # belly panel
    heart(cv, 512, 742, 30, RED)
    cv.circle(512, 800, 9, GOLD)

    # Arms reaching proudly around the loaf.
    cv.line(410, 680, 300, 640, 52, TEAL)
    cv.line(614, 680, 724, 612, 52, TEAL)
    cv.line(410, 680, 300, 640, 30, MINT)
    cv.line(614, 680, 724, 612, 30, MINT)

    # ---- Head ----
    cv.circle(330, 392, 42, TEAL)                 # ear caps
    cv.circle(694, 392, 42, TEAL)
    cv.circle(330, 392, 20, GOLD)
    cv.circle(694, 392, 20, GOLD)
    cv.rrect(332, 238, 692, 548, 128, SHELL)
    cv.rrect(332, 238, 692, 548, 128, SHELL)
    cv.rrect(364, 292, 660, 512, 96, C("EAF6F1"))  # face screen
    # Antenna with a proud little heart light.
    cv.line(512, 242, 512, 196, 12, TEAL_D)
    heart(cv, 512, 176, 24, RED)

    # Chef hat, tilted with confidence.
    cv.ellipse(430, 238, 86, 66, FLOUR)
    cv.ellipse(512, 204, 98, 78, FLOUR)
    cv.ellipse(596, 238, 86, 66, FLOUR)
    cv.rrect(398, 246, 626, 306, 26, FLOUR)
    cv.rrect(398, 282, 626, 306, 12, C("E8E2D2"))
    cv.line(452, 258, 452, 292, 7, C("E8E2D2"))
    cv.line(512, 254, 512, 292, 7, C("E8E2D2"))
    cv.line(572, 258, 572, 292, 7, C("E8E2D2"))

    # Earnest face: raised brows, shining eyes glancing down at the loaf.
    cv.arc(442, 372, 44, 30, 205, 320, 11, INK)
    cv.arc(582, 372, 44, 30, 220, 335, 11, INK)
    cv.ellipse(444, 414, 37, 48, INK)
    cv.ellipse(580, 414, 37, 48, INK)
    cv.circle(456, 396, 13, FLOUR)
    cv.circle(592, 396, 13, FLOUR)
    cv.circle(432, 432, 7, FLOUR)
    cv.circle(568, 432, 7, FLOUR)
    cv.ellipse(398, 468, 34, 19, PINK, 200)       # blush
    cv.ellipse(626, 468, 34, 19, PINK, 200)
    cv.arc(512, 452, 52, 42, 25, 155, 13, INK)    # open proud smile
    cv.ellipse(512, 486, 30, 15, C("8A3B3B"))
    cv.ellipse(512, 493, 20, 8, PINK)

    # ---- The hilariously lopsided loaf, held up front ----
    # Dark crust underside, shifted for the lean.
    cv.rot_ellipse(522, 700, 312, 140, -8, CRUST_D)
    cv.circle(756, 622, 96, CRUST_D)             # runaway bulge
    # Golden body.
    cv.rot_ellipse(512, 682, 312, 140, -8, CRUST)
    cv.circle(748, 606, 100, CRUST)
    cv.ellipse(300, 716, 82, 66, CRUST)          # squashed left end
    # Toasted top light.
    cv.rot_ellipse(496, 648, 268, 104, -8, CRUST_L)
    cv.circle(742, 588, 76, CRUST_L)
    cv.ellipse(322, 692, 62, 44, CRUST_L)
    # Flour dusting across the crust.
    flour_dust(cv, [(420, 612, 28), (556, 590, 24), (686, 566, 20),
                    (300, 668, 18), (628, 646, 17)])
    # Three proud scoring slashes: short curved cuts, not sticks.
    for x, y in ((398, 652), (518, 626), (640, 602)):
        cv.arc(x, y + 26, 46, 34, 205, 330, 17, C("FFE7BC"))
        cv.arc(x, y + 26, 46, 34, 205, 330, 8, C("FFF6DE"))
    # A comically small extra bubble escaping at the high end.
    cv.circle(828, 532, 38, CRUST_L)
    cv.circle(817, 519, 13, C("FFE7BC"))

    # Hands gripping the loaf's edges.
    cv.circle(228, 700, 44, TEAL)
    cv.circle(228, 700, 29, MINT)
    cv.circle(788, 656, 44, TEAL)
    cv.circle(788, 656, 29, MINT)
    for dx in (-17, 0, 17):
        cv.line(228 + dx, 672, 228 + dx, 700, 12, TEAL_D)
        cv.line(788 + dx, 628, 788 + dx, 656, 12, TEAL_D)

    # Flour everywhere: hat, cheeks, shoulders, drifting in the air.
    flour_dust(cv, [(452, 196, 20), (590, 222, 16), (372, 330, 15),
                    (648, 344, 14), (420, 664, 16), (606, 668, 15)])
    for x, y, r in ((250, 300, 9), (782, 330, 8), (210, 520, 7),
                    (824, 700, 8), (300, 770, 7), (724, 776, 7),
                    (180, 690, 6), (862, 520, 6)):
        cv.circle(x, y, r, FLOUR, 230)

    # Steam curls and sparkles sell the fresh-from-the-oven moment.
    cv.arc(238, 470, 30, 52, 90, 330, 13, FLOUR, 220)
    cv.arc(800, 392, 28, 48, 200, 80, 13, FLOUR, 220)
    sparkle(cv, 196, 210, 30)
    sparkle(cv, 838, 196, 36)
    sparkle(cv, 872, 806, 26)
    sparkle(cv, 152, 812, 24)
    heart(cv, 842, 300, 22, PINK)
    heart(cv, 182, 392, 18, PINK)

    # Counter props: flour pile, rolling pin, wheat.
    cv.ellipse(150, 862, 86, 26, FLOUR)
    cv.ellipse(150, 846, 48, 22, FLOUR)
    cv.line(742, 862, 946, 862, 34, C("D9A05F"))
    cv.line(716, 862, 742, 862, 16, WOOD_D)
    cv.line(946, 862, 972, 862, 16, WOOD_D)
    for i in range(4):
        x = 96 + i * 22
        cv.line(x, 862, x + 8, 776, 6, C("D9A441"))
        cv.ellipse(x + 10, 766, 11, 24, GOLD)
    return cv


def encode_png(cv):
    raw = bytearray()
    px = cv.px
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for ch in range(3):
                raw.append((px[i0 + ch] + px[i0 + 3 + ch] +
                            px[i1 + ch] + px[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def verify_png(path, expected_len):
    """Read the written file back and check PNG signature, IHDR
    dimensions, and the 1 MiB size cap before reporting success."""
    with open(path, "rb") as fh:
        blob = fh.read()
    assert blob[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    assert blob[12:16] == b"IHDR", "missing IHDR chunk"
    width, height = struct.unpack(">II", blob[16:24])
    assert (width, height) == (W, H), f"unexpected size {width}x{height}"
    assert len(blob) == expected_len, "written length mismatch"
    assert len(blob) <= 1024 * 1024, f"over 1 MiB: {len(blob)}"
    # A complete PNG ends with the empty IEND chunk (length 0 + type + CRC);
    # catching a truncated write here beats failing later at upload time.
    assert blob[-12:-8] == b"\x00\x00\x00\x00" and blob[-8:-4] == b"IEND", \
        "missing IEND trailer (truncated file?)"
    return len(blob)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = encode_png(draw())
    assert len(data) <= 1024 * 1024, len(data)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    size = verify_png(path, len(data))
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
