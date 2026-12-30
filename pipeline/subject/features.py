"""Architecture tied to the measured footprint and landscape features tied to the terrain gradient."""

from core import *
from scipy.ndimage import map_coordinates

reef_data = load("assets/editions/relief.json")
pigments = load("assets/editions/index.json")["colors"]
offset = len(palette)
palette.extend(pigments)


def architecture(m):
    choices = []
    for g, (x, z, o) in enumerate(m.groups[: m.r["structures"]]):
        x, z = round(float(x), 2), round(float(z), 2)
        match = m.shapes[(x, z)]
        if not match:
            continue
        verts = m.pts[int(o) : int(m.groups[g + 1, 2]) if g + 1 < len(m.groups) else len(m.pts)]
        if not len(verts) or verts[:, 1].min() > 0:
            continue
        h = float(verts[0, 1])
        peak = float(verts[:, 1].max())
        if h < 1 or peak > 550:
            continue
        meta, loops = min(match, key=lambda q: abs(q[0][2] - peak))
        edge = loops[0]
        if len(edge) < 3:
            continue
        poly = Polygon(edge)
        if not poly.is_valid or poly.area < 28:
            continue
        kind = str(meta[7]).lower()
        significance = (
            2.5
            if kind
            in (
                "church",
                "cathedral",
                "castle",
                "temple",
                "monastery",
                "palace",
                "museum",
                "mosque",
                "historic",
                "basilica",
                "religious",
                "tower",
                "synagogue",
            )
            else 0.58
            if kind in ("garage", "shed", "carport", "industrial", "service")
            else 1.0
        )
        merit = (
            significance
            * (1.28 if meta[10] else 1)
            * min(78, math.sqrt(poly.area)) ** 0.74
            * min(40, peak) ** 0.39
            / (1 + hypot(x, z) / 68) ** 2.28
        )
        choices.append((-merit, g, x, z, edge, h, peak, meta, poly))
    if not choices:
        return False
    a, g, x, z, edge, h, peak, meta, poly = min(choices)
    width = max(poly.bounds[2] - poly.bounds[0], poly.bounds[3] - poly.bounds[1])
    style = m.art["type"]
    timber = style == "timber"
    ruin = style == "ruins"
    spire = style in ["tracery", "arcade"]
    # The opening rhythm is an artistic hint only. Keep all known plan dimensions fixed.
    relief = np.clip(float(m.ai.get("horizontal", 1)), 0.68, 1.48)
    trim = 0.21 * relief
    lift = m.ground(x, z)
    high = lift + h
    light = 15 if timber else 0 if not ruin else 3
    dense = len(m.ai.get("planes", []))
    walls = sorted(
        [(hypot(b[0] - a[0], b[1] - a[1]), a, b) for a, b in zip(edge, edge[1:] + edge[:1])], reverse=True
    )
    for k, (l, (ax, az), (bx, bz)) in enumerate(walls[:32]):
        if l < 1.22:
            continue
        u, v = (bx - ax) / l, (bz - az) / l
        yaw = atan2(v, u)

        def block(t, d, y, w, b, ht, color, taper=1):
            m.box(ax + u * t + v * d, az + v * t - u * d, y, w, b, ht, color, yaw, taper=taper)

        # Shadow line, carved frieze, reveal, and plinth follow this building's actual corners.
        block(l / 2, 0.07, lift - 0.32, l, 0.26, 0.72, 3)
        block(l / 2, 0.1, high - 0.58, l, 0.32, 0.13, 11 if timber else 6)
        block(l / 2, trim * 0.55, high - 0.3, l, 0.26 + trim, 0.23, light)
        if ruin:
            for b in range(min(12, int(h / 0.62))):
                block(l * 0.5, 0.02, high - 0.6 - b * 0.62, l, 0.09, 0.046, 7)
            for j in range(min(32, int(l / 0.82))):
                if len(m.f) > 6900:
                    break
                block(0.4 + j * 0.82, 0.04, high - 0.17, 0.748, 0.54, 0.24, 2 + (j % 3))
            continue
        count = min(52, max(2, round(l / (1.32 if spire else 1.02) * (0.91 + dense * 0.014))))
        if k < 12 and len(m.f) < 6200:
            for j in range(count):
                t = (j + 0.5) / count * l
                block(t, 0.24, high - 0.49, 0.31, 0.33, 0.32, light)
                if timber:
                    block(t, 0.39, high - 0.36, 0.46, 0.52, 0.16, 12)
        if k < 8 and l > 4.7:
            for p in [0.29, l - 0.29]:
                block(p, 0.13, lift + 0.18, 0.47, 0.29, h - 0.21, light if not timber else 12)
                block(p, 0.19, high - 0.89, 0.78, 0.39, 0.26, 2 if not timber else 14)
                block(p, 0.16, lift, 0.82, 0.43, 0.65, 3)
        if k == 0 and l > 5 and h > 3.2:
            width2 = min(l * 0.47, max(2.67, h * 0.193))
            zdoor = min(4.6, h * 0.72)
            block(l * 0.5, 0.48, lift, width2, 0.17, zdoor, 8)
            for i in range(1, 6):
                block(l * 0.5 + width2 * (i / 6 - 0.5), 0.59, lift + 0.14, 0.054, 0.11, zdoor - 0.24, 3)
            for sign in (-1, 1):
                block(l * 0.5 + sign * width2 * 0.52, 0.39, lift, width2 * 0.11, 0.83, zdoor + 0.12, light)
                block(l * 0.5 + sign * 0.19, 0.65, lift + 1.07, 0.12, 0.1, 0.22, 14)
            if spire or style == "classical":
                for j in range(13):
                    t = (j - 6) * pi / 13
                    w = width2 * 0.60
                    block(
                        l * 0.5 + w * sin(t),
                        0.45,
                        lift + zdoor + 0.01 + min(0.8, (h - zdoor) * 0.55) * cos(t),
                        0.28,
                        0.48,
                        0.27,
                        1,
                    )
            else:
                block(l * 0.5, 0.58, lift + zdoor, width2 + 0.76, 1.16, 0.24, 11 if timber else 16)
            for j in range(3):
                block(
                    l * 0.5,
                    0.7 + j * 0.39,
                    lift - 0.51,
                    width2 + 1.33 + j * 0.46,
                    0.83,
                    0.84 - 0.105 * j,
                    5,
                )
        if len(m.f) > 8500:
            break
    # A survey's explicit pitched roof takes precedence over any speculative overlay.
    if peak - h < 0.31 and h > 3 and not ruin and poly.is_valid:
        minx, miny, maxx, maxy = poly.bounds
        step = max(1.2, (maxx - minx) / 22)
        from shapely.geometry import LineString

        for t in np.arange(minx + step * 0.5, maxx, step):
            cuts = poly.intersection(LineString([(t, miny - 0.1), (t, maxy + 0.1)]))
            for seg in getattr(cuts, "geoms", [cuts]):
                if seg.length < 1.2 or seg.geom_type != "LineString":
                    continue
                q = seg.bounds
                m.box(t, (q[1] + q[3]) / 2, high - 0.046, 0.09, seg.length, 0.117, 20 if timber else 23)
    if len(m.f) < 24:
        return False
    # Carry the entire surveyed plan, walls and roof of the chosen building into the
    # independently editable object. The neighbourhood still owns its window dressings.
    start = int(m.groups[g, 2])
    end = int(m.groups[g + 1, 2]) if g + 1 < len(m.groups) else len(m.pts)
    keep = (m.base_f[:, 0] >= start) & (m.base_f[:, 0] < end)
    part = m.base_f[keep].astype("i4") - start
    assert part.min() >= 0 and part.max() < end - start
    m.push(m.pts[start:end][:, [0, 2, 1]] + [x, z, lift], part, offset + m.base_c[keep].astype("i"))
    m.meta["replaceBase"] = g
    l, a, b = walls[0]
    angle = math.degrees(atan2(b[1] - a[1], -(b[0] - a[0])))
    m.focus(x, z, max(52, min(740, max(width * 1.58, peak * 2.1))), peak * 0.4, angle + 22, 63)
    m.meta.update(
        type="outline",
        primary=g,
        footprint=meta[11],
        mappedName=meta[10],
        className=meta[7],
        hasHeight=bool(meta[2] or meta[4]),
        area=round(float(poly.area), 1),
    )
    return True


def landscape(m):
    # Find the most characteristic ridge/shore habitat close to the actual representative point.
    s = m.r
    n = m.art["cells"]
    half = m.art["half"]
    cat = np.frombuffer(
        zlib.decompress(Path(f"data/raw/atelier/land/{m.id}.z").read_bytes()), "u1"
    ).reshape(n, n)
    size = min(1250, half * 0.62, s["half"] * 0.66)
    step = 2 * size / 116
    u = np.linspace(-size, size, 117)
    x, z = np.meshgrid(u, u)
    ids = np.rint((u / half + 1) * 0.5 * (n - 1)).astype("i")
    land = cat[np.ix_(ids, ids)]
    h = m.sample(x, z)
    dz, dx = np.gradient(h, step)
    slope = np.hypot(dx, dz)
    shore = nd.maximum_filter(land == 80, 3) & (land != 80)
    cliff = h - nd.gaussian_filter(h, 2.4)
    weights = (slope * 5 + np.abs(cliff) / 9 + shore * 2 + 0.025) * (1.0 - np.hypot(x, z) / size)
    weights[h <= 0] = 0
    ripple = np.count_nonzero(h > 0.3) < 100 or np.mean(land == 80) > 0.91
    if ripple:
        # Overlay fine foam bars along *actual bathymetric contours*, never create imaginary islands.
        width = min(1850, s["half"] * 0.39)
        n0 = len(m.grid)
        grid = nd.map_coordinates(
            m.grid,
            [(z / s["half"] + 1) * (n0 - 1) / 2, (x / s["half"] + 1) * (n0 - 1) / 2],
            order=1,
            mode="nearest",
        )
        dz, dx = np.gradient(grid)
        sy = np.hypot(dz, dx)
        ids = np.argsort(
            (
                (sy + 0.07)
                * np.fromiter((m.rng.random() for _ in range(len(u) ** 2)), float).reshape(grid.shape)
                * np.maximum(0, 1 - np.hypot(x, z) / size)
            ).ravel()
        )[-220:]
        for i in ids:
            j, k = divmod(int(i), 117)
            xx, zz = x[j, k], z[j, k]
            a = atan2(dx[j, k], -dz[j, k])
            l = step * m.rng.uniform(0.3, 0.93)
            v, w = sin(a) * l, cos(a) * l
            m.face(
                [
                    (xx - w, zz - v, 0.42),
                    (xx + v * 0.092, zz - w * 0.092, 0.64),
                    (xx + w, zz + v, 0.48),
                    (xx - v * 0.066, zz + w * 0.066, 0.35),
                ],
                m.rng.choice([40, 41, 42]),
            )
        relief = reef_data.get(str(m.id), {})
        if "reef" in relief and "focus" in relief:
            # Strokes echo mapped reef orientation and do not purport to locate individual corals.
            cx, cz, distance, _ = relief["focus"]
            a = np.array(relief["reef"], float).reshape(n0, n0)
            vs, us = np.gradient(nd.gaussian_filter(a, 0.85))
            for _ in range(850):
                xx = cx + m.rng.uniform(-0.6, 0.6) * distance
                zz = cz + m.rng.uniform(-0.6, 0.6) * distance
                i, j = [
                    max(0, min(n0 - 1, int(round((v / s["half"] + 1) * 0.5 * (n0 - 1))))) for v in [zz, xx]
                ]
                if a[i, j] < m.rng.uniform(36, 240):
                    continue
                angle = atan2(us[i, j], -vs[i, j]) + m.rng.uniform(-0.41, 0.41)
                length = m.rng.uniform(0.003, 0.023) * distance
                u = cos(angle) * length
                v = sin(angle) * length
                m.face(
                    [
                        (xx - u, zz - v, 0.55),
                        (xx + v * 0.14, zz - u * 0.14, 0.55),
                        (xx + u, zz + v, 0.61),
                        (xx - v * 0.09, zz + u * 0.09, 0.57),
                    ],
                    m.rng.choice([40, 41, 42, 43]),
                )
            m.focus(cx, cz, distance * 0.65, 0, 21, 40)
        else:
            m.focus(0, 0, min(3000, size * 1.92), 0, 21, 52)
        m.meta.update(type="coast")
        return
    j, k = np.unravel_index(np.argmax(weights), weights.shape)
    cx, cz = x[j, k], z[j, k]
    radius = min(size * 0.37, 440)
    if abs(cx) + abs(cz) > size * 0.85:
        cx *= 0.8
        cz *= 0.8
    rng = m.rng
    count = 0
    counts = collections.Counter()
    scale = 0.97 + min(0.22, m.ai.get("roughness", 0.002) * 19)
    for y0 in range(1, 116):
        for x0 in range(1, 116):
            xx = x[y0, x0]
            zz = z[y0, x0]
            if (xx - cx) ** 2 + (zz - cz) ** 2 > radius * radius or rng.random() > 0.34:
                continue
            xx += rng.uniform(-0.37, 0.37) * step
            zz += rng.uniform(-0.37, 0.37) * step
            depth = m.ground(xx, zz)
            c = land[y0, x0]
            if depth < 0.1 or c in (50, 80):
                continue
            if count >= 255:
                break
            a = atan2(dx[y0, x0], -dz[y0, x0])
            slope0 = slope[y0, x0]
            if slope0 > 0.37 or c in (60, 70):
                frost = c == 70 or depth > 4350
                warm = s["profile"] == "ochre"
                pigment = 29 if frost else 26 if warm else 24
                l = min(14, step * 0.64) * rng.uniform(0.37, 1.17)
                high = l * scale * min(2.2, 0.42 + slope0)
                rows = []
                for elev, factor, sideways in [
                    (-l * 0.83, 1.0, 0),
                    (0.45 * high, 0.78, 0.11),
                    (0.98 * high, 0.33, 0.22),
                ]:
                    row = []
                    for j in range(6):
                        p = (j + 0.023 * (j % 3)) * pi / 3
                        along = l * cos(p) * factor
                        side = l * (sin(p) * 0.49 * factor + sideways)
                        row.append(
                            (
                                xx + along * cos(a) - side * sin(a),
                                zz + along * sin(a) + side * cos(a),
                                depth + elev + l * rng.uniform(-0.156, 0.156),
                            )
                        )
                    rows.append(row)
                m.shell(rows[:2], pigment)
                m.shell(rows[1:], min(31, pigment + 1))
                if frost:
                    m.face(rows[-1], 31)
                counts["crags"] += 1
            elif c in (10, 95):
                height = min(18, step * rng.uniform(0.42, 1.17)) * scale
                m.drum(xx, zz, depth - 2, 0.35, height * 0.88 + 2, 8, n=5)
                for c0 in range(3):
                    lean = rng.uniform(0.14, 0.26) * height
                    m.drum(
                        xx + cos(c0 * 2.1) * lean,
                        zz + sin(c0 * 2.1) * lean,
                        depth + height * 0.24,
                        lean * 1.31,
                        height * rng.uniform(0.4, 0.81),
                        rng.choice([32, 33, 37, 38]),
                        top=lean * 0.3,
                        n=6,
                    )
                counts["crowns"] += 1
            else:
                r = min(5, step * 0.16) * rng.uniform(0.54, 1.35)
                m.drum(
                    xx,
                    zz,
                    depth - r * 0.3,
                    r,
                    r * 0.92,
                    40 if c == 90 else rng.choice([34, 35, 38, 39]),
                    0.31 * r,
                    n=6,
                    ratio=0.58,
                )
                counts["brush"] += 1
            count += 1
    if not m.f:
        # No usable land-cover pixel. Draw hatching along DEM contours.
        for a, b in zip(x[::7, ::7].ravel(), z[::7, ::7].ravel()):
            level = m.ground(a, b)
            if level < 0.3:
                continue
            m.face(
                [
                    (a - step * 0.4, b, m.ground(a - step * 0.4, b) + 0.22),
                    (a, b + step * 0.08, level + 0.3),
                    (a + step * 0.4, b, m.ground(a + step * 0.4, b) + 0.22),
                ],
                27,
            )
        if not m.f:
            raise ValueError(m.id)
    m.focus(cx, cz, max(340, radius * 2.25), 0, math.degrees(atan2(-dx[j, k], -dz[j, k])) + 23, 52)
    m.meta.update(type="terrain", features=dict(counts))
