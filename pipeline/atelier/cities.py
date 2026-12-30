"""Additional world landmarks in the miniature's local east/north/up frame."""

from math import pi, cos, sin, sqrt


def make(id, g):
    box, cyl, loft, rod, rect, ring, globe = [
        g[n] for n in ("box", "cyl", "loft", "rod", "rect", "ring", "globe")
    ]
    ivory, cream, stone, slate, shade, gold, teal, chalk, glass, ink = (
        0xF6EDD3,
        0xE2C899,
        0xB79971,
        0x475560,
        0x50453C,
        0xE6A541,
        0x358983,
        0xE0E8DF,
        0x5398A3,
        0x26475A,
    )
    if id == "londoneye":

        def at(t, r, y=0):
            return (sin(t) * r, y, 72 + cos(t) * r)

        box(0, 6, -2, 50, 31, 4, stone)
        for s in [-1, 1]:
            box(17 * s, 12, 0, 11, 13, 6, cream)
            rod((17 * s, 12, 3), (0, 7, 72), 2.34, ivory, 12, 1.48)
            rod((0, 9, 72), (21 * s, 34, 0), 0.39, slate)
        rod((0, -4, 72), (0, 11, 72), 3.18, chalk, 20)
        for j in range(96):
            t = j * pi / 48
            u = t + pi / 48
            for y in [-1.72, 1.72]:
                rod(at(t, 60, y), at(u, 60, y), 0.39, ivory)
                rod(at(t, 60, y), at(u, 57), 0.22, chalk)
                rod(at(t, 57), at(t, 60, y), 0.19, ivory)
            rod(at(t, 57), at(u, 57), 0.31, ivory)
            if j % 2 == 0:
                rod(at(t, 57), at(t, 2.96, (-1 if j % 4 else 1) * 2.87), 0.122, chalk, 5)
            if j % 3 == 0:
                x, y, z = at(t, 61)
                globe(x, y, z, 3.04, glass if j else 0xC54928, 0.69, 0.76, 12)
                cyl(x, y, z - 1.8, 2.51, 0.35, slate, n=12, aspect=0.76)
                cyl(x, y, z + 1.49, 2.28, 0.37, ivory, n=12, aspect=0.76)
                for k in range(5):
                    a = k * pi * 0.4
                    rod(
                        (x + 2.23 * cos(a), 1.66 * sin(a), z - 1.66),
                        (x + 2.23 * cos(a), 1.66 * sin(a), z + 1.66),
                        0.13,
                        ivory,
                    )
    elif id == "peiglass":
        box(0, 0, -1, 87, 87, 1.01, cream, 0.22)

        def pyramid(x, y, w, h, n):
            box(x, y, -0.6, w + 2.2, w + 2.2, 1, stone)
            box(x, y, 0.34, w, w, h, glass, 0, 0.001)
            for k in range(4):
                a = k * pi / 2

                def q(v, t):
                    return (
                        x + 0.5 * w * (v * cos(a) - (1 - t) * sin(a)),
                        y + 0.5 * w * (v * sin(a) + (1 - t) * cos(a)),
                        0.39 + h * t,
                    )

                for j in range(n):
                    v = 2 * j / n - 1
                    for d in (-1, 1):
                        rod(
                            q(d * v, 0),
                            q(d * (v + 1) / 2, (1 - v) / 2),
                            0.082 if n > 9 else 0.052,
                            chalk,
                            5,
                        )
                rod(q(1, 0), q(0, 1), 0.18, ivory)

        pyramid(0, 0, 35.4, 21.5, 18)
        for a in (-1, 1):
            pyramid(a * 30, 0, 9.7, 5.9, 6)
            box(a * 29.5, -19, 0.04, 18, 18, 0.22, teal)
            box(a * 29.5, 18, 0.04, 18, 18, 0.22, teal)
        pyramid(0, 30, 9.7, 5.9, 6)
        for i in range(6):
            box(0, -18.34 - i, 0.21, 8 + i * 1.8, 1.1, 0.59 - 0.078 * i, ivory)
    elif id == "transam":
        for d in (-1, 1):
            for i in range(-3, 4):
                for s in (-1, 1):
                    rod((i * 7, d * 21, 0), (i * 7 + s * 3.5, 24 * d, 16), 0.91, ivory)
                    rod((d * 21, i * 7, 0), (24 * d, i * 7 + s * 3.5, 16), 0.91, ivory)
            box(20 * d, 0, 23, 6, 17, 130, chalk)
            box(19.5 * d, 0, 150, 7, 17, 24, cream, 0, 0.61)
        box(0, 0, 0, 33, 33, 17, slate)
        box(0, 0, 16, 48, 48, 193, ivory, 0, 0.257)
        for i in range(47):
            w = 48.4 - i * 0.757
            for s in (-1, 1):
                for j in range(10):
                    u = (j - 4.5) * w * 0.095
                    box(u, w * 0.494 * s, 17 + i * 4.06, w * 0.062, 0.53, 2.22, slate)
                    box(w * 0.494 * s, u, 17 + i * 4.06, 0.53, w * 0.062, 2.22, slate)
        box(0, 0, 209, 12.48, 12.48, 50, stone, 0, 0.035)
        for s in [-1, 1]:
            for d in [-1, 1]:
                rod((s * 6.32, d * 6.32, 208), (0, 0, 259), 0.47, ivory)
        cyl(0, 0, 258, 0.47, 2, 0xC8562A)
    elif id == "sail":
        cyl(0, 0, -5, 79, 6, cream, n=26, aspect=1.05)
        cyl(0, 0, 0, 68, 10, ivory, 54, n=20)

        def side(t, d):
            return (d * (41 - 36 * t), -34 + 47 * t + 14 * sin(pi * t), 248 * t + 9)

        for d in [-1, 1]:
            for j in range(46):
                t = j / 46
                u = t + 1 / 46
                a = side(t, d)
                b = side(u, d)
                rod(a, b, 3.85, ivory, 10)

                def prow(v):
                    return (0, 41 - 27 * v, 9 + v * 248)

                loft(
                    [[side(v, d), prow(v), (0, 13 - 62 * (1 - v) ** 0.64, 9 + v * 248)] for v in [t, u]],
                    glass if j % 2 else teal,
                )
                rod(a, prow(t), 0.62, chalk)
                rod(a, (0, 13 - 62 * (1 - t) ** 0.64, 9 + t * 248), 0.54, ivory)

                def brace(v):
                    return (d * (47 + 22 * sin(pi * v) - 44 * v), 10, 8 + 244 * v)

                rod(brace(t), brace(u), 3.02, ivory)
                if j % 7 == 0:
                    rod(brace(t), side(t, d), 1.22, ivory)
            for j in range(4):
                rod(brace(0.25 * j), side((j + 1) * 0.25, d), 1.35, ivory)
        rod((0, 44, 0), (0, 10, 321), 4.11, ivory, 12, 0.69)
        box(0, 33, 194, 77, 19, 13, glass)
        for z in (194, 207):
            box(0, 33, z, 79, 20, 1.8, ivory)
        rod((0, -3, 181), (0, -37, 209), 3.2, ivory, 12)
        cyl(0, -37, 209, 13, 2.23, ivory, 15, 32)
        cyl(0, -37, 211.22, 14.6, 0.35, teal, n=32)
        for d in (-1, 1):
            box(2.4 * d, -37, 211.61, 0.86, 7, 0.22, ivory)
        box(0, -37, 211.61, 4.8, 0.86, 0.22, ivory)
    elif id == "wright":
        box(0, 10, -1, 42, 18, 14, ivory)
        box(9, 19, 0, 22, 9, 36, stone)
        for j in range(9):
            box(9, 14.38, 2.3 + j * 3.58, 19.2, 0.38, 2.13, slate)
        cyl(-5, -2, 0, 13, 4.1, ink, n=48)
        for j in range(5):
            r = 13.8 + 1.42 * j
            h = 4.1 + 4.2 * j
            cyl(-5, -2, h, r, 3.7, ivory, r + 1.46, 56)
            cyl(-5, -2, h + 3.68, r + 0.89, 0.53, slate, n=56)
        cyl(-5, -2, 25, 21.14, 1.24, ivory, n=56)
        cyl(-5, -2, 26.1, 9.98, 0.84, glass, n=36)
        for j in range(12):
            a = j * pi / 6
            rod((-5, -2, 27.9), (-5 + 9.96 * cos(a), -2 + 9.96 * sin(a), 26.98), 0.19, ivory)
        for j in range(4):
            cyl(17, -5, j * 3.48, 7.8, 3.08, chalk, n=32)
        box(6, -16, 3.5, 29, 9, 0.76, ivory)
    elif id == "swfc":
        a = pi / 4
        for j in range(91):
            z = j * 4.63
            w = 64 - 26 * (j / 91) ** 2
            box(0, 0, z, 62, w, 4.64, glass if j % 7 else 0x43677A, a)
            box(0, 0, z, 62.56, w + 0.48, 0.27, chalk, a)
        for d in [-1, 1]:
            x = d * 22 * cos(a)
            box(x, x, 420, 18.8, 37.3, 54, ink, a, 0.49)
            for s in [-1, 1]:

                def pos(z, w, v):
                    return ((w * d - v * s) * 0.707, (w * d + v * s) * 0.707, z)

                rod(pos(0, 31, 32), pos(420, 31, 19), 1.13, chalk)
                rod(pos(420, 31, 19), pos(481, 26, 10), 1.32, chalk)
                rod(pos(420, 13, 19), pos(475, 18, 10), 1.15, ivory)
        box(0, 0, 474, 54, 22, 18, glass, a, 0.94)
        for z in [474, 483, 491]:
            box(0, 0, z, 54.6, 22.5, 1.2, ivory, a)
    elif id == "cayan":
        for j in range(75):
            a = j * pi / 150
            z = j * 4.08
            loft([rect(0, 0, z, 35, 30, a), rect(0, 0, z + 4.08, 35, 30, a + pi / 150)], glass)
            box(0, 0, z, 36, 31, 0.69, cream, a)
            for sign in (-1, 1):
                for i in range(7):
                    x = (i - 3) * 5.73
                    y = sign * 15.1
                    pt = lambda t, h: (x * cos(t) - y * sin(t), x * sin(t) + y * cos(t), h)
                    rod(pt(a, z), pt(a + pi / 150, z + 4.08), 0.45, chalk)
        box(0, 0, 306, 30, 35, 0.5, cream)
    elif id == "mumbaigate":
        for d in [-1, 1]:
            box(d * 11, 0, -0.4, 11, 12, 19, stone)
            box(d * 11, 0, 18, 12, 13, 1, cream)
            for s in (-1, 1):
                for x in (6, 16):
                    cyl(x * d, 6 * s, 0, 1.31, 20, stone, n=8)
                    cyl(x * d, 6 * s, 19, 1.61, 0.56, cream, n=8)
                    cyl(x * d, 6 * s, 20, 1.17, 3.8, stone, n=8)
                    globe(x * d, 6 * s, 23.8, 1.43, cream)
                    cyl(x * d, 6 * s, 24.57, 0.18, 1.34, gold, 0.04)
                for j in range(3):
                    x = d * (8 + j * 2.9)
                    box(x, s * 6, 5, 2, 0.23, 6, shade)
                    box(x, s * 6, 11, 2, 0.23, 2, shade, 0, 0.17)
                    for k in range(4):
                        box(x - 0.8 + 0.53 * k, s * 6.17, 4, 0.14, 0.28, 8, cream)
        for j in range(20):
            rows = []
            for t in (pi * j / 20, pi * (j + 1) / 20):
                x = 5.5 * cos(t)
                z = 9.25 + 6.55 * sin(t)
                rows.append([(x, -6, z), (x, 6, z), (x, 6, 19), (x, -6, 19)])
            loft(rows, cream if j % 2 else stone)
        box(0, 0, 18.95, 12, 13, 2.7, stone)
        for k in range(2):
            box(0, 0, 19.05 + k * 2.55, 13, 14, 0.41, cream)
            for j in range(10):
                box(j * 1.21 - 5.52, 6.35 * (-1 if k else 1), 21.7, 0.79, 0.91, 1, stone)
        globe(0, 0, 20.33, 5.48, stone, 0.91)
    else:
        raise KeyError(id)
