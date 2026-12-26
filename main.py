"""Focused octopus chef running a busy ramen kitchen.

Pure Python standard library only. Running this module writes the
1024x1024 entry image to /output/entry.png (guarded); it never writes
beside the script. ``render(path)`` is exposed so tests/previews can
generate the same image to an explicit path of their choosing.
"""

import math
import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

# Palette -----------------------------------------------------------------
WALL_TOP = (34, 84, 90)
WALL_BOTTOM = (22, 52, 64)
TILE = (44, 102, 108)
WOOD = (128, 76, 40)
WOOD_LIGHT = (172, 106, 54)
WOOD_DARK = (96, 54, 28)
OCTO = (240, 112, 82)
OCTO_SHADE = (204, 76, 64)
OCTO_LIGHT = (255, 178, 140)
SUCKER = (255, 216, 182)
CREAM = (250, 246, 235)
RED = (214, 48, 49)
INK = (43, 32, 38)
NAVY = (35, 58, 104)
TEAL_BOWL = (28, 128, 130)
BROTH = (246, 186, 92)
NOODLE = (252, 224, 152)
GREEN = (74, 164, 92)
GREEN_DARK = (38, 104, 66)
GOLD = (238, 178, 62)
STEEL = (176, 188, 196)
STEEL_DARK = (104, 120, 130)
PINK = (255, 150, 150)


class Canvas:
    """A tiny RGB raster canvas with scanline drawing primitives."""

    def __init__(self, width=WIDTH, height=HEIGHT):
        self.width = width
        self.height = height
        self.buf = bytearray(width * height * 3)

    def _row_span(self, y, x0, x1, color):
        if y < 0 or y >= self.height:
            return
        x0 = max(0, x0)
        x1 = min(self.width - 1, x1)
        if x1 < x0:
            return
        start = (y * self.width + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    _blend_tables = {}

    def _blend_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= self.height:
            return
        x0 = max(0, x0)
        x1 = min(self.width - 1, x1)
        if x1 < x0:
            return
        # Per-channel translation tables keep big translucent glows fast
        # while producing exactly the same pixels as per-pixel blending.
        key = (color, alpha)
        tables = self._blend_tables.get(key)
        if tables is None:
            inv = 255 - alpha
            tables = tuple(
                bytes((v * alpha + i * inv) // 255 for i in range(256))
                for v in color)
            self._blend_tables[key] = tables
        start = (y * self.width + x0) * 3
        end = start + (x1 - x0 + 1) * 3
        for offset, table in enumerate(tables):
            self.buf[start + offset:end:3] = \
                bytes(self.buf[start + offset:end:3]).translate(table)

    def fill_rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            if alpha == 255:
                self._row_span(y, int(x0), int(x1), color)
            else:
                self._blend_span(y, int(x0), int(x1), color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        for dy in range(-int(ry), int(ry) + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            if t < 0:
                continue
            dx = int(rx * math.sqrt(t))
            y = int(cy) + dy
            if alpha == 255:
                self._row_span(y, int(cx) - dx, int(cx) + dx, color)
            else:
                self._blend_span(y, int(cx) - dx, int(cx) + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, points, color, alpha=255):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / float(y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                if alpha == 255:
                    self._row_span(y, int(nodes[i]), int(nodes[i + 1]), color)
                else:
                    self._blend_span(y, int(nodes[i]), int(nodes[i + 1]), color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=255):
        self.fill_rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color, alpha)

    def thick_line(self, p0, p1, width, color, alpha=255):
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        # Translucent strokes stamp sparsely so alpha does not pile up
        # into hard dotted beads along the stroke.
        spacing = width * (0.35 if alpha == 255 else 0.45)
        steps = max(1, int(dist / max(2.0, spacing)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p0[0] + (p1[0] - p0[0]) * t,
                        p0[1] + (p1[1] - p0[1]) * t,
                        width / 2.0, color, alpha)

    def polyline(self, points, width, color, alpha=255):
        for a, b in zip(points, points[1:]):
            self.thick_line(a, b, width, color, alpha)

    def tapered_curve(self, p0, control, p1, r0, r1, color, outline=None):
        """Quadratic-bezier tentacle, optionally with a darker underlay."""
        steps = 42
        pts = []
        for i in range(steps + 1):
            t = i / steps
            x = ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * control[0]
                 + t * t * p1[0])
            y = ((1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * control[1]
                 + t * t * p1[1])
            pts.append((x, y, r0 + (r1 - r0) * t))
        if outline is not None:
            for x, y, r in pts:
                self.circle(x, y, r + 5, outline)
        for x, y, r in pts:
            self.circle(x, y, r, color)
        return pts


def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def png_bytes(canvas):
    raw = bytearray()
    stride = canvas.width * 3
    for y in range(canvas.height):
        raw.append(0)  # filter: none
        raw += canvas.buf[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", canvas.width, canvas.height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


# Scene pieces ------------------------------------------------------------

def _background(c):
    for y in range(HEIGHT):
        t = y / HEIGHT
        color = tuple(int(WALL_TOP[i] + (WALL_BOTTOM[i] - WALL_TOP[i]) * t)
                      for i in range(3))
        c._row_span(y, 0, WIDTH - 1, color)
    # Wall tiles.
    for x in range(64, WIDTH, 128):
        c.fill_rect(x, 0, x + 3, 724, TILE)
    for y in range(96, 724, 128):
        c.fill_rect(0, y, WIDTH - 1, y + 3, TILE)
    # Warm glow behind the chef (many faint steps, no visible banding).
    for r in range(480, 180, -20):
        c.ellipse(512, 430, r, int(r * 0.86), (255, 196, 110), alpha=7)
    # Hanging lanterns, left and right.
    for cx in (128, 896):
        c.thick_line((cx, 0), (cx, 74), 6, INK)
        c.ellipse(cx, 150, 104, 88, (255, 190, 96), alpha=70)
        c.ellipse(cx, 150, 66, 76, (255, 166, 66))
        c.ellipse(cx - 18, 128, 24, 44, (255, 205, 120))
        for dx in (-40, -20, 0, 20, 40):
            c.thick_line((cx + dx, 84), (cx + dx, 216), 4, (214, 110, 44))
        c.fill_rect(cx - 26, 66, cx + 26, 84, RED)
        c.fill_rect(cx - 26, 216, cx + 26, 234, RED)
        c.thick_line((cx, 234), (cx, 272), 5, RED)
        c.circle(cx, 282, 10, GOLD)
    # Shelves with jars and stacked bowls.
    for x0, x1 in ((36, 286), (738, 988)):
        c.fill_rect(x0, 356, x1, 372, WOOD_DARK)
        c.fill_rect(x0, 356, x1, 362, WOOD_LIGHT)
    jar_colors = [(214, 90, 70), (238, 178, 62), (74, 164, 92)]
    for i, cx in enumerate((92, 160, 228)):
        c.rounded_rect(cx - 26, 288, cx + 26, 356, 10, jar_colors[i])
        c.fill_rect(cx - 28, 278, cx + 28, 292, WOOD_DARK)
        c.ellipse(cx - 8, 316, 8, 20, CREAM, alpha=90)
    for i, cx in enumerate((796, 864, 932)):
        c.rounded_rect(cx - 26, 288, cx + 26, 356, 10, jar_colors[2 - i])
        c.fill_rect(cx - 28, 278, cx + 28, 292, WOOD_DARK)
        c.ellipse(cx - 8, 316, 8, 20, CREAM, alpha=90)


def _steam(c, cx, cy, scale=1.0):
    # Three parallel wisps swaying the same way, so they read as steam
    # rather than crossing into X shapes.
    for dx in (-32, 0, 32):
        pts = []
        for i in range(13):
            t = i / 12
            pts.append((cx + dx * scale + 11 * scale * math.sin(t * 4.4),
                        cy - t * 104 * scale))
        c.polyline(pts, max(7, int(14 * scale)), CREAM, alpha=36)


def _bowl(c, cx, cy, rx, body, garnish=True):
    """A ramen bowl: broth surface, tapered body, foot, toppings."""
    ry = int(rx * 0.30)
    depth = int(rx * 0.78)
    c.polygon([(cx - rx, cy), (cx + rx, cy),
               (cx + int(rx * 0.58), cy + depth),
               (cx - int(rx * 0.58), cy + depth)], body)
    c.fill_rect(cx - int(rx * 0.34), cy + depth,
                cx + int(rx * 0.34), cy + depth + int(rx * 0.14), body)
    c.ellipse(cx, cy, rx, ry, CREAM)
    c.ellipse(cx, cy, int(rx * 0.88), int(ry * 0.82), BROTH)
    # Noodle swirls.
    for dx, dy, r in ((-0.38, 0.05, 0.30), (0.05, -0.12, 0.34), (0.42, 0.10, 0.26)):
        c.ellipse(cx + dx * rx, cy + dy * ry, r * rx, r * ry, NOODLE)
        c.ellipse(cx + dx * rx, cy + dy * ry, r * rx * 0.55, r * ry * 0.55, BROTH)
    if garnish:
        # Halved egg.
        ex, ey = cx - rx * 0.52, cy - ry * 0.28
        c.ellipse(ex, ey, rx * 0.20, ry * 0.52, CREAM)
        c.ellipse(ex, ey, rx * 0.11, ry * 0.30, GOLD)
        # Narutomaki slice.
        nx, ny = cx + rx * 0.55, cy - ry * 0.30
        c.ellipse(nx, ny, rx * 0.17, ry * 0.46, CREAM)
        c.ellipse(nx, ny, rx * 0.09, ry * 0.25, PINK)
        c.ellipse(nx, ny, rx * 0.04, ry * 0.11, CREAM)
        # Nori sheet.
        c.polygon([(cx + rx * 0.18, cy - ry * 0.5),
                   (cx + rx * 0.48, cy - ry * 1.25),
                   (cx + rx * 0.72, cy - ry * 1.05),
                   (cx + rx * 0.44, cy - ry * 0.25)], GREEN_DARK)
        # Scallion rings.
        for dx, dy in ((-0.12, 0.35), (0.22, 0.42), (-0.30, -0.35), (0.08, 0.05)):
            c.ellipse(cx + dx * rx, cy + dy * ry, rx * 0.055, ry * 0.16, GREEN)
            c.ellipse(cx + dx * rx, cy + dy * ry, rx * 0.025, ry * 0.07, BROTH)


def _arm(c, root, control, tip, r0=36, r1=19):
    pts = c.tapered_curve(root, control, tip, r0, r1, OCTO, outline=OCTO_SHADE)
    # Suckers along the underside.
    for x, y, r in pts[8::7]:
        c.circle(x, y + r * 0.45, max(5, r * 0.30), SUCKER)
        c.circle(x, y + r * 0.45, max(2, r * 0.14), OCTO_LIGHT)
    # Curled gripping tip.
    c.circle(tip[0], tip[1], r1 + 4, OCTO_SHADE)
    c.circle(tip[0], tip[1], r1, OCTO)
    c.circle(tip[0], tip[1], r1 * 0.45, SUCKER)


def _chef(c):
    # Body and head (one cheerful dome), shaded at the edges.
    c.ellipse(512, 560, 238, 268, OCTO_SHADE)
    c.ellipse(512, 548, 228, 258, OCTO)
    c.ellipse(430, 380, 120, 150, OCTO_LIGHT, alpha=70)
    # Belly patch peeking above the counter.
    c.ellipse(512, 720, 130, 110, (255, 205, 168))
    # Freckle spots.
    for x, y, r in ((356, 470, 13), (382, 520, 9), (668, 470, 13), (642, 520, 9)):
        c.circle(x, y, r, OCTO_SHADE, alpha=120)
    # Headband: curved band, red disc, two ribbon tails fluttering right.
    for tail in ([(698, 262), (798, 226), (812, 282), (786, 268), (712, 314)],
                 [(702, 312), (800, 316), (786, 368), (764, 340), (700, 348)]):
        c.polygon([(x + 4, y + 5) for x, y in tail], OCTO_SHADE)
        c.polygon(tail, CREAM)
    band = []
    for i in range(25):
        t = i / 24
        x = 318 + t * 388
        y = 322 - 74 * math.sin(math.pi * t)
        band.append((x, y))
    c.polyline(band, 76, OCTO_SHADE)
    c.polyline(band, 64, CREAM)
    c.circle(512, 254, 36, RED)
    c.circle(500, 242, 11, (255, 140, 130))
    c.circle(712, 300, 24, CREAM)
    c.circle(712, 300, 10, RED)
    # Focused face: brows angled in, eyes locked on the work.
    c.thick_line((382, 378), (478, 404), 17, INK)
    c.thick_line((642, 378), (546, 404), 17, INK)
    for cx in (442, 582):
        c.ellipse(cx, 448, 44, 50, CREAM)
        c.circle(cx + 14, 462, 21, INK)          # pupils glance down-right
        c.circle(cx + 21, 454, 7, CREAM)
    c.ellipse(388, 528, 34, 20, PINK, alpha=130)
    c.ellipse(636, 528, 34, 20, PINK, alpha=130)
    # Small determined "o" mouth.
    c.ellipse(512, 540, 20, 26, (122, 44, 48))
    c.ellipse(512, 552, 12, 11, (232, 110, 120))
    # One bead of effort.
    c.ellipse(716, 420, 13, 20, (150, 205, 235))
    c.circle(712, 412, 5, CREAM)


def _arms_and_tools(c):
    # Arm 1 (upper left): ladle raised, dripping broth back to the pot.
    _arm(c, (356, 512), (206, 470), (172, 362))
    c.thick_line((172, 362), (282, 500), 14, WOOD_DARK)
    c.ellipse(296, 518, 52, 38, STEEL_DARK)
    c.ellipse(296, 510, 43, 29, BROTH)
    c.ellipse(282, 502, 16, 8, NOODLE)
    for x, y in ((272, 572), (300, 596), (326, 568)):
        c.ellipse(x, y, 7, 12, BROTH)
    # Arm 2 (mid left): presenting a small bowl.
    _arm(c, (338, 596), (196, 600), (140, 544))
    _bowl(c, 140, 504, 82, TEAL_BOWL)
    _steam(c, 140, 482, 0.62)
    # Arm 3 (lower left): scallion bunch fanned up, rings raining down.
    _arm(c, (368, 668), (226, 742), (298, 626))
    for dx, top in ((-48, 552), (-17, 534), (15, 536), (46, 558)):
        c.thick_line((298, 626), (298 + dx, top), 13, GREEN)
        c.thick_line((298, 626), (298 + dx, top), 6, (140, 210, 150))
        c.circle(298 + dx, top - 4, 11, GREEN)
    for x, y in ((246, 664), (282, 690), (318, 662), (262, 716), (306, 714)):
        c.circle(x, y, 9, GREEN)
        c.circle(x, y, 4, CREAM)
    # Arm 5 (upper right): chopsticks lifting a glossy noodle bundle.
    _arm(c, (668, 512), (818, 470), (852, 362))
    c.thick_line((852, 362), (738, 486), 12, WOOD_DARK)
    c.thick_line((874, 378), (774, 494), 12, WOOD_DARK)
    for i in range(7):
        x = 730 + i * 9
        pts = [(x + 7 * math.sin(j * 1.3 + i * 0.8), 492 + j * 20)
               for j in range(8)]
        c.polyline(pts, 13, (214, 164, 84))
        c.polyline(pts, 9, NOODLE)
    c.ellipse(758, 488, 42, 24, NOODLE)
    c.ellipse(744, 480, 18, 9, (255, 240, 196))
    # Arm 6 (mid right): serving a big steaming bowl.
    _arm(c, (686, 596), (828, 600), (884, 544))
    _bowl(c, 884, 504, 82, RED)
    _steam(c, 884, 482, 0.62)
    # Arm 7 (lower right): seasoning shaker dusting the hero bowl.
    _arm(c, (656, 668), (798, 742), (736, 628))
    c.rounded_rect(710, 536, 762, 628, 13, GOLD)
    c.fill_rect(710, 536, 762, 564, RED)
    c.fill_rect(710, 584, 762, 604, CREAM)
    for x in (724, 736, 748):
        c.circle(x, 550, 4.5, INK)
    for x, y in ((700, 662), (728, 690), (756, 664), (712, 724), (744, 726)):
        c.circle(x, y, 5.5, CREAM)


def _counter(c):
    c.fill_rect(0, 736, WIDTH - 1, HEIGHT - 1, WOOD)
    c.fill_rect(0, 720, WIDTH - 1, 748, WOOD_LIGHT)
    c.fill_rect(0, 748, WIDTH - 1, 760, WOOD_DARK)
    for x in range(64, WIDTH, 128):
        c.fill_rect(x, 760, x + 4, HEIGHT - 1, WOOD_DARK)
    for y in (846, 936):
        c.fill_rect(0, y, WIDTH - 1, y + 4, WOOD_DARK)
    # Big stock pot, left.
    c.ellipse(212, 742, 150, 34, STEEL_DARK)
    c.polygon([(62, 742), (362, 742), (338, 896), (86, 896)], STEEL)
    c.polygon([(62, 742), (130, 742), (118, 896), (86, 896)], (202, 214, 220))
    c.ellipse(212, 738, 150, 36, STEEL_DARK)
    c.ellipse(212, 736, 132, 29, BROTH)
    for dx, dy, r in ((-70, 0, 26), (6, -8, 34), (76, 2, 24)):
        c.ellipse(212 + dx, 736 + dy, r, r * 0.34, NOODLE)
    c.thick_line((62, 790), (30, 820), 16, STEEL_DARK)
    c.thick_line((362, 790), (394, 820), 16, STEEL_DARK)
    _steam(c, 212, 700, 1.05)
    # Hero bowl, centre on the counter.
    c.ellipse(545, 942, 162, 24, WOOD_DARK)
    _bowl(c, 545, 818, 152, NAVY)
    _steam(c, 545, 776, 0.9)
    # Chopsticks resting across the hero bowl.
    c.thick_line((448, 796), (646, 756), 10, WOOD_DARK)
    c.thick_line((456, 814), (652, 778), 10, WOOD_DARK)
    # Small side dishes.
    _bowl(c, 398, 920, 58, RED, garnish=False)
    c.ellipse(398, 920, 35, 11, GREEN)
    _bowl(c, 902, 900, 62, TEAL_BOWL, garnish=False)
    c.ellipse(902, 900, 36, 11, PINK)


def _front_arms(c):
    # Arm 4 (front left): placing a halved egg with care. Roots sit at
    # the counter edge so the arm visibly belongs to the chef.
    _arm(c, (438, 726), (322, 868), (438, 864), r0=34, r1=18)
    c.ellipse(474, 850, 40, 30, CREAM)
    c.ellipse(474, 850, 20, 16, GOLD)
    c.ellipse(466, 842, 7, 5, (255, 220, 140))
    # Arm 8 (front right): ringing the service bell -- order up!
    _arm(c, (592, 726), (724, 900), (820, 856), r0=34, r1=18)
    c.ellipse(856, 884, 62, 16, WOOD_DARK)
    c.ellipse(856, 862, 54, 40, GOLD)
    c.ellipse(838, 844, 18, 12, (255, 226, 150))
    c.circle(856, 818, 11, STEEL_DARK)
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        x0 = 856 + 74 * math.sin(ang)
        y0 = 856 - 62 * math.cos(ang)
        x1 = 856 + 96 * math.sin(ang)
        y1 = 856 - 84 * math.cos(ang)
        c.thick_line((x0, y0), (x1, y1), 7, GOLD)


def draw_scene():
    c = Canvas()
    _background(c)
    _chef(c)
    _arms_and_tools(c)
    _counter(c)
    _front_arms(c)
    # Gentle warm vignette at the corners.
    for cx, cy in ((0, 0), (WIDTH, 0), (0, HEIGHT), (WIDTH, HEIGHT)):
        c.ellipse(cx, cy, 360, 300, (30, 16, 20), alpha=42)
    return c


def render(path):
    """Draw the scene and write it as a PNG to ``path``."""
    data = png_bytes(draw_scene())
    with open(path, "wb") as fh:
        fh.write(data)
    return data


if __name__ == "__main__":
    try:
        os.makedirs("/output", exist_ok=True)
        render("/output/entry.png")
    except OSError:
        pass
