"""One Image: A Friendly Robot Trying to Bake Bread — 1024x1024 PNG.

Scene: a tiny, earnest kitchen robot dusted in flour proudly holds up a
hilariously lopsided sourdough loaf (one side ballooned, the other flat),
chef hat squished sideways, steam curling off the crust.

The scene is built once as a list of polygon/rect ops. It is rendered with
PIL when available and with a pure-stdlib scanline rasterizer otherwise
(the make.fun python runtime is bare), so the entry works either way.
No network, no external assets. Writes $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png).
"""
import math
import os

W = H = 1024
OPS = []  # (kind, data, (r, g, b), alpha)  kind: 'poly' | 'rect'


def add(pts, color, alpha=255):
    OPS.append(("poly", [(float(x), float(y)) for x, y in pts], color, alpha))


def rect(x0, y0, x1, y1, color, alpha=255):
    OPS.append(("rect", (float(x0), float(y0), float(x1), float(y1)), color, alpha))


# ---------- shape helpers (all return point lists) ----------

def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=72, a0=0.0, a1=2 * math.pi):
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts


def rrect_pts(cx, cy, w, h, r, rot=0.0):
    pts = []
    for ccx, ccy, a0 in ((w / 2 - r, -h / 2 + r, -math.pi / 2), (w / 2 - r, h / 2 - r, 0.0),
                         (-w / 2 + r, h / 2 - r, math.pi / 2), (-w / 2 + r, -h / 2 + r, math.pi)):
        for i in range(9):
            t = a0 + (math.pi / 2) * i / 8
            pts.append((ccx + r * math.cos(t), ccy + r * math.sin(t)))
    cr, sr = math.cos(rot), math.sin(rot)
    return [(cx + x * cr - y * sr, cy + x * sr + y * cr) for x, y in pts]


def capsule_pts(p1, p2, w):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    r = w / 2
    pts = []
    for i in range(13):  # cap around p2
        t = -math.pi / 2 + math.pi * i / 12
        pts.append((p2[0] + r * (ux * math.cos(t) + nx * math.sin(t)),
                    p2[1] + r * (uy * math.cos(t) + ny * math.sin(t))))
    for i in range(13):  # cap around p1
        t = math.pi / 2 + math.pi * i / 12
        pts.append((p1[0] + r * (ux * math.cos(t) + nx * math.sin(t)),
                    p1[1] + r * (uy * math.cos(t) + ny * math.sin(t))))
    return pts


def thick_line_pts(points, w):
    """Polygon for a polyline with round joints/caps (sampled curve ok)."""
    left, right = [], []
    n = len(points)
    for i, (x, y) in enumerate(points):
        if i == 0:
            dx, dy = points[1][0] - x, points[1][1] - y
        elif i == n - 1:
            dx, dy = x - points[i - 1][0], y - points[i - 1][1]
        else:
            dx, dy = points[i + 1][0] - points[i - 1][0], points[i + 1][1] - points[i - 1][1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        left.append((x + nx * w / 2, y + ny * w / 2))
        right.append((x - nx * w / 2, y - ny * w / 2))
    # round caps
    def cap(c, a_from, a_to):
        return [(c[0] + w / 2 * math.cos(a_from + (a_to - a_from) * i / 8),
                 c[1] + w / 2 * math.sin(a_from + (a_to - a_from) * i / 8)) for i in range(9)]
    a_end = math.atan2(points[-1][1] - points[-2][1], points[-1][0] - points[-2][0])
    a_start = math.atan2(points[1][1] - points[0][1], points[1][0] - points[0][0])
    return (left + cap(points[-1], a_end - math.pi / 2, a_end + math.pi / 2)
            + right[::-1] + cap(points[0], a_start + math.pi / 2, a_start + 3 * math.pi / 2))


def arc_pts(cx, cy, rx, ry, a0, a1, n=28):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def blob_pts(cx, cy, r, seed, squash=1.0, n=26):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        rr = r * (0.72 + 0.28 * math.sin(seed + i * 2.39) ** 2
                  + 0.18 * math.sin(seed * 3 + i * 5.1))
        pts.append((cx + rr * math.cos(t), cy + rr * squash * math.sin(t)))
    return pts


def heart_pts(cx, cy, s):
    pts = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 16, cy - y * s / 16))
    return pts


def star_pts(cx, cy, r):
    pts = []
    for i in range(8):
        t = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
    return pts


def expand(pts, d):
    """Push points away from centroid by ~d px (outline underlay)."""
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    out = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        L = math.hypot(dx, dy) or 1.0
        out.append((x + dx / L * d, y + dy / L * d))
    return out


def smooth_closed(pts, per=8):
    """Catmull-Rom closed spline through control points."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for j in range(per):
            t = j / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    return out


def outlined(pts, fill, outline, ow=7, alpha=255):
    add(expand(pts, ow), outline, alpha)
    add(pts, fill, alpha)


def outlined_group(shapes, fill, outline, ow=7):
    for s in shapes:
        add(expand(s, ow), outline)
    for s in shapes:
        add(s, fill)


def lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


# ---------- palette ----------
INK = (58, 42, 38)
WALL_T, WALL_B = (250, 233, 205), (243, 214, 175)
WOOD_T, WOOD_B = (196, 138, 84), (150, 98, 58)
TEAL, TEAL_D = (74, 178, 168), (46, 130, 126)
CREAM = (255, 248, 232)
ORANGE = (244, 130, 62)
PINK = (248, 150, 150)
CRUST, CRUST_D, CRUST_L = (217, 144, 63), (176, 104, 42), (238, 183, 102)
FLOUR = (255, 255, 252)
WHITE = (255, 255, 255)

# ---------- background: warm kitchen wall + counter ----------
for i in range(128):
    t = i / 127
    rect(0, i * 8, W, i * 8 + 8, lerp(WALL_T, WALL_B, t))
for y in range(128, 812, 128):  # faint tile lines
    rect(0, y, W, y + 3, (214, 180, 140), 110)
for row in range(7):
    off = 128 if row % 2 else 0
    for x in range(off, W, 256):
        rect(x, row * 128, x + 3, min(812, row * 128 + 128), (214, 180, 140), 80)
add(ellipse_pts(512, 470, 415, 415), (255, 246, 220), 95)  # spotlight
# counter
add([(0, 812), (W, 812), (W, 866), (0, 866)], (212, 156, 98))
for i in range(20):
    rect(0, 866 + i * 8, W, 866 + i * 8 + 8, lerp(WOOD_T, WOOD_B, i / 19))
rect(0, 808, W, 814, (230, 184, 128))
for x in range(170, W, 256):
    rect(x, 866, x + 4, H, (120, 76, 44), 90)

# flour sack (left) + rolling pin (right): quiet kitchen hints
sack = [(118, 812), (112, 700), (128, 648), (196, 640), (232, 664), (238, 812)]
outlined(sack, (232, 214, 182), INK, 6)
add(ellipse_pts(178, 648, 52, 20), FLOUR)
add(ellipse_pts(178, 640, 34, 15), WHITE)
outlined(heart_pts(178, 738, 34), (214, 96, 84), INK, 4)
pin = capsule_pts((742, 852), (920, 838), 44)
outlined(pin, (222, 178, 128), INK, 6)
outlined(capsule_pts((700, 856), (748, 852), 20), (176, 120, 74), INK, 5)
outlined(capsule_pts((916, 838), (964, 834), 20), (176, 120, 74), INK, 5)

# spilled flour + shadow on counter
add(blob_pts(512, 838, 250, 1.7, squash=0.16), FLOUR, 150)
add(blob_pts(300, 852, 90, 4.2, squash=0.18), FLOUR, 130)
add(ellipse_pts(512, 826, 215, 30), (110, 70, 40), 90)

# ---------- robot ----------
# legs + feet (tiptoe stance, feet apart)
for sx in (-1, 1):
    outlined(capsule_pts((512 + sx * 58, 726), (512 + sx * 84, 792), 42), TEAL_D, INK, 6)
    outlined(ellipse_pts(512 + sx * 96, 806, 56, 24), ORANGE, INK, 6)
# arms raised, holding the loaf up (drawn before body so shoulders tuck in)
for sx in (-1, 1):
    arm = thick_line_pts([(512 + sx * 88, 642), (512 + sx * 202, 548),
                          (512 + sx * 176, 414 if sx < 0 else 466)], 46)
    outlined(arm, TEAL, INK, 7)
# body
body = ellipse_pts(512, 668, 122, 104)
outlined(body, TEAL, INK, 7)
add(ellipse_pts(466, 626, 52, 62, rot=0.4), (140, 216, 206), 120)  # sheen
# apron
apron = [(448, 606), (576, 606), (600, 748), (424, 748)]
outlined(apron, CREAM, INK, 6)
add(capsule_pts((462, 608), (486, 570), 16), CREAM)
add(capsule_pts((562, 608), (538, 570), 16), CREAM)
outlined(rrect_pts(512, 700, 92, 58, 14), (250, 238, 214), INK, 5)  # pocket
add(heart_pts(512, 648, 26), (232, 92, 92))
add(blob_pts(468, 724, 30, 2.9, squash=0.7), FLOUR, 210)  # flour smears
add(blob_pts(560, 672, 20, 5.4, squash=0.8), FLOUR, 200)
# ear knobs
for sx in (-1, 1):
    outlined(ellipse_pts(512 + sx * 152, 502, 30, 38), ORANGE, INK, 6)
    add(ellipse_pts(512 + sx * 152, 502, 13, 17), (255, 190, 120))
# head
head = ellipse_pts(512, 492, 156, 130)
outlined(head, TEAL, INK, 7)
add(ellipse_pts(512, 500, 128, 104), CREAM)  # face plate
add(blob_pts(418, 446, 30, 3.3, squash=0.75), FLOUR, 225)  # flour on forehead
add(blob_pts(612, 562, 22, 6.1, squash=0.8), FLOUR, 210)
for x, y, r in ((392, 478, 7), (640, 462, 6), (606, 428, 5)):
    add(ellipse_pts(x, y, r, r), FLOUR, 220)
# face: big eyes looking up at the loaf, proud open smile
for sx in (-1, 1):
    ex = 512 + sx * 56
    add(ellipse_pts(ex, 488, 34, 42), WHITE)
    add(ellipse_pts(ex, 472, 21, 26), (74, 52, 40))       # iris, raised
    add(ellipse_pts(ex, 470, 12, 15), (30, 22, 20))       # pupil
    add(ellipse_pts(ex - 7, 460, 7, 9), WHITE)            # highlights
    add(ellipse_pts(ex + 8, 482, 4, 5), WHITE)
    brow = thick_line_pts(arc_pts(ex, 444, 34, 20, math.pi * 1.12, math.pi * 1.88), 9)
    add(brow, INK)
    add(ellipse_pts(512 + sx * 96, 546, 26, 15), PINK, 165)  # blush
add(ellipse_pts(512, 526, 10, 7), ORANGE)  # nose
mouth = ellipse_pts(512, 552, 40, 34, a0=0.08 * math.pi, a1=0.92 * math.pi)
add(mouth + [(472, 552)], (122, 52, 44))
add(ellipse_pts(512, 572, 24, 13), (244, 130, 140))  # tongue
# sweat drop of earnest effort
drop = smooth_closed([(275, 436), (292, 470), (288, 496), (275, 506),
                          (262, 496), (258, 470)], per=6)
outlined(drop, (140, 205, 245), INK, 4)
add(ellipse_pts(270, 482, 6, 9), WHITE, 200)

# ---------- the lopsided loaf (the joke) ----------
# flat little left end, huge ballooned right end drooping down, tilted.
loaf = smooth_closed([(272, 332), (332, 268), (428, 212), (556, 184),
                      (692, 196), (792, 252), (846, 346), (800, 428),
                      (712, 462), (596, 458), (472, 438), (366, 404),
                      (302, 374)])
outlined(loaf, CRUST, INK, 8)
# crust shading: dark belly, pale crown (kept inside silhouette)
add(smooth_closed([(330, 384), (460, 416), (600, 428), (716, 416), (778, 376),
                   (716, 436), (596, 444), (472, 426), (380, 396)]), CRUST_D, 150)
add(smooth_closed([(340, 248), (470, 214), (610, 210), (712, 240), (640, 262),
                   (500, 252), (408, 264)]), CRUST_L, 170)
add(blob_pts(560, 224, 120, 1.2, squash=0.30), FLOUR, 120)  # flour dusting
add(blob_pts(368, 262, 62, 7.7, squash=0.34), FLOUR, 110)
# score slashes on the swollen side + one tiny slash on the flat side
for cx, cy, s, rot in ((618, 292, 58, -0.5), (700, 350, 52, -0.6), (566, 362, 46, -0.45)):
    slash = ellipse_pts(cx, cy, s, s * 0.30, rot=rot)
    add(slash, (250, 226, 182))
    add(ellipse_pts(cx, cy - 4, s * 0.8, s * 0.16, rot=rot), (255, 240, 205))
add(ellipse_pts(336, 314, 30, 9, rot=-0.35), (250, 226, 182))
# hands gripping under the loaf
for sx, hx, hy in ((-1, 336, 402), (1, 684, 458)):
    outlined(ellipse_pts(hx, hy, 34, 30), TEAL, INK, 6)
    for fx in (-18, 0, 18):
        add(ellipse_pts(hx + fx, hy - 24, 10, 13), TEAL)
    add(blob_pts(hx, hy + 6, 20, 3.9 + sx, squash=0.7), FLOUR, 215)
# chef hat squished between loaf and head, tilted in defeat
hat_band = rrect_pts(398, 430, 156, 46, 18, rot=-0.34)
hat_puffs = [ellipse_pts(336, 396, 48, 40, rot=-0.34),
             ellipse_pts(404, 378, 56, 46, rot=-0.34),
             ellipse_pts(466, 398, 44, 36, rot=-0.34)]
outlined_group(hat_puffs + [hat_band], WHITE, INK, 7)
add(blob_pts(420, 388, 22, 8.8, squash=0.7), (238, 230, 214), 200)
# steam curls + wobble lines + falling crumbs + flour puffs
for cx, ph in ((470, 0.0), (610, 2.1)):
    pts = [(cx + 20 * math.sin(ph + i * 0.55), 152 - i * 12) for i in range(10)]
    add(thick_line_pts(pts, 13), (255, 255, 255), 150)
for cx, cy, r, a0, a1 in ((198, 300, 44, -0.7, 0.7), (882, 336, 48, math.pi - 0.7, math.pi + 0.7)):
    add(thick_line_pts(arc_pts(cx, cy, r, r, a0, a1), 10), INK, 120)
for x, y, r in ((796, 540, 10), (828, 592, 8), (772, 612, 7), (238, 500, 8)):
    add(ellipse_pts(x, y, r, r * 0.8), CRUST_D)
for cx, cy, r, a in ((292, 440, 34, 150), (736, 500, 38, 140), (512, 540, 0, 0),
                     (196, 640, 26, 110), (838, 660, 28, 110)):
    if r:
        add(blob_pts(cx, cy, r, cx * 0.01, squash=0.75), FLOUR, a)
for x, y, r in ((150, 300, 20), (884, 250, 24), (820, 520, 16), (176, 520, 15)):
    add(star_pts(x, y, r), (250, 205, 110), 200)

# ---------- backends ----------

def render_pil(path):
    from PIL import Image, ImageDraw
    ss = 3
    img = Image.new("RGB", (W * ss, H * ss), (255, 255, 255))
    d = ImageDraw.Draw(img)
    for kind, data, color, alpha in OPS:
        if kind == "rect":
            shape = [v * ss for v in data]
            draw = lambda dr, c: dr.rectangle(shape, fill=c)
        else:
            shape = [(x * ss, y * ss) for x, y in data]
            draw = lambda dr, c: dr.polygon(shape, fill=c)
        if alpha >= 255:
            draw(d, color)
        else:
            ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
            draw(ImageDraw.Draw(ov), color + (alpha,))
            img.paste(Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"), (0, 0))
            d = ImageDraw.Draw(img)
    img = img.resize((W, H), Image.LANCZOS)
    img.save(path, "PNG", optimize=True)


def render_stdlib(path):
    import struct
    import zlib
    ss = 2
    sw, sh = W * ss, H * ss
    px = bytearray(sw * sh * 3)

    def span(y, x0, x1, color, alpha):
        x0 = max(0, x0)
        x1 = min(sw, x1)
        if x1 <= x0 or not (0 <= y < sh):
            return
        i = (y * sw + x0) * 3
        if alpha >= 255:
            px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
        else:
            ia = 255 - alpha
            r, g, b = color
            for _ in range(x0, x1):
                px[i] = (r * alpha + px[i] * ia) // 255
                px[i + 1] = (g * alpha + px[i + 1] * ia) // 255
                px[i + 2] = (b * alpha + px[i + 2] * ia) // 255
                i += 3

    for kind, data, color, alpha in OPS:
        if kind == "rect":
            x0, y0, x1, y1 = (int(v * ss) for v in data)
            for y in range(max(0, y0), min(sh, y1)):
                span(y, x0, x1, color, alpha)
            continue
        pts = [(x * ss, y * ss) for x, y in data]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(sh, int(max(ys)) + 1)):
            yc = y + 0.5
            nodes = []
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for a, b in zip(nodes[::2], nodes[1::2]):
                span(y, int(math.ceil(a - 0.5)), int(math.ceil(b - 0.5)), color, alpha)
    # box downsample ss x ss -> 1024
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            o = (y * W + x) * 3
            for c in range(3):
                s = 0
                for dy in range(ss):
                    base = ((y * ss + dy) * sw + x * ss) * 3 + c
                    for dx in range(ss):
                        s += px[base + dx * 3]
                out[o + c] = s // (ss * ss)
    raw = b"".join(b"\x00" + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(
            ">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    try:
        import PIL  # noqa: F401
        render_pil(path)
        backend = "PIL"
    except ImportError:
        render_stdlib(path)
        backend = "stdlib"
    print(f"entry.png bytes: {os.path.getsize(path)} backend: {backend}")


if __name__ == "__main__":
    main()
