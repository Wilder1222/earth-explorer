"""Second set of metric silhouettes. Reuse the sculptor's primitive generators."""

from math import atan as math_atan, sin, cos, pi, sqrt, exp, cosh


def carve(key, lib, photo):
    box, cyl, loft, rod, rect, ring, globe, col, eastroof, fascia = (
        lib[n]
        for n in ("box", "cyl", "loft", "rod", "rect", "ring", "globe", "col", "eastroof", "fascia")
    )
    ivory = 0xF5EEDB
    cream = 0xE9D4AD
    stone = 0xBA9976
    slate = 0x3C4750
    ink = 0x34363B
    navy = 0x29546B
    white = 0xE6E7DA
    teal = 0x35827C
    red = 0xB9422C
    gold = 0xD49B31
    sun = 0xFFD269
    silver = 0xBAC8C9
    blue = 0x6390A3
    tau = 2 * pi

    def ribbon(rows, c, thick=0.32):
        # Rectangular crowned strips with independent section widths.
        loft([rect(x, y, z, w, d, a) for x, y, z, w, d, a in rows], c)

    def path(pts, r, c, n=6):
        for a, b in zip(pts, pts[1:]):
            rod(a, b, r, c, n)

    def pediment(x, y, z, w, depth, h):
        loft([rect(x, y, z, w, depth), rect(x, y, z + h, 0.3, depth)], cream)
        for sign in [-1, 1]:
            rod((x + sign * w * 0.53, y - depth * 0.5, z), (x, y - depth * 0.5, z + h), 0.39, ivory)
        box(x, y, z - 0.5, w + 1, depth, 0.66, ivory)

    def radial(x, y, z, r, n, h, rad, c):
        for i in range(n):
            a = i * tau / n
            col(x + r * cos(a), y + r * sin(a), z, rad, h, c)

    def dome(z, r, h, c, base=0, n=32):
        loft(
            [
                ring(0, base, z + sin(j * pi / 24) * h, max(0.04, r * cos(j * pi / 24)), n)
                for j in range(13)
            ],
            c,
        )

    def antenna(x, y, z, h):
        cyl(x, y, z, 1.72, h * 0.54, silver, 0.94, n=12)
        cyl(x, y, z + h * 0.54, 0.79, h * 0.46, ivory, 0.27, n=12)
        for j in range(6):
            cyl(x, y, z + h * (0.56 + j * 0.066), 0.76 - j * 0.065, h * 0.032, red, n=9)

    def tower(x, y, z, w, d, h, color, frame=ivory, spacing=4):
        box(x, y, z, w, d, h, color)
        for j in range(int(h / spacing)):
            box(x, y, z + spacing * j, w + 0.41, d + 0.41, 0.43, frame)
        for side in [-1, 1]:
            for j in range(max(2, int(w / 4))):
                box(
                    x + w * ((j + 0.5) / max(2, int(w / 4)) - 0.5),
                    y + side * d / 2,
                    z,
                    0.61,
                    0.83,
                    h,
                    frame,
                )
            for j in range(max(2, int(d / 4))):
                box(
                    x + side * w / 2,
                    y + d * ((j + 0.5) / max(2, int(d / 4)) - 0.5),
                    z,
                    0.75,
                    0.66,
                    h,
                    frame,
                )

    # Restrained optical cues can only modify secondary accents.
    ornaments = bool(photo and photo["pattern"] and photo["edge"] > 0.18)
    if key == "empire":
        for z, w, d, h in [
            (-3, 93, 57, 30),
            (27, 73, 54, 29),
            (56, 63, 44, 34),
            (90, 51, 37, 195),
            (285, 45, 33, 22),
            (307, 31, 26, 18),
            (325, 24, 23, 23),
        ]:
            tower(0, 0, z, w, d, h, slate, cream, 3.7)
            for side in [-1, 1]:
                for s in [-1, 1]:
                    box(side * (w / 2 - 1.46), s * (d / 2 - 1.31), z, 3.37, 3.2, h + 1, cream)
        for i in range(5):
            box(0, 0, 348 + 2.23 * i, 22 - i * 2, 22 - i * 2, 2.5, ivory)
        cyl(0, 0, 358, 6.3, 23, stone, 4.6)
        for z in range(365, 384, 3):
            cyl(0, 0, z, 6, 1, ivory)
        antenna(0, 0, 383, 60)
    elif key == "willis":
        for j, h in enumerate([201, 270, 201, 354, 442, 270, 354, 442, 354]):
            x = (j % 3 - 1) * 22.7
            y = (j // 3 - 1) * 22.7
            tower(x, y, -3, 22.5, 22.5, h + 3, 0x26303A, 0x596069)
            for z in range(48, h, 49):
                box(x, y, z, 22.98, 22.98, 3.1, ink)
            if h == 442:
                antenna(x, y, h, 85)
    elif key == "marina":
        for i in [-1, 0, 1]:
            x = i * 109
            for side in [-1, 1]:

                def face(z):
                    t = z / 188
                    return rect(x, -5 + side * (10 + 15 * (1 - t) ** 2), z, 72, 21)

                loft([face(188 * k / 20) for k in range(21)], navy)
                for j in range(54):
                    z = j * 3.44
                    box(x, -5 + side * (10 + 15 * (1 - z / 188) ** 2), z, 72.9, 21.49, 0.5, silver)
                for sign in [-1, 1]:
                    path(
                        [
                            (
                                x + sign * 35.5,
                                -5 + side * (10 + 15 * (1 - k / 14) ** 2 + 9.8),
                                188 * k / 14,
                            )
                            for k in range(15)
                        ],
                        1.88,
                        white,
                    )
        loft(
            [
                ring(0, -4, 186, 144, 48, 0.132),
                ring(10, -4, 194, 169, 48, 0.141),
                ring(10, -4, 198, 169, 48, 0.141),
            ],
            ivory,
        )
        cyl(10, -4, 198, 165, 1.3, teal, n=48, aspect=0.128)
        for i in range(27):
            globe(i * 10 - 133, 5, 201, 2.76, 0x447145, 0.85, n=7)
    elif key == "boc":
        for j, (x, y, h) in enumerate([(-14, -14, 143), (14, -14, 200), (-14, 14, 257), (14, 14, 314)]):
            box(x, y, -3, 28, 28, h + 3, navy if j % 2 else blue)
            for i in range(int(h / 4)):
                box(x, y, i * 4, 28.17, 28.17, 0.33, blue)
            for s in [1, -1]:
                for z in range(0, h - 28, 28):
                    rod((x - 14, y + s * 14, z), (x + 14, y + s * 14, z + 28), 0.96, silver)
                    rod((x + 14, y + s * 14, z), (x - 14, y + s * 14, z + 28), 0.96, silver)
                    rod((x + s * 14, y - 14, z), (x + s * 14, y + 14, z + 28), 0.96, silver)
                    rod((x + s * 14, y + 14, z), (x + s * 14, y - 14, z + 28), 0.96, silver)
            loft([rect(x, y, h, 28, 28), rect(x + 13.7, y, h + 16, 0.54, 28)], blue)
        for x in [3, 25]:
            antenna(x, 14, 314, 53)
    elif key == "lotus":
        cyl(0, 0, -2, 42, 3, cream, n=54)
        cyl(0, 0, 0, 18, 18, navy, n=36)
        for j in range(9):
            for level in range(3):
                a = tau * (j + (0.5 if level == 1 else 0)) / 9

                def petal(t, b):
                    w = [8, 9.8, 9.8][level] * (1 - t**1.7) ** 0.72
                    rad = [18 + 5 * sin(pi * t) - 14 * t, 21 + 8 * sin(pi * t) - 5 * t, 25 + 16 * t][
                        level
                    ]
                    z = [7 + 29 * t, 2 + 21 * t, 0.9 + 11 * t][level]
                    u = w * b
                    v = rad + (1 - b * b) * (3.8 if level < 2 else 1.5) * (1 - t)
                    return (
                        v * cos(a) - u * sin(a),
                        v * sin(a) + u * cos(a),
                        z + 2.2 * (1 - b * b) * (1 - t),
                    )

                rows = []
                for m in range(12):
                    row = [petal(m / 11.02, k / 5) for k in range(-5, 6)]
                    rows.append(row + [(x, y, z - 0.23) for x, y, z in row[::-1]])
                loft(rows, [ivory, white, 0xF7EFD9][level])
                for k in [-1, 0, 1]:
                    path([petal(m / 11.02, k) for m in range(12)], 0.15, 0x839694 if k else ivory, 5)
                if level == 2:
                    for sign in [-1, 1]:
                        rod(petal(0, sign), petal(0.98, 0), 0.4, white)
                        rod(petal(0, sign), petal(0.44, 0), 0.4, silver)
                    box(20 * cos(a), 20 * sin(a), 1, 3, 9, 7, navy, a)
                    for k in [-4, -2, 0, 2, 4]:
                        cyl(22 * cos(a) + k * sin(a), 22 * sin(a) - k * cos(a), 0, 0.22, 6.6, ivory, n=7)
    elif key in ("indiagate", "azadi"):
        if key == "indiagate":
            for s in [-1, 1]:
                box(s * 9, 0, -3, 9.6, 13, 9, stone)
                box(s * 9, 0, 6, 8.8, 11, 23, cream, k=0.94)
                box(s * 9, 0, 18, 9.6, 12, 1, stone)
                box(s * 9, 0, 24, 9, 11.8, 0.61, stone)
                for k in range(11):
                    box(s * 9, -5.49, 6 + k * 1.13, 8.72, 0.15, 0.064, stone)
                globe(s * 9, -5.56, 27, 1.66, stone, 1, 0.27)
            for i in range(18):
                loft(
                    [
                        [
                            (4.94 * cos(t), y, z)
                            for y, z in [
                                (-5.5, 17 + 5.8 * sin(t)),
                                (5.5, 17 + 5.8 * sin(t)),
                                (5.5, 29),
                                (-5.5, 29),
                            ]
                        ]
                        for t in (pi * i / 18, pi * (i + 1) / 18)
                    ],
                    cream if i % 2 else 0xE6CC9F,
                )
            for z, w, h, c in [
                (29, 29, 1.35, stone),
                (30, 26, 5, cream),
                (35, 28, 1, stone),
                (36, 17, 4, cream),
                (40, 13, 1, stone),
            ]:
                box(0, 0, z, w, 13, h, c)
            cyl(0, 0, 41, 4, 1.5, cream, 5)
            cyl(0, 0, 42.5, 5, 0.47, stone)
        else:
            for s in [-1, 1]:
                for t in [-1, 1]:

                    def foot(u):
                        return (
                            s * (6 + 8.7 * max(0, 1 - u / 0.61) ** 0.63 + 12 * (1 - u) ** 3),
                            t * (4 + 10 * (1 - u) ** 2),
                            45 * u,
                            12 + 5 * (1 - u) ** 2,
                            8 + 6 * (1 - u),
                            s * t * (1 - u) * 0.4,
                        )

                    ribbon([foot(j / 22) for j in range(23)], ivory)
                    for k in [-3, 0, 3]:
                        path(
                            [
                                (x + k, y + t * d * 0.49, z)
                                for x, y, z, w, d, _ in map(foot, [j / 22 for j in range(23)])
                            ],
                            0.14,
                            teal,
                        )
            box(0, 0, 27, 23, 16, 18, ivory)
            fascia(0, 0, 35, 20, 16, 5, teal, 15)
            for sign in (-1, 1):
                for j in range(-9, 10):
                    box(j * 1.18, sign * 8.12, 38, 0.48, 0.36, 5.6, navy)
                for j in range(7):
                    box(0, sign * 8.23, 30 + j * 0.97, 22, 0.32, 0.22, teal)
                for side in (-1, 1):
                    path(
                        [
                            (
                                side * (8.7 * max(0, 1 - v / 27) ** 0.63 + 12 * (1 - v / 45) ** 3),
                                sign * (8 + 10 * (1 - v / 45) ** 2),
                                v,
                            )
                            for v in range(28)
                        ],
                        0.63,
                        teal,
                    )
            cyl(0, 0, 45, 5, 1.4, teal, n=16)
    elif key in ("dome", "pantheon", "hoc"):
        if key == "dome":
            box(0, 0, -4, 214, 39, 25, cream)
            for k in [-1, 0, 1]:
                x = k * 83
                w = 45
                box(x, 0, 0, w, 52, 25, ivory)
                for j in range(15):
                    box(x, -27 - j * 0.61, 4.5 - j * 0.3, w, 0.77, 0.53, stone)
                for s in [-1, 1]:
                    for i in range(10):
                        col(x + (i - 4.5) * 4.31, s * 30, 5, 0.86, 18, ivory)
                    box(x, s * 28, 22.4, 45, 12, 1, cream)
                    pediment(x, s * 28, 23.4, 46, 13, 6)
                    fascia(x, 0, 11, w, 52, 6, slate, 10)
                if k:
                    box(x, 0, 25, 32, 41, 4, slate, k=0.8)
            for z in (6, 13):
                fascia(0, 0, z, 210, 39, 4, slate, 63)
            cyl(0, 0, 25, 18, 22, slate, n=48)
            radial(0, 0, 29, 19.3, 36, 0.0 + 15, 0.65, ivory)
            for z in (27, 43, 46):
                cyl(0, 0, z, 21, 1.7, ivory, n=48)
            cyl(0, 0, 47, 16.5, 7, cream, n=48)
            radial(0, 0, 47, 16.7, 32, 7, 0.32, ivory)
            dome(54, 16.6, 20, white)
            for j in range(24):
                a = tau * j / 24
                path(
                    [
                        (
                            16.8 * cos(k * 0.12) * cos(a),
                            16.8 * cos(k * 0.12) * sin(a),
                            54 + 20.3 * sin(k * 0.12),
                        )
                        for k in range(13)
                    ],
                    0.22,
                    ivory,
                )
            cyl(0, 0, 73, 4.2, 8, ivory)
            cyl(0, 0, 81, 5, 1.9, silver, 2.8)
            cyl(0, 0, 82, 1.5, 5.2, slate, 0.72)
            globe(0, 0, 87.5, 0.82, slate)
        elif key == "pantheon":
            cyl(0, 6, -2, 24, 24, 0xAC6B4E, n=56)
            for i in range(12):
                cyl(0, 6, i * 1.82, 24.21, 0.16, stone, n=56)
            for i in range(6):
                cyl(0, 6, 22 + i * 1.04, 24 - i * 0.62, 1.24, stone, n=56)
            loft(
                [ring(0, 6, 26 + 12 * sin(i * 0.108), 21 * cos(i * 0.108), 56) for i in range(13)],
                0x898574,
                False,
            )
            cyl(0, 6, 36.6, 5.74, 0.36, ink, n=32)
            for j in range(8):
                for y in [-34, -28, -22]:
                    col((j - 3.5) * 4.34, y, 0, 0.82, 14, stone)
            box(0, -24, 14, 35, 23, 2, cream)
            pediment(0, -24, 16, 36, 23, 6)
        else:
            for j in range(8):
                box(0, 0, j * 0.55 - 1, 53 - j * 1.25, 39 - j, 1.65, stone)
            box(0, 0, 4, 31, 17, 12, 0x876250)
            for s in [1, -1]:
                for j in range(8):
                    box((j - 3.5) * 5, s * 12, 4, 1.84, 1.84, 13, cream)
                for j in range(5):
                    box(s * 17.5, (j - 2) * 4, 4, 1.84, 1.84, 13, cream)
            box(0, 0, 17, 42, 32, 3, stone)
            box(0, 0, 20, 43, 33, 1, cream)
            box(0, 0, 21, 39, 30, 1, stone)
    elif key == "europe":
        # Orthogonal cube projected along its body diagonal.
        def node(x, y, z):
            return (18.6 * (x - y), 10.74 * (x + y - 2 * z), 51 + 15.22 * (x + y + z))

        center = node(0, 0, 0)
        for x in [-1, 1]:
            for y in [-1, 1]:
                for z in [-1, 1]:
                    p = node(x, y, z)
                    globe(*p, 9.0, silver, n=24)
                    rod(center, p, 1.58, slate, 12)
                    if 35 < p[2] < 37:
                        rod((p[0], p[1], 0), p, 1.32, white)
                    for i, a in enumerate((x, y, z)):
                        if a == 1:
                            continue
                        v = [x, y, z]
                        v[i] = 1
                        rod(p, node(*v), 1.56, 0x92ABB8, 12)
        globe(*center, 9, silver, n=24)
        cyl(0, 0, -1, 11, 3, slate)
    elif key == "arcus":
        rows = []
        for j in range(101):
            u = (j - 50) / 50
            x = 96 * u
            z = 192 * (1 - (cosh(3 * u) - 1) / (cosh(3) - 1))
            d = 5.3 + 8 * u * u
            a = math_atan(-6 * (exp(3 * u) - exp(-3 * u)) * 0.5 / (cosh(3) - 1))
            rows.append(
                [
                    (x - sin(a) * d * cos(t), d * sin(t), z + cos(a) * d * cos(t))
                    for t in [0, tau / 3, 2 * tau / 3]
                ]
            )
        loft(rows, silver)
    elif key == "brazil":
        cyl(0, 0, -1, 35, 6, navy, n=48)
        for j in range(16):
            a = tau * j / 16

            def rib(t):
                return (
                    (12 + 23 * (1 - t) ** 4 + 7 * t**6) * cos(a),
                    (12 + 23 * (1 - t) ** 4 + 7 * t**6) * sin(a),
                    40 * t,
                )

            path([rib(i / 16) for i in range(17)], 1.18, ivory)
        loft(
            [
                ring(0, 0, 40 * t, 12 + 23 * (1 - t) ** 4 + 7 * t**6, 16)
                for t in [j / 16 for j in range(17)]
            ],
            blue,
        )
        cyl(0, 0, 38, 0.29, 9, slate)
        box(0, 0, 44, 4, 0.5, 0.42, slate)
    elif key in ("gherkin", "barcelona"):
        g = key == "gherkin"
        h = 180 if g else 144

        def radius(t):
            return (
                (23 + 11 * sin(pi * t)) * (max(0.0001, 1 - t**4) ** 0.45)
                if g
                else 23 * (max(0.0001, 1 - t**5) ** 0.42)
            )

        for i in range(46):
            a = i / 46
            b = (i + 1) / 46
            r = radius(a)
            q = radius(b)
            cyl(
                0,
                0,
                h * a,
                r,
                h / 46,
                blue if g else (0xA55243 if i < 19 else 0x527597),
                q,
                36,
                1 if g else 0.76,
            )
            cyl(0, 0, h * a, r + 0.25, 0.27, silver, n=36, aspect=1 if g else 0.76)
            for j in range(18):
                t = tau * j / 18
                for sign in ([-1, 1] if g else [0]):
                    u = t + sign * a * 3.8
                    v = t + sign * b * 3.8
                    rod(
                        (r * cos(u), r * sin(u) * (1 if g else 0.76), h * a),
                        (q * cos(v), q * sin(v) * (1 if g else 0.76), h * b),
                        0.32 if j % 3 else (0.63 if ornaments else 0.57),
                        navy if j % 3 else silver,
                        4,
                    )
    elif key == "flatiron":
        for i in range(23):

            def floor(z, k):
                return [
                    (-15 * k, 17 * k, z),
                    (-1.56 * k, -30 * k, z),
                    (1.56 * k, -30 * k, z),
                    (15 * k, 17 * k, z),
                ]

            loft([floor(i * 3.8, 1), floor((i + 1) * 3.8, 1)], cream)
            loft([floor(i * 3.8, 1.084 if i % 5 == 0 else 1.017), floor(i * 3.8 + 0.38, 1.02)], ivory)
            for s in [-1, 1]:
                for j in range(14):
                    v = (j + 0.5) / 14
                    box(
                        s * (1.58 + 13.44 * v),
                        -30 + 47 * v,
                        i * 3.8 + 1,
                        0.17,
                        1.9,
                        2.1,
                        slate,
                        -s * 0.278,
                    )
            for j in range(-5, 6):
                box(2.55 * j, 17, i * 3.8 + 1, 1.1, 0.15, 2, slate)
        cyl(0, -30, 0, 1.63, 87, cream, n=12)
    elif key in ("skyau", "calgary"):
        au = key == "skyau"
        h = 239 if au else 142
        cyl(0, 0, -4, 7.5, h + 4, cream, 4.44, n=32)
        if au:
            for x in range(12):
                a = tau * x / 12
                rod(
                    (26 * cos(a), 26 * sin(a), 13),
                    (5 * cos(a + 0.3), 5 * sin(a + 0.3), h - 8),
                    0.25,
                    slate,
                    4,
                )
        cyl(0, 0, h - 18, 4.46, 19, cream, 15)
        for i in range(10):
            cyl(
                0,
                0,
                h + i * 2.5,
                15 if i < 8 else 12,
                2.5,
                navy if i in [1, 3, 4, 7] else gold if au else red,
                n=40,
            )
        antenna(0, 0, h + 25, 45 if au else 24)
    elif key == "cn2":
        cyl(0, 0, 0, 14, 454, blue, n=32)
        for j in range(24):
            t = tau * j / 24

            def beam(u):
                a = 42 * (1 - u)
                b = 29 * u
                return (a * cos(t) + b * cos(t + 2.25), a * sin(t) * 0.79 + b * sin(t + 2.25), u * 454)

            rod(beam(0), beam(1), 1.26, ivory, 7)
            for k in range(29):
                v = k / 29
                p = beam(v)
                q = beam((k + 1) / 29)

                def nextpt(p):
                    return (
                        p[0] * cos(tau / 24) - p[1] * sin(tau / 24),
                        p[1] * cos(tau / 24) + p[0] * sin(tau / 24),
                        p[2],
                    )

                rod(p, nextpt(p), 0.68, silver, 5)
                rod(q, nextpt(p), 0.38, silver, 5)
        cyl(0, 0, 374, 18, 73, navy, 26, n=32)
        for z in range(378, 448, 4):
            cyl(0, 0, z, 18 + (z - 374) / 9, 0.9, silver, n=32)
        antenna(0, 0, 454, 146)
    elif key in ("osaka", "castle2", "kinkaku"):
        temple = key == "kinkaku"
        dark = key == "castle2"
        steps = 3 if temple else 5
        width = 15 if temple else 21 if dark else 35
        z = 1 if temple else 10 if dark else 16
        box(0, 0, -2, width * 1.27, width * 1.14, z + 2, stone, k=0.82)
        for i in range(steps):
            w = width * (1 - i * 0.131)
            h = 4 if temple else 4.62 if dark else 6.03
            box(0, 0, z, w, w * 0.84, h, ink if dark else gold if temple and i else ivory)
            fascia(0, 0, z + 1, w, w * 0.84, h * 0.47, cream if dark else slate, 9 - i)
            for side in [-1, 1]:
                for k in range(8):
                    box(
                        w * (k - 3.5) / 7,
                        side * w * 0.425,
                        z,
                        0.27,
                        0.32,
                        h,
                        stone if dark else sun if temple else cream,
                    )
            if temple:
                box(0, 0, z, w + 2, w * 0.85 + 2, 0.24, stone)
                for side in (-1, 1):
                    box(0, side * (w * 0.42 + 1), z + 0.83, w + 2, 0.24, 0.18, red if not i else sun)
            eastroof(0, 0, z + h, w + 5, w * 0.84 + 5, h * 0.71, teal if key == "osaka" else slate)
            if not temple and i < steps - 1:
                for sign in [-1, 1]:
                    loft(
                        [
                            rect(0, sign * w * 0.39, z + h, 12, 5),
                            rect(0, sign * w * 0.39, z + h + 3, 0.39, 5),
                        ],
                        ivory,
                    )
                    for j in [-1, 1]:
                        rod(
                            (j * 6.8, sign * (w * 0.39 + 2.54), z + h),
                            (0, sign * (w * 0.39 + 2.54), z + h + 3.42),
                            0.48,
                            teal if not dark else slate,
                        )
            z += h + 1.5
        for x in ([-1, 1] if not temple else [0]):
            globe(x * 2.8, 0, z + 2.2, 0.58, gold, 1.67)
    elif key in ("basil", "rock", "pagoda"):
        if key == "rock":
            cyl(0, 0, -1, 27, 15, blue, n=8, a=pi / 8)
            for z in (1, 7.6, 12.8):
                cyl(0, 0, z, 27.3, 0.64, ivory, n=8, a=pi / 8)
            for j in range(8):
                a = tau * j / 8
                for k in range(-3, 4):
                    box(
                        25 * cos(a) + k * 2.65 * sin(a),
                        25 * sin(a) - k * 2.65 * cos(a),
                        8,
                        0.42,
                        1.45,
                        3.94,
                        navy,
                        a,
                    )
            cyl(0, 0, 13, 13, 8, teal, n=32)
            radial(0, 0, 13, 13, 32, 7, 0.31, ivory)
            dome(20, 13.45, 13.55, gold)
            cyl(0, 0, 33, 0.52, 3, sun, 0.09)
        elif key == "pagoda":
            for i in range(6):
                cyl(0, 0, i * 2 - 2, 44 - 2 * i, 4, gold, 43 - 2 * i, n=12)
            loft(
                [
                    ring(0, 0, z, r, 32)
                    for r, z in [
                        (32, 12),
                        (24, 16),
                        (20, 24),
                        (19, 35),
                        (16, 41),
                        (12, 44),
                        (10, 52),
                        (5, 66),
                        (2, 83),
                        (0.18, 99),
                    ]
                ],
                gold,
            )
            for j in range(11):
                cyl(0, 0, 40 + j * 3.4, 17 * (1 - j / 14), 0.74, sun, n=32)
            for j in range(30):
                x = 37 * cos(tau * j / 30)
                y = 37 * sin(tau * j / 30)
                cyl(x, y, 5, 3.22, 6, ivory, 2.5, 8)
                cyl(x, y, 11, 3.1, 9, gold, 0.08, 9)
            for j in range(8):
                cyl(0, 0, 87 + j * 1.2, 2.8 - j * 0.29, 0.29, sun, n=20)
        else:
            cyl(0, 0, -3, 29, 13, red, n=8)
            for i in range(9):
                a = tau * i / 8
                x = 20 * cos(a) if i < 8 else 0
                y = 20 * sin(a) if i < 8 else 0
                r = 5.6 if i % 2 else 7
                z = 29 if i % 2 else 36
                cyl(x, y, 6, r, z - 6, red, r * 0.82, 8)
                for j in range(4):
                    cyl(x, y, z - 10 + j * 3, r, 0.53, ivory, n=8)
                for j in range(8):
                    b = tau * j / 8
                    col(x + r * 0.87 * cos(b), y + r * 0.87 * sin(b), 12, 0.38, z - 14, ivory)
                if i == 8:
                    cyl(x, y, z - 1, 9, 20, red, 2, 8)
                    z += 19
                    r = 3.5
                c = [teal, red, blue, gold][i % 4]

                def bulb(t, b):
                    return (
                        x + cos(b + t) * r * (0.54 + 0.56 * sin(t * pi) - 0.5 * t**3),
                        y + sin(b + t) * r * (0.54 + 0.56 * sin(t * pi) - 0.5 * t**3),
                        z + t * 2 * r,
                    )

                loft([[bulb(j / 12, tau * k / 24) for k in range(24)] for j in range(13)], c)
                for k in range(12):
                    path(
                        [bulb(j / 12, tau * k / 12) for j in range(13)], 0.24, ivory if i % 2 else sun, 4
                    )
                cyl(x, y, z + 2 * r, 0.21, 2.4, gold)
                box(x, y, z + 2 * r + 1.61, 1.67, 0.23, 0.25, sun)
    else:
        raise ValueError(key)
