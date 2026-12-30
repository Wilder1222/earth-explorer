"""Metric miniature landmarks. Blender background process only, independent of the artist's session."""

import bpy, numpy as np, json, gzip, random
from math import pi, sin, cos, sqrt, atan2
from pathlib import Path

assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
palette = {}


def paint(c):
    if c not in palette:
        m = bpy.data.materials.new("Gouache_%06x" % c)
        m.diffuse_color = tuple((v / 255) ** 2.2 for v in c.to_bytes(3, "big")) + (1.0,)
        palette[c] = m
    return c


ivory = 0xF9ECCD
cream = 0xE7D6B0
stone = 0xC5AC89
warm = 0xAD8663
slate = 0x394748
blue = 0x486074
grey = 0x887C6B
shade = 0x41342B
wood = 0x7B3822
red = 0xB73521
gold = 0xE5A329
sun = 0xFFCD54
green = 0x2B7364
silver = 0xD0D9D6
glass = 0x43838C
tile = 0x495658
tau = 2 * pi


def ring(x, y, z, r, n, aspect=1, a=0):
    return [(x + r * cos(tau * k / n + a), y + r * aspect * sin(tau * k / n + a), z) for k in range(n)]


def loft(rows, c, closed=True):
    n = len(rows[0])
    start = len(V)
    for row in rows:
        V.extend(row)
    for k in range(len(rows) - 1):
        l = start + k * n
        for i in range(n):
            a = l + i
            b = l + (i + 1) % n
            F.append((a, b, b + n, a + n))
            C.append(c)
    if closed:
        F.extend([tuple(reversed(range(start, start + n))), tuple(range(len(V) - n, len(V)))])
        C.extend([c, c])


def rect(x, y, z, w, d, a=0):
    return [
        (
            x + i * w * 0.5 * cos(a) - j * d * 0.5 * sin(a),
            y + i * w * 0.5 * sin(a) + j * d * 0.5 * cos(a),
            z,
        )
        for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]


def box(x, y, z, w, d, h, c, a=0, k=1):
    loft([rect(x, y, z, w, d, a), rect(x, y, z + h, w * k, d * k, a)], c)


def cyl(x, y, z, r, h, c, top=None, n=20, aspect=1, a=0):
    loft([ring(x, y, z, r, n, aspect, a), ring(x, y, z + h, r if top is None else top, n, aspect, a)], c)


def rod(p, q, r, c, n=7, rr=None):
    from mathutils import Vector

    A = Vector(p)
    B = Vector(q)
    N = (B - A).normalized()
    X = N.orthogonal().normalized()
    Y = N.cross(X)
    loft(
        [
            [tuple(origin + radius * (X * cos(tau * k / n) + Y * sin(tau * k / n))) for k in range(n)]
            for origin, radius in [(A, r), (B, r if rr is None else rr)]
        ],
        c,
    )


def globe(x, y, z, r, c, h=1, aspect=1, n=14):
    loft(
        [
            ring(x, y, z + r * h * sin(t), max(0.008, r * cos(t)), n, aspect)
            for t in [-1.55, -1.1, -0.6, 0, 0.6, 1.1, 1.55]
        ],
        c,
    )


def col(x, y, z, r, h, c):
    cyl(x, y, z, r, h, c, r * 0.81, 12)
    for dz in [0, h - 0.29 * r]:
        cyl(x, y, z + dz, r * 1.25, 0.31 * r, ivory, n=12)


def fascia(x, y, z, w, d, h, c=shade, count=6):
    for sign in [-1, 1]:
        for j in range(count):
            box(x + ((j + 0.5) / count - 0.5) * w, y + sign * d * 0.5, z, w * 0.49 / count, 0.14, h, c)


def eastroof(x, y, z, w, d, h, c):
    def rim(t, spread, dz, turn):
        row = []
        for side in range(4):
            for j in range(12):
                u = 1 - j / 6
                px, py = [(u, 1), (-1, u), (-u, -1), (1, -u)][side]
                row.append(
                    (x + px * t * w * 0.5, y + py * spread * d * 0.5, z + dz + h * turn * abs(u) ** 4)
                )
        return row

    first = rim(1, 1, 0, 0.225)
    loft([rim(0.98, 0.98, -0.44, 0.225), first], green)
    loft(
        [
            first,
            rim(0.73, 0.62, h * 0.245, 0.083),
            rim(0.5, 0.28, h * 0.59, 0.035),
            rim(0.38, 0.021, h, 0),
        ],
        c,
    )
    box(x, y, z + h, w * 0.45, 0.61, 0.61, sun if c == gold else slate)
    for k in range(4):
        p = first[k * 12]
        q = (x + (p[0] - x) * 0.68, y + (p[1] - y) * 0.52, z + 0.33 * h)
        for u, v in [
            (p, q),
            (q, (x + (p[0] - x) * 0.38, y, z + h)),
            (p, (p[0] + (p[0] - x) * 0.026, p[1] + (p[1] - y) * 0.03, p[2] + 0.78)),
        ]:
            rod(u, v, 0.235, sun if c == gold else slate)
    for k in range(0, len(first), 2):
        p = first[k]
        q = (x + (p[0] - x) * 0.71, y + (p[1] - y) * 0.6, z + 0.315 * h)
        rod(p, q, 0.08, sun if c == gold else 0x74838A, 4)


def merlons(x, y, z, w, d, count):
    for sign in [-1, 1]:
        for k in range(count):
            box(
                x + ((k + 0.5) / count - 0.5) * w,
                y + sign * d * 0.5,
                z,
                w / count * 0.63,
                0.57,
                0.8,
                cream,
            )


def crown(x, y, z, r, n, c, h):
    for j in range(n):
        t = tau * j / n
        cyl(x + r * cos(t), y + r * sin(t), z, r * 0.14, h, c, 0.042, 7)


def details(id):
    if id == "palace":
        for i in range(3):
            w = 108 - 8 * i
            d = 74 - 7 * i
            z = i * 2.7
            box(0, 0, z - 1, w, d, 3.65, cream)
            box(0, 0, z + 2.42, w + 0.67, d + 0.67, 0.31, ivory)
            for s in [-1, 1]:
                for j in range(45):
                    x = (j - 22) * w / 45
                    if min(abs(x), abs(abs(x) - 29)) > 3.8:
                        cyl(x, s * d / 2, z + 2.67, 0.23, 1.25, ivory, n=6)
                box(0, s * d / 2, z + 3.43, w, 0.28, 0.35, ivory)
        for side in [-1, 1]:
            for k in range(30):
                for x in [-29, 0, 29]:
                    box(x, side * (45 - 0.64 * k), 0.26 * k, 8.2, 0.71, 0.53, ivory)
        box(0, 0, 8.1, 57, 29, 12, wood)
        for s in [-1, 1]:
            for k in range(11):
                x = (k - 5) * 5.6
                box(x, 14.48 * s, 8.64, 4.68, 0.32, 7.2, red)
                for j in range(5):
                    box(x - 1.7 + j * 0.85, 14.7 * s, 12, 0.62, 0.21, 3.2, 0x733022)
            for j in range(12):
                x = 5.62 * (j - 5.5)
                cyl(x, s * 17.3, 8.16, 0.58, 10.4, red, n=12)
                for i in range(3):
                    box(
                        x,
                        s * 17.3,
                        16.6 + 0.63 * i,
                        2.8 + i * 0.8,
                        2.36 + i * 0.73,
                        0.6,
                        [green, gold, blue][i],
                    )
        for sign in [-1, 1]:
            for k in range(5):
                cyl(sign * 30.9, (k - 2) * 5.8, 8.16, 0.55, 10, red, n=10)
        box(0, 0, 18, 66, 38, 1.2, green)
        eastroof(0, 0, 19, 74, 45, 5.6, gold)
        box(0, 0, 21, 53, 24, 4, red)
        box(0, 0, 24.2, 56, 26, 1.2, green)
        eastroof(0, 0, 25.4, 64, 33, 9.4, gold)
        # Follow the same four curved roof sections as eastroof, including upturned eaves.
        for z, w, d, h in [(19, 74, 45, 5.6), (25.4, 64, 33, 9.4)]:
            for sign in (-1, 1):
                for j in range(65):
                    u = (j - 32) / 32
                    line = [
                        (0.5 * w * u * t, sign * 0.5 * d * v, z + h * (f + lift * abs(u) ** 4) + 0.08)
                        for t, v, f, lift in [
                            (1, 1, 0, 0.225),
                            (0.73, 0.62, 0.245, 0.083),
                            (0.5, 0.28, 0.59, 0.035),
                            (0.38, 0.021, 1, 0),
                        ]
                    ]
                    for a, b in zip(line, line[1:]):
                        rod(a, b, 0.12, 0xFFBC36, 5)
                    if abs(u) == 1:
                        for j in range(6):
                            q = (j + 0.5) / 8
                            x, y, t = [a * (1 - q) + b * q for a, b in zip(*line[:2])]
                            globe(x, y, t + 0.3, 0.25, sun, 1.6, n=6)
                for i in range(35):
                    x = (i - 17) * w * 0.025
                    y = sign * d * 0.424
                    box(x, y, z - 1.15, 1.08, 1.04, 0.55, blue)
                    box(x, y, z - 0.79, 1.43, 1.29, 0.26, green)
                    box(x, y * 1.03, z - 1.14, 0.36, 0.48, 0.36, gold)
                box(0, sign * d * 0.427, z - 1.52, w * 0.86, 0.45, 0.17, sun)
        box(0, -14.54, 22.51, 6.2, 0.34, 2.75, gold)
        box(0, -14.76, 22.51, 5.75, 0.2, 2.29, 0x234570)
        for j in range(-1, 2):
            for dz in [-0.26, 0.12, 0.39]:
                box(j * 1.39, -14.92, 22.51 + dz, 0.7, 0.11, 0.13, sun)
            box(j * 1.39, -14.92, 22.51, 0.13, 0.11, 1.13, sun)
        for sign in [-1, 1]:
            for j in range(24):
                y = sign * (35.5 - j * 0.605)
                for x in [-34, -24, -4.7, 4.7, 24, 34]:
                    cyl(x, y, 3.8 + j * 0.18, 0.245, 1.2, ivory, n=6)
    elif id == "angkor":
        for i in range(4):
            d = 164 - i * 23
            box(0, 0, i * 3 - 2, d, d, 5, 0xC39E69, k=0.95)
            box(0, 0, i * 3 + 2.6, d, d, 0.51, stone)
        for d, z in [(77, 3), (53, 10), (33, 14)]:
            for j in range(4):
                t = j * pi / 2
                x = d * cos(t)
                y = d * sin(t)
                for k in range(21):
                    m = (k - 10) * d / 10
                    cyl(x + m * sin(t), y - m * cos(t), z, 0.75, 5, warm, n=8)
                box(x, y, z + 4.6, 8, d * 2, 1.1, stone, t)
                box(x, y, z + 5.7, 8, d * 2, 3.8, 0x78634B, t, 0.52)
                box(x, y, z, 13, 14, 10, warm, t)
        for x, y, h in [(0, 0, 48)] + [(i * 26, j * 26, 29) for i in [-1, 1] for j in [-1, 1]]:
            box(x, y, 12, 19, 19, 9, 0x9A7759, k=0.89)
            for k in range(9):
                r = 9.3 * (1 - k / 10) ** 0.69
                z = 21 + k * h / 9
                cyl(x, y, z, r, h / 9, 0x89715A, r * 0.81, 12)
                cyl(x, y, z, r + 0.34, 0.43, stone, n=12)
                crown(x, y, z, r * 0.88, 9, 0xB69870, h * 0.146)
            cyl(x, y, 21 + h, 1.93, 4, stone, 0.18)
    elif id == "pisa":
        cyl(0, 0, -1, 10, 1.4, stone, n=48)
        for i in range(8):
            r = 7.7 if i == 0 else 5.65 if i < 7 else 4.3
            z = 0 if i == 0 else 11 + (i - 1) * 6.68
            h = 11 if not i else 6.68
            x = z * 0.067
            cyl(x, 0, z, r, h, cream if i == 0 else warm, n=44)
            for k in range(4):
                cyl(x + 0.067 * h * k / 4, 0, z + h * k / 4, r + 0.066, 0.24, ivory, n=44)
            outer = 8.2 if i < 7 else 4.85
            cyl(x, 0, z, outer, 0.43, ivory, n=48)
            n = 16 if not i else 30 if i < 7 else 12
            for j in range(n):
                t = tau * j / n
                col(
                    x + (outer - 0.47) * cos(t),
                    (outer - 0.47) * sin(t),
                    z,
                    0.28 if i else 0.4,
                    h - 0.67,
                    ivory,
                )
                last = None
                for a in range(5):
                    u = t + (1 - cos(pi * a / 4)) * pi / n
                    point = (
                        x + (outer - 0.47) * cos(u),
                        (outer - 0.47) * sin(u),
                        z + h - 1.44 + 0.84 * sin(pi * a / 4),
                    )
                    if last:
                        rod(last, point, 0.245, cream, 5)
                    last = point
            cyl(x + 0.26, 0, z + h - 0.72, outer, 0.72, ivory, n=48)
    elif id == "henge":
        rng = random.Random(67)
        for j in range(30):
            t = tau * j / 30
            if j not in [6, 10, 11, 14, 16, 18, 19, 21, 24, 25, 28]:
                box(
                    14.9 * cos(t),
                    14.9 * sin(t),
                    -0.6,
                    1.45,
                    2.09,
                    4.76 + rng.random() * 0.48,
                    grey,
                    t,
                    0.87,
                )
                if j in [0, 1, 2, 3, 7, 8, 22]:
                    u = t + pi / 30
                    box(14.9 * cos(u), 14.9 * sin(u), 4.15, 1.48, 3.24, 0.98, 0xAFA58C, u, 0.96)
            elif j % 2 == 0:
                box(14 * cos(t), 14 * sin(t), 0, 4, 1.73, 0.93, grey, t + 0.7)
        for j in range(5):
            t = j * 1.07 - 0.4
            h = 5.2 + 1.13 * (2 - abs(2 - j))
            for k in [-1, 1]:
                box(
                    7 * cos(t) + 1.41 * k * sin(t),
                    7 * sin(t) - 1.41 * k * cos(t),
                    -0.3,
                    1.73,
                    2.16,
                    h + 0.3,
                    0x827D6B,
                    t,
                    0.89,
                )
            if j not in [1, 4]:
                box(7 * cos(t), 7 * sin(t), h, 1.8, 5.16, 0.92, 0xB9AB98, t, 0.95)
        for j in range(19):
            cyl(
                10.8 * cos(j * 0.33),
                10.8 * sin(j * 0.33),
                -0.12,
                0.55,
                rng.uniform(0.64, 1.92),
                0x807973,
                0.36,
                5,
            )
    elif id in ("sanchi", "borobudur"):
        if id == "borobudur":
            for i in range(6):
                w = 121 - i * 9
                box(0, 0, i * 2.9 - 1, w, w, 3.75, 0x786857, k=0.967)
                box(0, 0, i * 2.9 + 2.61, w, w, 0.41, 0xAA9070)
                for j in range(4):
                    t = pi * j / 2
                    for a in range(13):
                        x = (a - 6) * w / 14
                        cyl(
                            x * cos(t) + w * 0.474 * sin(t),
                            x * sin(t) - w * 0.474 * cos(t),
                            i * 2.9 + 3,
                            0.84,
                            1.36,
                            grey,
                            0.24,
                            8,
                        )
            for side in range(4):
                t = side * pi * 0.5
                for j in range(59):
                    d = 62 - j * 0.591
                    box(d * cos(t), d * sin(t), j * 0.31 - 0.26, 1.13, 6.33, 0.76, stone, t)
                    for sign in [-1, 1]:
                        box(
                            d * cos(t) + sign * 3.24 * sin(t),
                            d * sin(t) - sign * 3.24 * cos(t),
                            j * 0.31,
                            0.89,
                            1.02,
                            1.5,
                            grey,
                            t,
                        )
            for k, num in enumerate([32, 24, 16]):
                r = 32 - k * 8
                cyl(0, 0, 17 + k * 2, r + 2, 2.36, grey, n=48)
                for j in range(num):
                    x = r * cos(j * tau / num)
                    y = r * sin(j * tau / num)
                    cyl(x, y, 19 + k * 2, 2, 2.8, 0x65594D, 1, 12)
                    cyl(x, y, 21 + k * 2, 1, 1.88, stone, 0.11, 9)
            cyl(0, 0, 22, 8, 6, stone, 3.8, 22)
            cyl(0, 0, 28, 3, 6, warm, 0.38)
        else:
            cyl(0, 0, -2, 19, 4, stone, n=44)
            loft(
                [ring(0, 0, 2 + 13 * sin(t * 0.15), 18 * cos(t * 0.15), 44) for t in range(11)], 0xC1946C
            )
            for k in range(66):
                cyl(21 * cos(tau * k / 66), 21 * sin(tau * k / 66), 0, 0.33, 2.4, stone, n=6)
            for k in range(4):
                t = tau * k / 4
                for a in [-2, 2]:
                    col(22 * cos(t) + a * sin(t), 22 * sin(t) - a * cos(t), 0, 0.55, 6.5, stone)
                for z in [6, 7.4, 8.8]:
                    box(22 * cos(t), 22 * sin(t), z, 1.24, 8, 0.86, warm, t)
            box(0, 0, 14, 4, 4, 2, cream)
            cyl(0, 0, 16, 0.23, 4.7, stone)
            for k in range(3):
                cyl(0, 0, 17 + k * 1.1, 2.34 - k * 0.52, 0.42, stone, 0.36)
    elif id in ("himeji", "leifeng", "foxiang", "potala", "tulou"):
        oriental(id)
    elif id in ("liberty", "moai", "corcovado"):
        figures(id)
    elif id in ("qutb", "hercules", "cordouan", "treasury", "arc", "gate", "washington"):
        masonry(id)
    else:
        skyline(id)


def oriental(id):
    if id == "himeji":
        box(0, 0, -3, 36, 28, 16, grey, k=0.8)
        for j in range(10):
            for side in [-1, 1]:
                for i in range(15):
                    box(
                        (i - 7 + (j % 2) * 0.25) * (2.16 - 0.037 * j),
                        side * (13.5 - j * 0.217),
                        1.26 * j,
                        2.09 - 0.036 * j,
                        0.68,
                        1.13,
                        grey if (j * 7 + i) % 3 else 0x9E9384,
                        k=0.947,
                    )
        for i in range(5):
            z = 13 + i * 5.64
            w = 27 - i * 3.6
            d = 21 - 2.77 * i
            box(0, 0, z, w, d, 5.51, ivory)
            fascia(0, 0, z + 1, w, d, 2, tile, 10 - i)
            eastroof(0, 0, z + 5, w + 5, d + 5, 5.7 if i == 4 else 3.7, slate)
            if i < 4:
                for j in ([-0.23, 0.23] if i < 2 else [0]):
                    for s in [1, -1]:
                        y = s * d * 0.49
                        x = w * j
                        loft([rect(x, y, z + 5.16, 9, 5), rect(x, y, z + 9.43, 0.24, 5)], ivory)
                        for k in [-1, 1]:
                            rod(
                                (x + k * 5.4, y + s * 2.5, z + 5), (x, y + s * 2.5, z + 9.56), 0.46, slate
                            )
        for x in [-3.5, 3.5]:
            cyl(x, 0, 46.2, 0.61, 2.17, gold, 0.16, 7)
    elif id in ("leifeng", "foxiang"):
        fox = id == "foxiang"
        count = 4 if fox else 5
        base = 13 if fox else 5
        cyl(0, 0, -2, 21, base + 2, stone, 18, 8, a=pi / 8)
        for i in range(count):
            z = base + i * (6.7 if fox else 8.55)
            r = 13 - i * (0.91 if fox else 1.55)
            h = 5.2 if fox else 6.39
            cyl(0, 0, z, r + 0.44, 0.59, cream, n=8)
            cyl(0, 0, z, r * 0.74, h, wood, n=8)
            for j in range(32):
                t = j * tau / 32
                R = r * 0.92 / cos((j % 4 - 2) * tau / 32)
                cyl(R * cos(t), R * sin(t), z, 0.25, h, red, n=7)
                cyl(R * cos(t), R * sin(t), z, 0.35, 0.85, gold, n=7)
            cyl(0, 0, z + h - 0.61, r + 0.23, 0.69, green, n=8)
            rows = []
            for a, b, c in [
                (1.37, -0.37, 1.39),
                (1.38, 0, 1.39),
                (1.0, 0.76, 0.46),
                (0.57, 2.85, 0.17),
                (0.04 if i == count - 1 else 0.44, 6.4 if i == count - 1 else 3.33, 0),
            ]:
                rows.append(
                    [
                        (u, v, z + h + b + c * ((j % 8 - 4) / 4) ** 4)
                        for j, (u, v, _) in enumerate(ring(0, 0, z, r * a, 64))
                    ]
                )
            loft(rows, gold if fox else 0x364E55)
            for j in range(0, 64, 8):
                for a, b in zip(rows[1:], rows[2:]):
                    rod(a[j], b[j], 0.17, sun if fox else 0x759697)
        apex = z + h + 6
        cyl(0, 0, apex, 0.48, 4 if fox else 13, gold, 0.09)
        for j in range(6):
            globe(0, 0, apex + j * (0.51 if fox else 1.05), 1.12 - j * 0.135, sun, 0.58)
    elif id == "potala":
        rng = random.Random(7)
        for i in range(4):
            box(0, 0, i * 6 - 8, 223 - i * 11, 82 - i * 7, 16, stone, k=0.939)
        for k in range(-5, 6):
            n = 11 - abs(k) + rng.randint(0, 2)
            x = k * 18
            y = rng.uniform(-11, 10)
            w = 21.4
            d = rng.uniform(36, 49)
            for j in range(n):
                z = 12 + j * 5.9
                W = w + (n - j) * 0.59
                D = d + (n - j) * 0.88
                box(x, y, z, W, D, 6.01, 0x963426 if abs(k) < 3 and j > 5 else ivory, k=0.979)
                fascia(x, y, z + 1.6, W, D - 0.27, 2.9, shade, 5)
            box(x, y, z + 5.31, w + 2, d + 2, 2, wood)
            box(x, y, z + 7, w + 3, d + 3, 0.61, cream)
            if abs(k) < 4:
                box(x, y, z + 7, 10, 12, 3, red)
                eastroof(x, y, z + 10, 15, 14, 4, gold)
                crown(x, y, z + 14, 2, 3, sun, 2)
        for i in range(7):
            box(-3, -42 - 3 * i, 13 - i * 2, 63, 7, 3.2, cream)
    else:
        # Individual bays leave the circular courtyard open.
        for j in range(64):
            t = tau * j / 64

            def bay(r, z, w, d, h, c):
                box(r * cos(t), r * sin(t), z, w, d, h, c, t)

            bay(24, -1, 8, 2.84, 15, 0xCB8E50)
            for z in [8.21, 11.47]:
                bay(28, z, 0.24, 0.61, 1.1, shade)
            for i in range(4):
                bay(19, i * 3.5, 2.13, 2, 0.37, wood)
                (
                    bay(18, i * 3.5, 0.2, 1.86, 3.5, wood)
                    if j % 3 == 0
                    else bay(18, i * 3.5, 0.2, 1.82, 0.78, red)
                )
                bay(19.95, i * 3.5, 0.2, 0.88, 2.75, shade)
            for a, b in [(17, 24), (30, 24)]:

                def sector(r, z):
                    return [(r * cos(u), r * sin(u), z) for u in [t - pi / 64, t + pi / 64]]

                loft(
                    [sector(a, 13.5) + sector(a, 14)[::-1], sector(b, 16.21) + sector(b, 16.77)[::-1]],
                    slate if j % 4 else blue,
                )
            bay(24, 16.53, 0.64, 2.46, 0.64, grey)


def figures(id):
    if id == "moai":
        box(0, 0, -3, 127, 13, 4, grey, k=0.96)
        for j, h in enumerate([6, 5, 6, 7.6, 5.8, 7, 8.6, 8.1, 7.7, 6.8, 6.5, 8.5, 5.7, 6.2, 5.1]):
            x = (j - 7) * 7
            w = h * 0.47
            c = [0x866E56, 0x796651, 0x928371][j % 3]
            box(x, 0, 1, w, w * 0.63, h * 0.46, c, k=0.66)
            box(x, -0.13, 1 + h * 0.42, w * 0.66, w * 0.53, h * 0.58, c, k=0.91)
            box(x, -w * 0.319, 1 + h * 0.74, w * 0.72, 0.47, 0.35, c)
            box(x, -w * 0.33, 1 + h * 0.56, 0.49, 0.88, h * 0.194, stone, k=0.61)
            box(x, -w * 0.32, 1 + h * 0.495, w * 0.39, 0.21, 0.17, shade)
            if j == 11:
                cyl(x, 0, 1 + h, 1.41, 1.36, 0x944527)
        return
    liberty = id == "liberty"
    patina = 0x6AAB91 if liberty else 0xE0D7BF
    if liberty:
        for j in range(11):
            t = tau * j / 11
            box(20 * cos(t), 20 * sin(t), -3, 12, 12, 9, warm, t + 0.65)
        cyl(0, 0, -4, 23, 11, stone, n=11)
        box(0, 0, 6, 26, 26, 12, stone, k=0.76)
        box(0, 0, 18, 21, 21, 3, cream)
        box(0, 0, 21, 18, 18, 20, stone, k=0.83)
        fascia(0, 0, 34, 16, 16, 5, shade, 5)
        for j in range(4):
            box(0, 0, 41 + j, 16 + j, 16 + j, 1.07, cream)
        box(0, 0, 45, 14, 14, 2, stone)
        z = 47
    else:
        box(0, 0, -4, 10, 9, 12, grey, k=0.77)
        z = 8
    loft(
        [
            [
                (x * (1 + 0.086 * sin(13 * tau * k / 52)), y * (1 + 0.1 * sin(13 * tau * k / 52)), a)
                for k, (x, y, a) in enumerate(ring(u, 0, z + v, r, 52, 0.74))
            ]
            for u, v, r in [
                (0, 0, 6 if liberty else 4.4),
                (-0.5, 2, 5.3 if liberty else 4),
                (0.5, 16, 3.35),
                (0, 23, 4.77),
                (0, 25, 4.83),
                (0, 26, 1.4),
            ]
        ],
        patina,
    )
    cyl(0, 0, z + 25, 1.34, 2.44, patina)
    globe(0, 0, z + 28, 1.89, patina, 1.22, 0.89)
    box(0, -1.57, z + 27.54, 0.43, 0.69, 0.95, patina, k=0.58)
    if liberty:
        for j in range(7):
            t = pi * j / 6
            rod(
                (1.7 * cos(t), 0, z + 28.9 + 1.6 * sin(t)),
                (5.46 * cos(t), 0, z + 29 + 5.3 * sin(t)),
                0.44,
                patina,
                6,
                0.035,
            )
        cyl(0, 0, z + 28.44, 2.23, 1.04, 0x3E8976, 2.42)
        for j in range(11):
            cyl(2.3 * cos(j * 0.58), 2.3 * sin(j * 0.58), z + 28.51, 0.17, 0.82, patina, n=6)
        rod((-3, 0, z + 23), (-6, -0.5, z + 29), 2.67, patina, 13, 1.31)
        rod((-6, -0.5, z + 29), (-6.5, -2, z + 38), 1.31, patina, 12, 0.91)
        globe(-6.5, -2, z + 38, 1.33, patina)
        cyl(-6.5, -2, z + 36, 0.65, 5.8, green, 1.17)
        cyl(-6.5, -2, z + 41, 1.13, 1.4, patina, 2.07)
        globe(-6.5, -2, z + 43.33, 1.29, gold, 1.26)
        rod((-6.5, -2, z + 43), (-5.24, -2, z + 46), 1.17, sun, 9, 0.06)
        rod((3, 0, z + 23), (6, -1, z + 16), 2.4, patina, 11, 1.65)
        rod((6, -1, z + 16), (4, -4, z + 19), 1.7, patina)
        box(4, -3, z + 17, 4, 1.46, 6, green, 0.46)
        for j in range(4):
            rod((-4, -2, z + 23 + j * 0.65), (4, -2, z + 17 + j * 0.65), 0.43, patina)
    else:
        for s in [-1, 1]:
            loft(
                [
                    [(x, y, z + v) for y, v in [(-w, b), (w, b), (w, t), (-w, t)]]
                    for x, w, b, t in [(s * 3, 2, 18, 25), (s * 9, 1.4, 19, 25), (s * 12, 0.91, 22, 24.8)]
                ],
                patina,
            )
            rod((s * 11.9, 0, z + 23.9), (s * 14, 0, z + 24.2), 0.62, cream)
            globe(s * 1.26, 0.64, z + 27.53, 0.87, grey, 2.34)


def masonry(id):
    if id == "washington":
        box(0, 0, -2, 17, 17, 48, cream, k=0.91)
        box(0, 0, 46, 15.47, 15.47, 106, ivory, k=0.68)
        box(0, 0, 152, 10.53, 10.53, 17, cream, k=0.009)
        fascia(0, 0, 149, 10, 10.7, 1.3, shade, 2)
    elif id == "hercules":
        box(0, 0, -3, 13, 13, 39, stone)
        for i in range(12):
            t = pi * (i % 4) / 2

            def pt(a, z):
                return (6.5 * cos(t) - a * sin(t), 6.5 * sin(t) + a * cos(t), z)

            rod(pt(-6.5, i * 3), pt(6.5, i * 3 + 3), 0.32, cream)
            x, y, z = pt(-1, i * 3 + 2.9)
            box(x, y, z, 0.35, 1.2, 2.5, shade, t)
        box(0, 0, 36, 14, 14, 1.3, cream)
        cyl(0, 0, 37, 5.61, 10, stone, n=8)
        for z in [42, 47]:
            cyl(0, 0, z, 6.3, 0.85, cream, n=8)
        cyl(0, 0, 47, 3.2, 5, glass)
        globe(0, 0, 52, 3.4, slate, 0.83)
    elif id in ("qutb", "cordouan"):
        light = id == "cordouan"
        seq = (
            [(5, 9, 21, 9), (21, 8, 32, 6), (32, 5, 54, 3.5), (54, 3.5, 62, 2.7)]
            if light
            else [
                (0, 7.15, 29, 4.54),
                (29, 4.51, 45, 3.73),
                (45, 3.66, 57, 2.88),
                (57, 2.8, 65, 2.15),
                (65, 2.14, 72.6, 1.37),
            ]
        )
        cyl(0, 0, -3, 24 if light else 8.6, 8 if light else 3.2, stone, n=48)
        for i, (z, r, top, t) in enumerate(seq):
            h = top - z
            c = ivory if light or i == 3 else 0xB15E3E
            cyl(0, 0, z, r, h, c, t, 36)
            for j in range(24):
                x = cos(j * tau / 24)
                y = sin(j * tau / 24)
                rod((r * x, r * y, z), (t * x, t * y, top), r * 0.061, c, 7, t * 0.06)
                if light and not j % 2:
                    rod(
                        ((r - 0.31) * x, (r - 0.31) * y, z + 2),
                        ((t + 0.34) * x, (t + 0.34) * y, top - 2),
                        t * 0.1,
                        shade,
                    )
            for k in [0.26, 0.74]:
                cyl(0, 0, z + h * k, r * (1 - k) + t * k + 0.24, 0.49, stone if light else wood)
            cyl(0, 0, top - 1.6, t, 1.53, stone if light else warm, t + 1.35)
            cyl(0, 0, top - 0.31, t + 1.37, 0.37, cream)
        if light:
            cyl(0, 0, 62, 2.63, 3.18, glass)
            globe(0, 0, 65, 2.95, slate, 0.83)
            cyl(0, 0, 67, 0.19, 1.75, gold)
    elif id == "treasury":
        rng = random.Random(4)
        # Sandstone joints, recess and flanking siq. Cut the central opening
        # into projecting fins rather than placing a wall behind the columns.
        for i in range(-11, 12):
            x = i * 3.6
            advance = max(0, abs(i) - 3) ** 1.28
            h = 48 + 5 * cos(i * 0.96) + rng.uniform(-2, 3)
            y = 8 - advance
            rock = rng.choice([0xBD7554, 0xA9583C, 0xD0805A, 0xC97653])
            rows = []
            for j in range(11):
                z = -7 + (h + 7) * j / 10
                u = x + sin(j * 0.75 + i) * 0.74
                v = y + sin(j * 0.83) * 1.45 + rng.uniform(-0.51, 1.21)
                rows.append(
                    [
                        (
                            a + sin(i + k + j) * 0.72,
                            b + rng.uniform(-1.15, 1.13),
                            c + rng.uniform(-0.84, 0.84),
                        )
                        for k, (a, b, c) in enumerate(rect(u, v, z, 6.3, 15))
                    ]
                )
            for j in range(10):
                loft(rows[j : j + 2], rock if j % 4 else 0xD98865)
            for k in range(3):
                xx = x + rng.uniform(-1, 1)
                yy = y - 7
                if abs(x) > 13:
                    rod(
                        (xx, yy, -5),
                        (xx + rng.uniform(-3, 3), yy + rng.uniform(-2, 3), h - 4),
                        rng.uniform(1, 2.65),
                        rock,
                        6,
                        0.32,
                    )
        for k in range(12):
            if k % 3:
                box((k - 5.5) * 2.06, -0.35, 2, 1.85, 1.63, 11.7, 0xD88D65)
        for s in [-1, 1]:
            for j in range(10):
                box(s * (4 + j * 0.87), -4.23, 14.65, 0.4, 3.74, 1.07, 0xFFC89C)
            for k in [-0.38, 0.38]:
                box(s * 2.79 + k, -1.68, 2, 0.44, 1.51, 10.1, 0xF4B086)
            box(s * 7, -2.44, 21, 1.76, 1.24, 6.75, 0xAA5639)
        for z in (13.62, 15.47, 18.93):
            box(0, -3.27, z, 27, 6.51, 0.27, cream)
        for j in range(5):
            box(0, -3, 0.42 * j, 28, 8 - j * 0.52, 0.42, 0xEAAD7B)
        box(0, -0.38, 2, 5, 2, 10, shade)
        for j in [-11, -7, -3, 3, 7, 11]:
            col(j, -4.64 if abs(j) < 8 else -2, 2, 1, 12, 0xF6C495)
            if abs(j) > 4:
                col(j, -3, 20, 0.72, 10, 0xE8A873)
        box(0, -3, 14, 26, 6, 1.48, 0xF0B58C)
        loft([rect(0, -4, 15.4, 17, 5), rect(0, -4, 19, 0.16, 5)], 0xE8A873)
        for s in [-1, 1]:
            rod((s * 9, -6.6, 15.32), (0, -6.6, 19.38), 0.34, cream)
            box(8.5 * s, -2.5, 19, 8.4, 6, 1.7, 0xF1B088)
            box(8.5 * s, -2.5, 30, 8.4, 6, 1.6, 0xF1B088)
            rod((s * 13, -5.48, 31), (s * 5, -5.48, 35), 0.74, cream)
        cyl(0, -3, 19, 3.88, 1.2, cream)
        for x, y, z in ring(0, -3, 20, 3.31, 9):
            col(x, y, z, 0.46, 10, 0xF8C497)
        cyl(0, -3, 30, 4.31, 1.3, 0xF5BD92)
        cyl(0, -3, 31, 4.2, 4.63, 0xE99974, 0.94)
        globe(0, -3, 37, 1.19, 0xF5B88D, 1.4)
    elif id == "gate":
        for x in [-18, -11, -4, 4, 11, 18]:
            for y in [-5, 5]:
                col(x, y, 0, 1.19, 15, cream)
            box(x, 0, -2, 2.53, 10, 17, stone)
        for s in [-1, 1]:
            box(27 * s, 0, -2, 13, 10, 12, stone)
            for i in range(5):
                col(27 * s + (i - 2) * 2.8, -6, 0, 0.68, 10, cream)
            box(27 * s, 0, 10, 15, 14, 1.4, cream)
        for i in range(3):
            box(0, 0, 15 + i * 1.82, 41 - 1.12 * i, 14, 1.83, [cream, stone, ivory][i])
        box(0, 0, 20, 11, 7, 1.8, stone)
        for j in [-3, -1, 1, 3]:
            globe(j, 0, 23.7, 0.82, green, 1, 2)
            rod((j, -1, 24), (j, -2, 25.53), 0.46, green)
            globe(j, -2.4, 25.35, 0.54, green, 1, 1.59)
            for y in [1, -1]:
                rod((j, y, 22), (j, y * 0.87, 23.8), 0.22, green)
        rod((0, 1, 22), (0, 1, 26), 0.87, green, 8, 0.38)
        rod((0, 1, 26), (0, 1, 27), 0.14, green)
        globe(0, 1, 27, 1, green, 0.37)
    else:
        for s in [-1, 1]:
            for y in [-8.4, 8.4]:
                box(s * 17, y, -2, 15, 11, 36, cream)
                for k in range(5):
                    globe(s * (13 + k * 2), y * 1.63, 10 + sin(k * 0.86) * 4, 1.42, stone, 3)
            box(s * 17, 0, 15, 15, 28, 19, cream)
        for i in range(24):
            a, b = i * pi / 24, (i + 1) * pi / 24
            loft(
                [
                    [
                        (10 * cos(t), y, z)
                        for y, z in [(-14, 22 + 10 * sin(t)), (14, 22 + 10 * sin(t)), (14, 35), (-14, 35)]
                    ]
                    for t in (a, b)
                ],
                ivory if i % 2 else cream,
            )
        for j, (w, h, c) in enumerate(
            [(50, 3, stone), (51, 1, ivory), (49, 6, cream), (50, 1, ivory), (48, 4, stone)]
        ):
            if not j:
                z = 34
            box(0, 0, z, w, 28 + w - 48, h, c)
            z += h
        fascia(0, 0, 46, 46, 28, 1.68, grey, 22)


def skyline(id):
    if id == "needle":
        cyl(0, 0, 0, 4, 152, grey)
        for j in range(3):
            t = tau * j / 3
            for s in [-1, 1]:
                p = [
                    (r * cos(t) - s * w * sin(t), r * sin(t) + s * w * cos(t), z)
                    for r, w, z in [(17, 2, -3), (5, 1.38, 87), (18, 3.71, 148)]
                ]
                for a, b in zip(p, p[1:]):
                    rod(a, b, 1.72, ivory)
        for z, r, t, h, c in [
            (139, 9, 21, 5, cream),
            (144, 21, 22, 6, blue),
            (150, 22, 23, 2, ivory),
            (152, 23, 16, 4, glass),
            (156, 21, 13, 3, 0xE6792E),
            (159, 13, 3, 4, 0xF99A40),
            (163, 2, 0.35, 21, cream),
        ]:
            cyl(0, 0, z, r, h, c, t, 48)
    elif id == "taipei":
        box(0, 0, -5, 78, 78, 94, glass, k=0.73)
        for i in range(8):
            z = 89 + i * 37
            box(0, 0, z, 52, 52, 37, 0x257270, k=1.18)
            for k in range(8):
                box(0, 0, z + k * 4.59, 53 + k * 1.24, 53 + k * 1.24, 0.65, 0x619695)
            box(0, 0, z + 36, 64, 64, 1.6, silver)
            for j in range(4):
                a = j * tau / 4
                globe(30 * cos(a), 30 * sin(a), z + 32, 3.2, 0x9FBCA2)
                rod((26 * cos(a), 26 * sin(a), z), (32 * cos(a), 32 * sin(a), z + 38), 1.58, 0xB8D6B0)
        for j in range(4):
            box(0, 0, 385 + j * 16, 38 - j * 8, 38 - j * 8, 16, glass, k=1.08)
        cyl(0, 0, 449, 4, 59, green, 0.68)
    elif id == "petronas":
        for x in [-43, 43]:
            for z, r, h in [
                (0, 33, 147),
                (147, 30, 91),
                (238, 26, 75),
                (313, 21, 47),
                (360, 16, 25),
                (385, 10, 16),
            ]:
                for a in [0, pi / 4]:
                    box(x, 0, z, r * 1.6, r * 1.6, h, blue, a)
                    for i in range(int(h / 4)):
                        box(x, 0, z + i * 4, r * 1.65, r * 1.65, 1.45, silver, a)
                for j in range(8):
                    a = tau * j / 8 + pi / 8
                    cyl(x + r * 0.78 * cos(a), r * 0.78 * sin(a), z, r * 0.22, h, 0x99ABB4, n=10)
            cyl(x, 0, 401, 7, 19, silver, 2)
            cyl(x, 0, 420, 2, 32, cream, 0.44)
            rod((x, 0, 120), (0, 0, 172), 1.7, cream)
        box(0, 0, 168, 66, 9, 10, glass)
        for z in [168, 173, 178]:
            box(0, 0, z, 66, 10, 1.4, silver)
    elif id == "shard":
        box(0, 0, -6, 52, 50, 286, blue, k=0.17)
        for j in range(8):
            a = tau * j / 8
            h = [310, 299, 303, 294, 307, 285, 306, 298][j]

            def fin(z, d):
                u = z / h
                r = 34 - 29 * u
                w = 29 - 24 * u
                return rect((r + d) * cos(a), (r + d) * sin(a), z, 1.41, w, a)

            loft([fin(0, 0), fin(h, 0)], [0x80B7C7, blue, 0x49889C, silver][j % 4])
            for k in range(1, 66):
                loft([fin(k * 4, 0.29), fin(k * 4 + 0.57, 0.29)], silver)
    elif id == "sky":

        def web(z, j):
            a = tau * j / 24
            f = min(1, z / 322)
            r = 13 + max(0, 1 - f) ** 2 * 28 / (2 * cos((j % 8 - 4) * tau / 24))
            return (r * cos(a), r * sin(a), z)

        cyl(0, 0, -4, 10, 471, blue)
        for j in range(24):
            for z in range(0, 450, 15):
                rod(web(z, j), web(z + 15, j), 0.75, ivory)
                rod(web(z, j), web(z + 15, j + (-1 if z % 2 else 1)), 0.4, silver, 5)
        for z in [333, 440]:
            cyl(0, 0, z, 12, 16, glass, 21 if z == 333 else 17, 36)
            for i in [0, 5, 10, 15]:
                cyl(0, 0, z + i, 13 + i * (0.61 if z == 333 else 0.36), 1.34, cream, n=32)
        cyl(0, 0, 454, 12, 45, silver, 6)
        for j in range(5):
            cyl(0, 0, 499 + 27 * j, 5.6 - j, 27, ivory, 4.6 - j)
    elif id == "shanghaitower":

        def skin(z, f):
            u = z / 632
            return [
                (
                    (51 - 26 * u) * (1 + 0.072 * cos(3 * t)) * cos(t + u * 2.09) * f,
                    (51 - 26 * u) * (1 + 0.072 * cos(3 * t)) * sin(t + u * 2.09) * f,
                    z,
                )
                for t in [tau * j / 36 for j in range(36)]
            ]

        loft([skin(i * 8, 1) for i in range(80)], 0x568297)
        for z in range(0, 632, 5):
            loft([skin(z, 1.013), skin(z + (1.2 if z % 70 else 3), 1.013)], silver, False)
        for j in [0, 12, 24]:
            for z in range(0, 624, 16):
                rod(skin(z, 1.012)[j], skin(z + 16, 1.012)[j], 0.82, silver)
    else:
        raise ValueError(id)


import struct, sys

sys.path.insert(0, str(Path("pipeline/atelier").resolve()))
from monuments import carve
from cities import make as city

photos = json.loads(Path("data/raw/atelier/measured.json").read_text(encoding="utf8"))


def wash(color, photo):
    rgb = color.to_bytes(3, "big")
    ref = photo.get("roof") if rgb[0] > rgb[1] * 1.24 else photo.get("wall")
    if not ref:
        return color
    ratio = sum(rgb) / max(1, sum(ref))
    return int.from_bytes(
        bytes(round(max(0, min(255, 0.81 * c + 0.19 * (v * ratio)))) for c, v in zip(rgb, ref)), "big"
    )


out = Path("assets/editions")
meta = {}
bpy.context.preferences.filepaths.save_version = 0
for i, (uid, id, title, en, *_) in enumerate(
    json.loads(Path("src/engine/pieces.json").read_text(encoding="utf-8-sig"))
):
    V = []
    F = []
    C = []
    photo = photos.get(id) or photos.get(str(uid))
    if id in ('londoneye','peiglass','transam','sail','wright','swfc','cayan','mumbaigate'):
        city(id,globals())
    elif i >= 27:
        carve(id, globals(), photo)
    else:
        details(id)
    if photo:
        toned = {k: wash(k, photo) for k in set(C)}
        C = [toned[c] for c in C]
    mesh = bpy.data.meshes.new(id)
    mesh.from_pydata(V, [], F)
    colors = {paint(c): j for j, c in enumerate(sorted(set(C)))}
    for c in colors:
        mesh.materials.append(palette[c])
    mesh.polygons.foreach_set("material_index", np.array([colors[c] for c in C], dtype=np.int32))
    assert not mesh.validate(), id
    mesh.calc_loop_triangles()
    stream = bytearray()
    for tri in mesh.loop_triangles:
        if tri.area < 0.000001:
            continue
        points = []
        for idx in tri.vertices:
            x, y, z = mesh.vertices[idx].co
            points.append((round(x * 32), round(z * 32), round(-y * 32)))
        if len(set(points)) < 3:
            continue
        for point in points:
            stream += struct.pack("<hhh", *point)
        stream += C[tri.polygon_index].to_bytes(3, "big")
    obj = bpy.data.objects.new(title + " / " + en, mesh)
    scene.collection.objects.link(obj)
    obj.location = (i % 6 * 310, i // 6 * 300, 0)
    obj["model_id"] = id
    if photo:
        obj["source"] = photo["url"]
    buf = gzip.compress(bytes(stream), compresslevel=7, mtime=0)
    (out / (id + ".tri.gz")).write_bytes(buf)
    meta[id] = {
        "uid": uid,
        "triangles": len(stream) // 21,
        "bytes": len(buf),
        "height": round(max(v[2] for v in V), 2),
    }
    print(id, meta[id])
(out / "sculptures.json").write_text(json.dumps(meta, indent=2))
bpy.ops.wm.save_as_mainfile(
    filepath=str(Path("models/landmark-collection.blend").resolve()), compress=True
)
