"""Site-specific structural studies. Dimensions in metres, details interpreted for the painted miniature."""

from core import *


class Frame:
    def __init__(self, m, x, z, ang, base=None):
        self.m = m
        self.x = x
        self.z = z
        self.a = ang
        self.y = m.ground(x, z) if base is None else base

    def at(self, x, z):
        return self.x + x * cos(self.a) - z * sin(self.a), self.z + z * cos(self.a) + x * sin(self.a)

    def pt(self, x, z, y):
        return (*self.at(x, z), self.y + y)

    def b(self, x, z, y, w, d, h, c, t=1, a=0):
        self.m.box(*self.pt(x, z, y), w, d, h, c, self.a + a, taper=t)

    def r(self, x, z, y, w, h, c, t=None, n=12):
        self.m.drum(*self.pt(x, z, y), w, h, c, t, n, a=self.a + pi / n)

    def girder(self, x, z, h, u, v, y, w, c):
        a = np.array(self.pt(x, z, h))
        b = np.array(self.pt(u, v, y))
        unit = (b - a) / np.linalg.norm(b - a)
        p = np.cross(unit, [0, 0, 1] if abs(unit[2]) < 0.99 else [1, 0, 0])
        p = p / np.linalg.norm(p) * w * 0.5
        q = np.cross(unit, p)
        self.m.shell([[o + p, o + q, o - p, o - q] for o in [a, b]], c)

    def gable(self, x, z, y, w, d, h, c):
        self.m.shell(
            [
                [self.pt(x - w * 0.5, k, y), self.pt(x + w * 0.5, k, y), self.pt(x, k, y + h)]
                for k in [z - d * 0.5, z + d * 0.5]
            ],
            c,
        )

    def dome(self, x, z, y, w, h, c):
        rings = [(0, 0.92), (0.21, 1.0), (0.47, 0.93), (0.73, 0.65), (0.94, 0.22), (1.0, 0.045)]
        self.m.shell(
            [
                [
                    self.pt(x + cos(i * pi / 12) * r * w, z + sin(i * pi / 12) * r * w, y + t * h)
                    for i in range(24)
                ]
                for t, r in rings
            ],
            c,
        )

    def eye(self, r, d, h, a, e=64):
        self.m.bounds(self.x, self.z, r)
        self.m.focus(self.x, self.z, d, h, a, e)
        self.m.meta.update(type="carved")


def gard(m):
    # Deck alignment measured in IGN MNS along the Gardon. Pier positions stylised for small scale.
    p = Frame(m, -6.24, -3.11, 0.607, 18.85)
    p.eye(145, 246, 19, -34, 72)
    b = p.b
    for level, (spans, y, top, depth, width) in enumerate(
        [
            ([19, 24, 19, 19, 19, 16], -3, 21.7, 6.3, 4.5),
            ([19] * 4 + [24] + [19] * 5 + [16], 21.7, 41.5, 4.55, 3.6),
            ([5.5] * 35, 41.5, 48.0, 3.25, 2.26),
        ]
    ):
        x = [-52.4, -115.7, -135.8][level]
        for i, span in enumerate(spans):
            r = span * 0.5
            cx = x + r
            spring = top - r - (2.33 if level < 2 else 1.17)
            b(x - width * 0.5, 0, y, width, depth, spring - y, 2)
            if i == len(spans) - 1:
                b(x + span + width * 0.5, 0, y, width, depth, spring - y, 2)
            b(x - width * 0.5, 0, spring - 0.37, width + 0.54, depth + 0.59, 0.52, 1)
            b(x - width * 0.5, 0, spring, width, depth, top - spring, 2)
            if i == len(spans) - 1:
                b(x + span + width * 0.5, 0, spring, width, depth, top - spring, 2)
            n = 23 if not level else 19 if level == 1 else 11
            for j in range(n):
                walls = []
                ring = []
                for k in (j, j + 1):
                    t = k * pi / n
                    a = cx + r * cos(t)
                    h = spring + r * sin(t)
                    walls.append(
                        [
                            p.pt(a, z, hh)
                            for hh, z in [
                                (h, -depth / 2),
                                (h, depth / 2),
                                (top, depth / 2),
                                (top, -depth / 2),
                            ]
                        ]
                    )
                    ring.append(
                        [
                            p.pt(cx + rr * cos(t), z * (depth / 2 + 0.22), spring + rr * sin(t))
                            for rr, z in [
                                (r, -1),
                                (r, 1),
                                (r + (1.32 if level < 2 else 0.69), 1),
                                (r + (1.32 if level < 2 else 0.69), -1),
                            ]
                        ]
                    )
                m.shell(walls, 2)
                m.shell(ring, 0 if j == n // 2 else [28, 1, 2, 1, 1, 28, 2][(j + i) % 7])
            if level < 2:
                for y1 in np.arange(y + 0.8, spring, 0.96):
                    b(x - width * 0.5, 0, y1, width + 0.09, depth + 0.12, 0.09, 3)
                for side in (-1, 1):
                    for off in (-1, 1):
                        b(x - width * 0.5 + off, side * depth * 0.51, spring - 1.14, 0.64, 0.9, 0.58, 28)
            if not level:
                b(x - width * 0.5, -3.9, y, width + 0.1, 5.4, 21.5 - y, 2)
                b(x - width * 0.5, -6.55, y, 3.3, 3.3, 13.7, 1, 0.6, pi / 4)
            x += width + span
        a = [-52.4, -115.7, -135.8][level] - width
        b((a + x) / 2, 0, top - 0.29, x - a + 0.06, depth + 0.46, 0.52, 1)
        if level == 0:
            b((a + x) / 2, -4.64, top - 1.75, x - a + 6, 4.55, 1.94, 2)
            b((a + x) / 2, -6.65, top, x - a + 6, 0.48, 1.0, 0)
    for side in [-1, 1]:
        b(0, side * 1.32, 48, 274, 0.5, 1, 1)
    for j in range(57):
        b(j * 4.8 - 134, 0, 48.82, 4.76, 3.71, 0.26, [28, 1, 2][j % 3])


def maison(m):
    p = Frame(m, -4.8, 4.73, -0.226)
    p.eye(20, 44, 7.8, 151, 70)
    b = p.b
    r = p.r
    for y, w, d, h, c in [
        (-0.6, 14.6, 27.3, 1, 4),
        (0.35, 14.25, 27.1, 0.34, 0),
        (0.69, 13.77, 26.8, 1.93, 1),
        (2.59, 14.32, 27.2, 0.3, 5),
        (2.87, 14.6, 27.38, 0.35, 0),
    ]:
        b(0, 0.4, y, w, d, h, c)
    for j in range(15):
        b(0, -16.8 + 0.264 * j, -0.37, 11.49, 0.31, 0.58 + 0.212 * j, 5 if j % 2 else 43)
    for s in (-1, 1):
        b(s * 6.13, -14.88, -0.4, 1.12, 4.44, 3.63, 1)
        b(s * 6.13, -14.88, 3.21, 1.31, 4.54, 0.25, 0)
    b(0, 4.3, 3.18, 11.64, 17.11, 9.06, 1)
    for j in range(10):
        b(0, 4.3, 3.6 + j * 0.84, 11.69, 17.16, 0.053, 2)
    b(0, -4.37, 3.18, 3.45, 0.35, 6.27, 8)
    for j in range(8):
        b((j - 3.5) * 0.38, -4.57, 3.26, 0.34, 0.18, 5.96, 26)
    for s in (-1, 1):
        b(s * 1.88, -4.48, 3.21, 0.34, 0.63, 6.47, 0)
    b(0, -4.55, 9.49, 4.44, 0.97, 0.39, 0)
    cols = (
        [((j - 2.5) * 2.38, z) for z in (-12.1, 12.92) for j in range(6)]
        + [(x, -12.1 + j * 2.78) for j in range(1, 9) for x in (-5.95, 5.95)]
        + [(0, 12.92)]
    )
    for x, z in cols[:-1]:
        b(x, z, 3.18, 1.51, 1.51, 0.23, 5)
        for y, w, h, c, t in [
            (3.4, 0.73, 0.18, 0, 0.76),
            (3.57, 0.68, 0.32, 1, 0.56),
            (3.86, 0.56, 6.68, 43, 0.46),
            (10.5, 0.52, 0.18, 1, 0.46),
            (10.66, 0.52, 0.83, 0, 0.72),
            (11.47, 0.72, 0.18, 5, 0.79),
        ]:
            r(x, z, y, w, h, c, t, 16)
        for j in range(14):
            a = j * pi / 7
            p.girder(
                x + 0.548 * cos(a),
                z + 0.548 * sin(a),
                3.91,
                x + 0.454 * cos(a),
                z + 0.454 * sin(a),
                10.45,
                0.081,
                0,
            )
            if j % 2 == 0:
                r(x + 0.49 * cos(a), z + 0.49 * sin(a), 10.71, 0.132, 0.54, 1, 0.224, 5)
        b(x, z, 11.65, 1.65, 1.65, 0.29, 0)
    for y, h, w, c in [
        (11.91, 0.68, 13.2, 1),
        (12.59, 0.21, 13.7, 0),
        (12.8, 0.86, 13.49, 2),
        (13.66, 0.28, 14.04, 0),
        (14.12, 0.24, 14.84, 5),
        (14.35, 0.23, 15.17, 0),
    ]:
        b(0, 0.4, y, w, 12.94 + w, h, c)
    for i in range(56):
        for s in (-1, 1):
            b(7 * s, -13.37 + i * 0.5, 13.87, 0.59, 0.27, 0.36, 0)
            if i < 29:
                b(-7 + i * 0.5, 0.4 + 13.55 * s, 13.87, 0.26, 0.66, 0.36, 0)
            b(6.79 * s, -12.7 + 0.475 * i, 13.02, 0.23, 0.19, 0.35, 43, 1, 0.65)
    p.gable(0, 0.4, 14.56, 15.2, 27.95, 2.63, 22)
    for s in (-1, 1):
        p.gable(0, 0.4 + 13.94 * s, 14.53, 15.24, 0.32, 2.65, 1)
        for d in (-1, 1):
            for off in (0, 0.24):
                p.girder(d * 7.66, 0.4 + s * 14.24, 14.52 + off, 0, 0.4 + s * 14.24, 17.17 + off, 0.38, 0)
        for j in range(48):
            p.girder(7.58 * s, -13.35 + j * 0.59, 14.61, 0, -13.35 + j * 0.59, 17.26, 0.137, 13)
    b(0, 0.4, 17.17, 0.31, 28.64, 0.25, 22)


def cologne(m):
    p = Frame(m, 51, -22, -0.039)
    p.eye(79, 258, 63, -65, 70)
    b = p.b
    r = p.r

    def pin(x, z, y, w, h):
        r(x, z, y, w, h * 0.21, 7, w * 0.84, 8)
        r(x, z, y + h * 0.21, w * 0.94, h * 0.77, 16, 0, 8)
        r(x, z, y + h * 0.97, w * 0.31, h * 0.04, 45, 0.03, 6)

    b(16, 0, -3, 128, 45, 29, 6)
    b(12, 0, 25, 119, 23, 21, 4)
    b(18, 0, 0, 35, 84, 42, 6)
    p.gable(18, 0, 42, 25, 85, 19, 16)
    for d in (-1, 1):
        p.gable(18, 42.3 * d, 42, 25, 0.88, 19, 6)
        for i in range(10):
            x = -29 + i * 10.1
            b(x, 20 * d, 17, 8, 7, 11, 17)
            b(x, 11.52 * d, 28, 6, 0.61, 14, 9)
            for j in range(3):
                b(x + 2 * j - 2, 11.93 * d, 28, 0.36, 0.6, 14, 5)
            b(x, 22 * d, -0.5, 2.38, 6, 31, 4)
            pin(x, 22 * d, 30, 1.48, 8)
            for y in (29, 36):
                p.girder(x, 23 * d, y - 6, x, 11 * d, y + 3, 2.69, 5)
            pin(x, 11 * d, 43, 1.06, 6)
        for j in range(6):
            x = 5 + j * 5.1
            b(x, 42.11 * d, 11, 3.2, 0.43, 27, 9)
            b(x, 42.45 * d, 12, 0.32, 0.45, 25, 2)
            pin(x, 42.44 * d, 42, 1.21, 5)
    for d in (-1, 1):
        p.girder(-38, 0, 62, 76, 0, 62, 0.72, 45)
    for z in np.linspace(-10, 10, 21):
        b(16, z, 45, 122, 1.17, 17 - 1.46 * abs(z), 16)
    for i in range(25):
        for d in (-1, 1):
            p.girder(-38 + i * 4.68, 0, 62.42, -38 + i * 4.68, d * 11, 45.44, 1.0, 18)
    pin(18, 0, 55, 4.53, 50)
    r(73, 0, 0, 17, 43, 6, n=12)
    r(73, 0, 43, 17, 18, 16, 1, 12)
    for j in range(9):
        x = 73 + 17 * sin(pi * j / 8)
        z = 17 * cos(pi * j / 8)
        b(x, z, 6, 2.14, 2.44, 36, 4)
        pin(x, z, 42, 1.41, 8.55)
    b(-47, 0, 0, 22, 36, 47, 6)
    for d in (-1, 1):
        x = -47
        z = d * 17
        b(x, z, -2, 23, 23, 73, 7)
        for y in (22, 46, 69):
            b(x, z, y, 24.34, 24.34, 1.7, 4)
            for face in range(4):
                a = face * pi * 0.5
                for off in [-6, -2, 2, 6]:
                    u = x + 11.66 * cos(a) - off * sin(a)
                    v = z + 11.66 * sin(a) + off * cos(a)
                    b(u, v, y - 18, 2.81, 0.77, 16, 9, a=a + pi / 2)
                    b(u + 0.22 * cos(a), v + 0.22 * sin(a), y - 18, 0.38, 1.0, 16, 5, a=a + pi / 2)
                    pin(u, v, y - 2, 1.27, 3.9)
        for s in (-1, 1):
            for t in (-1, 1):
                b(x + s * 10.4, z + t * 10.4, -1, 4.37, 4.37, 74, 6, 0.52)
                pin(x + s * 10.4, z + t * 10.4, 73, 2.36, 19)
                for off in [-3, 3]:
                    pin(x + s * 10.4 + off, z + t * 10.4, 69, 1.44, 11)
        r(x, z, 70, 11.7, 24, 9, 10, 8)
        r(x, z, 94, 10, 61.5, 16, 0.39, 8)
        for j in range(8):
            a = (j + 0.5) * pi / 4
            u = x + 11.87 * cos(a)
            v = z + 11.87 * sin(a)
            p.girder(u, v, 69, x + 10.36 * cos(a), z + 10.36 * sin(a), 94, 2.31, 4)
            p.girder(x + 10.36 * cos(a), z + 10.36 * sin(a), 94, x, z, 156, 1.39, 6)
            pin(u, v, 87, 1.06, 9)
        for j in range(17):
            r(x, z, 92 + 3.53 * j, 10.84 - 0.594 * j, 0.54, 7, n=8)
        r(x, z, 154.8, 0.58, 2.59, 45, 0.21, 8)
    for z in (-17, 0, 17):
        for j in range(5):
            b(-59 - j * 0.16, z, 0, 0.5, 11 - j * 1.44, 16 - j * 1.1, 8 if j == 4 else [4, 7][j % 2])
            for d in (-1, 1):
                p.girder(
                    -59 - j * 0.16,
                    z + d * (5.5 - j * 0.72),
                    16 - j * 1.1,
                    -59 - j * 0.16,
                    z,
                    24 - j * 1.6,
                    1.55,
                    4,
                )


def tomb(m):
    p = Frame(m, 8.36, 4.66, -0.006)
    p.eye(71, 154, 17, 19, 63)
    b = p.b
    r = p.r
    b(0, 0, -2, 94, 94, 8, 20)
    b(0, 0, 6, 95, 95, 0.76, 0)
    for j in range(4):
        p.a = j * pi / 2 - 0.006
        for i in range(-8, 9):
            b(i * 5.33, 47, 0.14, 3.71, 0.34, 4.24, 8)
            b(i * 5.33, 47.19, 4.28, 2.84, 0.4, 0.92, 8, 0.21)
        b(0, 15, 6.76, 32, 22, 19, 21)
        b(0, 26, 6.76, 15, 3, 22.8, 20)
        b(0, 27.5, 6.76, 11.3, 0.36, 15.01, 8)
        b(0, 27.5, 21.75, 11.3, 0.36, 5.01, 8, 0.09)
        for d in (-1, 1):
            b(d * 7, 27.62, 6.76, 0.7, 0.63, 22.77, 0)
            p.girder(d * 5.89, 27.78, 21.74, 0, 27.78, 26.9, 0.99, 0)
            b(d * 11.72, 26.1, 6.76, 8.1, 0.5, 18.97, 1)
            for h in (7, 16):
                b(d * 11.72, 26.42, h, 7.48, 0.3, 8.35, 21)
                b(d * 11.72, 26.65, h, 4.3, 0.32, 6.41, 9)
                b(d * 11.72, 26.65, h + 6.4, 4.3, 0.32, 1.43, 9, 0.17)
                b(d * 11.72, 26.89, h + 4, 0.35, 0.25, 3.22, 1)
        b(0, 26, 29.47, 15.41, 3.44, 0.64, 0)
        b(0, 22.8, 25.47, 32.88, 7, 0.65, 0)
        r(16, 16, 6.76, 10.71, 19.1, 20, n=8)
        r(16, 16, 25.69, 10.94, 0.68, 0, n=8)
        for i in range(8):
            r(16 + 3.27 * cos(i * pi / 4), 16 + 3.27 * sin(i * pi / 4), 26.25, 0.34, 4.34, 0, n=8)
        r(16, 16, 30.44, 4.96, 0.75, 1, n=8)
        p.dome(16, 16, 31, 4.18, 4.12, 30)
        r(16, 16, 35.07, 0.51, 2.75, 14, 0.04)
    r(0, 0, 20, 14, 10, 21, n=24)
    r(0, 0, 29.91, 13.72, 2.1, 0, n=24)
    p.dome(0, 0, 32, 13.88, 13.19, 31)
    r(0, 0, 45.08, 1.73, 1.5, 15, 0.48)
    r(0, 0, 46.5, 0.39, 3.37, 14, 0.07)


def pagoda(m):
    p = Frame(m, -10.01, 27.84, -0.15)
    p.eye(11, 59, 12, 27, 64)
    b = p.b
    r = p.r
    b(0, 0, -0.7, 15.4, 15.4, 1.55, 4, 0.91)
    for j in range(6):
        t = [1, 1.04, 0.91, 0.79, 0.689, 0.6][j]
        y = [0.85, 3.7, 8.74, 13.4, 17.38, 20.93][j]
        h = [2.2, 3.3, 3.1, 2.6, 2.14, 2.02][j]
        w = t * 8.71
        b(0, 0, y, w, w, h, 0)
        for d in (-1, 1):
            for i in range(5):
                for a in (0, pi / 2):
                    u = (i - 2) * w / 4
                    v = d * w * 0.51
                    u, v = u * cos(a) - v * sin(a), v * cos(a) + u * sin(a)
                    r(u, v, y, 0.241, h, 20, n=8)
                    b(u, v, y + h - 0.45, 0.56, 0.6, 0.32, 26)
                    b(u, v, y + h - 0.21, 0.97, 0.97, 0.28, 21)
            for a in (0, pi / 2):
                b(
                    -sin(a) * d * w * 0.51,
                    cos(a) * d * w * 0.51,
                    y + h * 0.69,
                    w + 0.66,
                    0.47,
                    0.22,
                    20,
                    a=a,
                )

        def row(k, rise):
            return [
                p.pt(u * w * k, v * w * k, y + h + rise + 0.55 * t * abs(v * u) ** 4)
                for a in range(4)
                for i in range(12)
                for u, v in [
                    (
                        (i / 6 - 1) * cos(a * pi / 2) - sin(a * pi / 2),
                        cos(a * pi / 2) + (i / 6 - 1) * sin(a * pi / 2),
                    )
                ]
            ]

        m.shell([row(0.87, -0.19), row(0.88, 0)], 26)
        m.shell([row(0.88, 0), row(0.66, 0.27 * t), row(0.28, t * 1.65)], 16)
        for a, bp in zip(row(0.88, 0.03)[::2], row(0.29, t * 1.66)[::2]):
            m.face([a, (a[0] + 0.08, a[1] + 0.09, a[2]), bp], 18)
        for d in (-1, 1):
            for e in (-1, 1):
                r(w * 0.85 * d, w * 0.85 * e, y + h + 0.37 * t, 0.17, 0.48, 14, 0.09, 6)
    r(0, 0, 23, 0.19, 9.57, 7, 0.084)
    for i in range(9):
        r(0, 0, 25.24 + i * 0.61, 0.92 - i * 0.047, 0.21, 10, 0.73 - 0.05 * i)
    r(0, 0, 31, 0.45, 1, 14, 0.06)


def tikal(m):
    x = (-89.6226 - m.r["x"]) * 111195 * cos(m.r["y"] * pi / 180)
    z = (m.r["y"] - 17.222) * 111195
    p = Frame(m, x, z, pi * 0.5)
    p.eye(39, 88, 18, -62, 63)
    b = p.b
    for j in range(9):
        w = 43 - j * 3.38
        h = 3.61
        b(0, 0, j * h - 2, w, w * 0.93, h + 2, [4, 5, 24][j % 3], 0.9)
        b(0, 0, j * h + 3.05, w * 0.965, w * 0.91, 0.52, 5)
    for j in range(85):
        b(0, 23.8 - j * 0.222, j * 0.383 - 0.48, 6, 0.46, 0.91, 4 if j % 2 else 5)
    for d in (-1, 1):
        p.girder(d * 3.31, 24, 0, d * 3.31, 5, 32.63, 1.43, 24)
    b(0, 0, 32.42, 12.58, 10, 7.88, 5)
    b(0, 5, 32.47, 2.8, 0.44, 5.1, 8)
    for i in range(4):
        b(0, 0, 38.28 + i * 0.53, 13.3 - i * 0.37, 11.25 - i * 0.36, 0.47, [6, 5][i % 2])
    b(0, -2, 40.3, 10.7, 4.35, 7.3, 4, 0.74)
    for i in range(-3, 4):
        b(i * 1.16, 0.19, 41.24, 0.69, 0.54, 4.7 - abs(i) * 0.71, 6)


custom = {344: gard, 1569: maison, 292: cologne, 232: tomb, 660: pagoda, 64: tikal}


def chartres(m):
    # The measured belfry centres anchor the angle, span and orientation of the nave.
    p = Frame(m, 4.76, 8.53, -0.802)
    p.eye(66, 212, 44, -28, 68)
    p.m.meta["skip"] = [
        i
        for i, (a, b, j) in enumerate(m.groups)
        if -14 < (a - p.x) * cos(p.a) + (b - p.z) * sin(p.a) < 126
        and abs((b - p.z) * cos(p.a) - (a - p.x) * sin(p.a)) < 34
    ]
    m.focus(*p.at(36, 0), 218, 46, -24, 66)
    b = p.b
    r = p.r
    b(58, 0, -6, 115, 34, 26, 4)
    b(57, 0, 19, 109, 17, 18, 5)
    b(61, 0, -2, 26, 64, 39, 4)
    p.gable(61, 0, 37, 25, 66, 15, 17)
    for d in (-1, 1):
        for j in range(12):
            x = 10 + 8.37 * j
            b(x, 16 * d, 18, 8.1, 4, 4, 17)
            b(x, 8.54 * d, 22, 5.7, 1.2, 11, 9)
            for t in (-1, 0, 1):
                b(x + 1.7 * t, 9.21 * d, 22, 0.39, 0.37, 11, 1)
            b(x, 17 * d, -3, 2.4, 5.4, 26, 5)
            p.girder(x, d * 18, 22, x, d * 8, 34, 2.6, 4)
            p.girder(x, d * 18, 17, x, d * 8, 29, 1.8, 5)
            r(x, 18 * d, 23, 1.3, 4, 17, 0.04, 6)
        p.girder(9, 0, 52, 109, 0, 52, 1, 3)
        for j in range(33):
            p.girder(10 + j * 3, 0, 52.6, 10 + j * 3, d * 9, 37, 0.8, 18)
        for j in range(3):
            b(61 + (j - 1) * 7, 32 * d, 0, 5.3, 0.65, 13, 8)
            for k in (-1, 1):
                p.girder(61 + (j - 1) * 7 + 2.65 * k, 33 * d, 13, 61 + (j - 1) * 7, 33 * d, 18, 1.6, 0)
    for j in range(-10, 11):
        b(58, j * 0.88, 37, 104, 0.94, 15.21 - 1.45 * abs(j), 17)
    r(108, 0, -4, 17, 25, 4, n=12)
    r(108, 0, 21, 17, 9, 17, 8, 12)
    r(108, 0, 25, 9, 12, 5, n=12)
    r(108, 0, 37, 10, 15, 17, 0.3, 12)
    b(1, 0, -4, 11, 34, 43, 4)
    for d in (-1, 1):
        z = d * 15.7
        b(0, z, -4, 14, 14, 46, 4)
        for y in (19, 31, 41):
            b(0, z, y, 15, 15, 1, 1)
            for off in (-4, 0, 4):
                b(-7.15, z + off, y - 7, 0.37, 2.42, 7, 9)
        for dx in (-1, 1):
            for dz in (-1, 1):
                b(6.74 * dx, z + dz * 6.74, -2, 2.3, 2.3, 46, 5, 0.72)
                r(6.74 * dx, z + dz * 6.74, 44, 1.34, 9, 16, 0.04, 6)
        r(0, z, 42, 7.51, 20, 7, 6.89, 8)
        for j in range(8):
            a = (j + 0.5) * pi / 4
            p.girder(7 * cos(a), z + 7 * sin(a), 42, 6.75 * cos(a), z + 6.75 * sin(a), 63, 1.72, 1)
        if d < 0:
            for j in range(3):
                y = 62 + j * 8
                r(0, z, y, 7.44 - j, 7.93, 6, 6.43 - j, 8)
                r(0, z, y, 8 - j, 0.81, 0, n=8)
                for k in range(8):
                    x = (7 - j) * cos(k * pi / 4)
                    v = z + (7 - j) * sin(k * pi / 4)
                    r(x, v, y, 1.13, 4.4, 1, n=6)
                    r(x, v, y + 4.4, 1.39, 6.65, 4, 0.04, 6)
            r(0, z, 86, 4.94, 27, 7, 0.05, 8)
        else:
            r(0, z, 62, 7.36, 41, 17, 0.12, 8)
    for i in (-1, 0, 1):
        b(-4.62, i * 5.52, 0, 2.41, 4.93, 11, 9)
        for d in (-1, 1):
            p.girder(-6, i * 5.52 + d * 2.44, 11, -6, i * 5.52, 16, 1.88, 1)
    for j in range(18):
        t = j * pi / 9
        u = t + pi / 9
        m.face(
            [
                p.pt(-4.89, 0, 28),
                p.pt(-4.89, 6 * cos(t), 28 + 6 * sin(t)),
                p.pt(-4.89, 6 * cos(u), 28 + 6 * sin(u)),
            ],
            10,
        )
        p.girder(-5.38, 0, 28, -5.38, 6 * cos(t), 28 + 6 * sin(t), 0.48, 0)
        p.girder(-5.38, 6 * cos(t), 28 + 6 * sin(t), -5.38, 6 * cos(u), 28 + 6 * sin(u), 1.25, 0)


def segovia(m):
    p = Frame(m, -3, 3, -0.379)
    p.eye(9, 122, 13, 26, 65)
    for row, (bottom, top, width, depth) in enumerate(
        [(-15, 20.52, 2.52, 3.22), (20.52, 27.69, 1.89, 1.78)]
    ):
        r = (7.42 - width) / 2
        h = top - r - 1.08
        for i in range(-12, 13):
            x = i * 7.42
            p.b(x, 0, bottom, width, depth, top - bottom, 24 if i % 3 else 6, 1 if row else 0.91)
            p.b(x, 0, h - 0.24, width + 0.31, depth + 0.35, 0.25, 5)
            for y in np.arange(max(bottom, m.ground(*p.at(x, 0)) - p.y), h, 0.76):
                p.b(x, 0, y, width + 0.044, depth + 0.04, 0.047, 7)
            if i == 12:
                continue
            x += 3.71
            for k in range(15):
                cross = []
                for t in [k * pi / 15, (k + 1) * pi / 15]:
                    u = x + r * cos(t)
                    v = h + r * sin(t)
                    cross.append(
                        [p.pt(u, a * depth * 0.5, y) for a, y in [(-1, v), (1, v), (1, top), (-1, top)]]
                    )
                m.shell(cross, [5, 6, 4, 24, 24][(k + i) % 5])
        p.b(0, 0, top - 0.09, 180.55, depth + 0.2, 0.35, 5)
    p.b(0, 0, 27.91, 181, 1.87, 0.73, 6)
    for d in (-1, 1):
        p.b(0, d * 0.79, 28.49, 181, 0.33, 0.41, 1)


custom.update({81: chartres, 311: segovia})
