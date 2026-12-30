"""Blender studio pass. Geometry is registered to the original exported group IDs."""

import bpy
from pathlib import Path
import numpy as np
import sys, struct, gzip, hashlib, zlib, math, json, random, re, collections
from math import cos, sin, pi, hypot

assert bpy.app.background
root = Path("data/raw/atelier")
out = Path("assets/atelier")
out.mkdir(exist_ok=True)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, info):
    path.write_text(json.dumps(info, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


base = load("assets/editions/index.json")
measure = load(root / "measured.json")
places = {int(p["id_no"]): p for p in load(root / "records")}
kinds = {p["id"]: p for p in load(root / "land.json")}
subjects = {p[0]: p for p in load("src/engine/pieces.json") if p[0]}
subjects.update(
    {
        i: [i, k]
        for i, k in {
            438: "badaling",
            404: "parthenon",
            483: "kukulkan",
            166: "sydney",
            881: "heaven",
            252: "taj",
            426: "bigben",
            86: "giza",
        }.items()
    }
)
palette = [
    "f9efd2",
    "ddb77f",
    "b48f61",
    "755443",
    "503a30",
    "344e54",
    "273539",
    "8aa5a3",
    "4c7673",
    "bc663c",
    "c3904d",
    "974526",
    "ba4024",
    "e9a534",
    "1f625c",
    "364d58",
    "364f26",
    "79983b",
    "9ebf59",
    "d9c764",
    "d19140",
    "7c5127",
    "498750",
    "1c574b",
    "6e9c62",
    "b1ba6a",
    "cba169",
    "b6844f",
    "b1aba0",
    "e6dfc7",
    "cfac88",
    "e5c39a",
    "8a6b4e",
    "e5d997",
    "2c5948",
    "a4c080",
    "ecd7a3",
    "41776c",
    "688578",
    "d88854",
    "bebaa5",
    "746258",
    "c4dcd6",
    "7f9e88",
    "55714b",
    "97624b",
    "bc4737",
    "b4d1d5",
]
selected = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
source = "models/edition-selection.blend" if selected else "models/edition-examples.blend"
bpy.ops.wm.open_mainfile(filepath=str(Path(source).resolve()), load_ui=False)
bpy.context.preferences.filepaths.save_version = 0
swatches = []
for j, v in enumerate(palette):
    m = bpy.data.materials.new("Atelier_%02d" % j)
    m.diffuse_color = tuple((x / 255) ** 2.2 for x in bytes.fromhex(v)) + (1.0,)
    swatches.append(m)


def grammar(s, r):
    uid = r["id"]
    txt = (s["en"] + " " + (places[uid]["short_description_en"] or "")).lower()
    if s["cat"] == "N" or (s["cat"] == "M" and not r["structures"]):
        return "nature"
    if uid in (483, 404, 274, 326, 668, 373, 86, 715, 87, 517, 829, 241, 364) or re.search(
        "archaeological site|archaeological remains|prehistoric|petroglyph|rock art|necropolis|ancient ruins|fossil site",
        txt,
    ):
        return "ruins"
    if s.get("iso") in ("JP", "CN", "KR", "KP", "VN") and re.search(
        "shrine|temple|pagoda|palace|traditional|imperial|fortification|monaster|buddhist|castle|garden",
        txt,
    ):
        return "timber"
    if re.search(
        "islamic|mosque|medina |moorish|mughal|madrasa|mausoleum|ottoman|persian|minaret|hindu|indian temple",
        txt,
    ):
        return "arcade"
    if re.search(
        "gothic|cathedral|basilica|abbey|romanesque|cloister|medieval church|belfr|convent|monastery", txt
    ):
        return "tracery"
    if re.search("citadel|military|rampart|fortress|fortified|defensive|fortification|walled city", txt):
        return "masonry"
    if re.search(
        "baroque|renaissance|colonial|royal palace|neo-classical|classical|palladio|palaces", txt
    ):
        return "classical"
    if re.search("industrial|mining|factories|workshops|railway|modernist|modern architecture", txt):
        return "industrial"
    return "town"


def bake(r):
    uid = r["id"]
    id = str(uid)
    s = load("data/raw/batch/ready/" + id + ".json")
    spec = grammar(s, r)
    info = kinds[uid]
    profile = r["profile"]
    photo = measure.get(id)
    if uid in subjects:
        photo = measure.get(subjects[uid][1], photo)
    mask = zlib.decompress((root / "land" / (id + ".z")).read_bytes())
    n = info["size"]
    half = info["half"]
    land = np.frombuffer(mask, dtype="u1").reshape(n, n)
    raw = gzip.decompress(Path("assets/editions/" + id + ".gz").read_bytes())
    hsize, ng, nv, nf = struct.unpack_from("<4I", raw, 4)
    dem = (
        np.frombuffer(raw, dtype="<i2", offset=24, count=hsize * hsize)
        .reshape(hsize, hsize)
        .astype(float)
        / 4
    )
    scale = (hsize - 1) / (r["half"] * 2)

    def ground(x, z):
        a = (x + r["half"]) * scale
        b = (z + r["half"]) * scale
        i = max(0, min(hsize - 2, int(a)))
        j = max(0, min(hsize - 2, int(b)))
        u = a - i
        v = b - j
        return float(
            (1 - v) * (dem[j, i] * (1 - u) + dem[j, i + 1] * u)
            + v * (dem[j + 1, i] * (1 - u) + dem[j + 1, i + 1] * u)
        )

    offset = 24 + 2 * hsize * hsize
    centers = np.frombuffer(raw, dtype="<f4", offset=offset, count=ng * 3).reshape(ng, 3)
    xyz = np.frombuffer(raw, dtype="<i2", offset=offset + 12 * ng, count=nv * 3).reshape(nv, 3)
    shapeIndex = collections.defaultdict(list)
    for meta, loops in s["buildings"]:
        shapeIndex[tuple(meta[:2])].append((meta, loops))
    V = []
    F = []
    C = []
    G = []
    details = []
    landforms = 0

    def point(x, z, y):
        V.append((x, -z, level + y))
        return len(V) - 1

    def tri(a, b, c, k):
        F.append((a, b, c))
        C.append(k)

    def quad(a, b, c, d, k):
        tri(a, b, c, k)
        tri(c, d, a, k)

    def strip(row, top, k):
        for j in range(len(row)):
            quad(row[j - 1], row[j], top[j], top[j - 1], k)

    def cap(row, k):
        for j in range(2, len(row)):
            tri(row[0], row[j - 1], row[j], k)

    def group(x, z, key):
        G.append((x, z, len(V), key))

    def poly(cx, cz, y0, height, radius, k, num=6, ratio=0.65, az=0, elong=1, tx=0, tz=0):
        rings = []
        for rr, y, a, b in ((radius, y0, cx, cz), (radius * ratio, y0 + height, cx + tx, cz + tz)):
            row = []
            for j in range(num):
                v = 2 * pi * j / num
                u = cos(v) * rr
                w = sin(v) * rr * elong
                row.append(point(a + u * cos(az) - w * sin(az), b + u * sin(az) + w * cos(az), y))
            rings.append(row)
        strip(*rings, k)
        cap(rings[1], k)

    rng = random.Random(uid * 509)
    blocks = 0
    openings = 0
    cornices = 0
    cadence = 1.0
    if photo and photo["pattern"]:
        cadence = max(0.85, min(1.21, 1.08 - (photo["bays"][0] - 9) * 0.014))
    # Build projecting reveals, ledges, trim and shutters along actual exterior edges.
    priority = []
    for g, (xx, zz, k) in enumerate(centers[: r["structures"]]):
        x, z = round(float(xx), 2), round(float(zz), 2)
        opts = shapeIndex[(x, z)]
        if not opts:
            continue
        end = int(centers[g + 1, 2]) if g + 1 < ng else nv
        vertices = xyz[int(k) : end].astype(float) / 32
        if not len(vertices) or min(vertices[:, 1]) > 0:
            continue
        meta, loops = min(opts, key=lambda o: abs((o[0][2] or 0) - max(vertices[:, 1])))
        edge = loops[0]
        if len(edge) < 3:
            continue
        y = vertices[0][1]
        if y <= 2.7 or y > 109:
            continue
        focus = r["detail"] and abs(x - r["detail"][0]) < 0.05 and abs(z - r["detail"][1]) < 0.05
        priority.append((-1 if focus else hypot(x, z), g, x, z, edge, float(y), meta))
    for distance, g, x, z, edge, y, meta in sorted(priority):
        if blocks >= 13 or len(F) > 12900:
            break
        # Shapely exterior is CCW in the east/south plane. Outward is the right normal.
        edges = []
        for (x0, z0), (x1, z1) in zip(edge, edge[1:] + edge[:1]):
            length = hypot(x1 - x0, z1 - z0)
            if length > 2.25:
                edges.append((length, x0, z0, x1, z1))
        if not edges:
            continue
        group(x, z, g)
        details.append(g)
        blocks += 1
        level = ground(x, z)
        floors = min(
            20,
            max(
                1,
                (
                    round(meta[4])
                    if meta[4]
                    else round(y / (4.35 if spec in ("tracery", "arcade", "classical") else 3.32))
                ),
            ),
        )
        floors = min(floors, max(1, int(y / 2.42)))
        ht = y / floors
        for L, x0, z0, x1, z1 in sorted(edges, reverse=True)[:12]:
            if len(F) > 18000:
                break
            ux = (x1 - x0) / L
            uz = (z1 - z0) / L

            def at(u, d, v):
                return point(x0 + u * ux + d * uz, z0 + u * uz - d * ux, v)

            def panel(a, b, low, high, d, k):
                quad(at(a, d, low), at(b, d, low), at(b, d, high), at(a, d, high), k)

            def bar(a, b, low, high, d, k):
                i, j, l, m = [at(u, d, v) for u, v in ((a, low), (b, low), (b, high), (a, high))]
                o, p, q, t = [at(u, 0.012, v) for u, v in ((a, low), (b, low), (b, high), (a, high))]
                quad(i, j, l, m, k)
                quad(m, l, q, t, k)
                quad(i, o, p, j, k)
                quad(i, m, t, o, k)
                quad(l, j, p, q, k)

            if spec == "ruins":
                bar(0, L, y - 0.26, y + 0.03, 0.13, 2 if uid % 2 else 1)
                if L > 6:
                    panel(0.1, L - 0.1, y * 0.52, y * 0.52 + 0.13, 0.065, 3)
                continue
            timber = spec == "timber"
            pointed = spec in ("tracery", "arcade")
            trim = 13 if timber else 2 if spec in ("arcade", "masonry") else 0
            bar(-0.05, L + 0.05, y - 0.47, y - 0.29, 0.22, 14 if timber else 1)
            bar(0, 0.25, -0.17, y - 0.34, 0.15, 11 if timber else 1)
            cornices += 1
            count = max(1, min(23, round(L / ((3.82 if pointed else 3.16) * cadence))))
            unit = L / count
            window = min(1.72, 0.52 * unit)
            for floor in range(min(7, floors)):
                if len(F) > 18150:
                    break
                v = ht * floor
                if floor:
                    bar(0, L, v - 0.09, v + 0.085, 0.12, trim)
                elif timber:
                    bar(0, L, 0.02, 0.34, 0.41, 0)
                if len(F) > 12900 and blocks > 1:
                    break
                for j in range(count):
                    if len(F) > 18150:
                        break
                    openings += 1
                    c = unit * (j + 0.5)
                    door = floor == 0 and j == count // 2
                    w = window * (0.6 if door else 0.5)
                    a, b = c - w, c + w
                    bottom = v + (0.03 if door else ht * 0.24)
                    top = v + min(ht * 0.8, 3.54)
                    dark = 4 if door else 5 if timber or spec == "industrial" else 6
                    arch = pointed or (door and spec == "classical")
                    if arch:
                        rise = min(w * 1.17, (top - bottom) * 0.47)
                        top -= rise
                        prev = None
                        apex = at(c, 0.06, top - 0.02)
                        for q in range(9):
                            t = pi * q / 8
                            u = cos(t) * w
                            v2 = sin(t) * rise
                            if spec == "tracery":
                                v2 *= 1 - 0.35 * abs(cos(t))
                            ins = at(c + u, 0.06, top + v2)
                            ext = at(c + u * 1.19, 0.146, top + v2 * 1.18)
                            if prev:
                                tri(prev[0], ins, apex, dark)
                                quad(prev[0], prev[1], ext, ins, trim if q % 2 or spec != "arcade" else 9)
                            prev = (ins, ext)
                    else:
                        panel(a - 0.12, b + 0.12, top - 0.01, top + 0.16, 0.17, trim)
                    panel(a, b, bottom, top, 0.055, dark)
                    if not door:
                        panel(c - 0.05, c + 0.05, bottom, top, 0.1, 1 if not timber else 11)
                        panel(
                            a,
                            b,
                            top - (top - bottom) * 0.35 - 0.04,
                            top - (top - bottom) * 0.35 + 0.04,
                            0.107,
                            1 if not timber else 12,
                        )
                    bar(a - 0.12, b + 0.12, bottom - 0.09, bottom + 0.08, 0.25, trim)
                    if door or timber or pointed or spec == "classical":
                        for j0 in (a - 0.09, b + 0.09):
                            bar(j0 - 0.09, j0 + 0.09, bottom, top + 0.02, 0.205, 12 if timber else trim)
                            if pointed:
                                panel(j0 - 0.19, j0 + 0.19, top - 0.13, top + 0.08, 0.237, 0)
                    elif spec == "town" and floors <= 4 and unit > 2.6:
                        for j0 in [a - 0.22, b + 0.22]:
                            panel(j0 - 0.16, j0 + 0.16, bottom, top, 0.11, 8 if g % 3 else 11)
                    if spec == "classical" and floor == 1:
                        bar(a - 0.21, b + 0.21, bottom - 0.19, bottom + 0.01, 0.69, 0)
                        panel(a - 0.22, b + 0.22, bottom + 0.57, bottom + 0.65, 0.67, 4)
                        for u in np.linspace(a - 0.18, b + 0.18, 7):
                            panel(u - 0.035, u + 0.035, bottom, bottom + 0.6, 0.67, 4)
                    if timber:
                        bar(a - 0.19, b + 0.19, top + 0.11, top + 0.32, 0.4, 14)
                        panel(c - 0.24, c + 0.24, top + 0.1, top + 0.29, 0.42, 13)
    facadeTris = len(F)
    # Anchor local brush, marshes, exposed blocks and rock crests to detected cover.
    # Leave buildings, water bodies and the mapped subject footprint clear.
    forms = collections.Counter()
    shore = False
    pick = (land > 0) & (land != 50) & (land != 80)
    dist = min(half * 0.76, 1900 if s["cat"] != "C" else 810)
    spacing = 2 * half / (n - 1)
    q = np.linspace(-half, half, n)
    rr = q[:, None] ** 2 + q[None, :] ** 2
    pad = max(
        subjects[uid][11] if uid in subjects and len(subjects[uid]) > 11 else 0,
        r["r"] if r["structures"] else 32,
    )
    pick &= (rr > pad**2) & (rr < dist**2)
    valid = np.flatnonzero(pick)
    total = min(len(valid), 155 if s["cat"] != "C" else 46)
    if total:
        chosen = np.random.default_rng(uid).choice(valid, total, replace=False)
        for idx in chosen:
            j, k = divmod(int(idx), n)
            cell = int(land[j, k])
            x, z = q[k], q[j]
            level = ground(x, z)
            if level < 1.2:
                continue
            w = rng.uniform(0.73, 1.9)
            group(x, z, 65535)
            landforms += 1
            if cell == 60 or cell in (70, 100):
                forms["crags"] += 1
                az = math.atan2(
                    ground(x, z + 12) - ground(x, z - 12), ground(x + 12, z) - ground(x - 12, z)
                )
                tint = 27 if profile == "ochre" else 42 if cell == 70 else 28
                for u in range(3):
                    a = w * (2.35 - u * 0.62)
                    poly(
                        x + u * 2,
                        z + u * 0.8,
                        -a * 1.34,
                        a * rng.uniform(1.6, 2.2),
                        a,
                        tint,
                        5,
                        0.5,
                        az,
                        1.4,
                        0.5,
                        0,
                    )
            elif cell in (10, 95) and s["cat"] != "C":
                forms["groves"] += 1
                tropical = abs(s["lat"]) < 26
                high = level > 1350 or abs(s["lat"]) > 49
                h = w * (6 if high else 5)
                poly(x, z, -2, h * 0.95 + 2, 0.19 * w, 21, 5, 0.59)
                if high and not tropical:
                    for a in range(3):
                        poly(
                            x,
                            z,
                            h * (0.23 + a * 0.21),
                            h * 0.48,
                            w * (1.86 - a * 0.32),
                            [23, 22, 37][a],
                            8,
                            0.06,
                            0.5 * a,
                        )
                else:
                    for a in range(4):
                        az = a * 2.18
                        poly(
                            x + cos(az) * w,
                            z + sin(az) * w,
                            h * (0.34 + 0.09 * a),
                            w * 2.18,
                            w * (2.21 if tropical else 1.73),
                            [34, 22, 44, 24][a],
                            7,
                            0.62,
                            az,
                            0.86,
                        )
            else:
                forms["brush"] += 1
                swatch = {30: 18, 40: 19, 20: 17, 90: 43, 95: 37, 10: 22}.get(cell, 16)
                for j0 in range(4):
                    az = j0 * 1.52
                    poly(
                        x + w * cos(az),
                        z + w * sin(az),
                        -0.69,
                        w * rng.uniform(0.58, 1.39) + 0.77,
                        0.69 * w,
                        swatch,
                        4,
                        0.29,
                        az,
                        1.46,
                    )
    # Coast / bathymetric hatch marks, not invented land or structures.
    if not F:
        reef = load("assets/editions/relief.json").get(id, {}).get("reef")
        reef = np.asarray(reef).reshape(hsize, hsize) if reef else None
        fy, fx = np.gradient(dem)
        candidates = []
        for j0 in range(3, hsize - 3):
            for i0 in range(3, hsize - 3):
                v, u = (j0 - (hsize - 1) * 0.5) / scale, (i0 - (hsize - 1) * 0.5) / scale
                if hypot(u, v) > r["half"] * 0.7 or hypot(u, v) < pad:
                    continue
                y0 = dem[j0, i0]
                if y0 > 1 and uid != 99:
                    continue
                rank = (0.35 + min(5, hypot(fx[j0, i0], fy[j0, i0]))) * rng.uniform(0.5, 1.5)
                if reef is not None:
                    rank *= 0.12 + float(reef[j0, i0]) / 92.0
                candidates.append((rank, j0, i0, u, v))
        for _, j0, i0, u, v in sorted(candidates, reverse=True)[:180]:
            level = ground(u, v)
            group(u, v, 65535)
            angle = math.atan2(fy[j0, i0], fx[j0, i0]) + pi * 0.5 + rng.uniform(-0.17, 0.17)
            length = rng.uniform(0.2, 0.64) / scale
            width = length * rng.uniform(0.034, 0.078)
            a, b = cos(angle), sin(angle)

            def wav(d, e):
                return point(u + a * d - b * e, v + b * d + a * e, max(0.22, width * 0.094))

            quad(
                wav(-length, 0),
                wav(0, width),
                wav(length, 0),
                wav(0, -width * 0.34),
                42 if rng.random() > 0.38 else 47,
            )
            forms["wavelets"] += 1
            landforms += 1
    mesh = None
    if V:
        mesh = bpy.data.meshes.new("WH_%04d_Articulations" % uid)
        mesh.from_pydata(V, [], F)
        if mesh.validate():
            raise ValueError("Mesh corrected " + id)
        for m in swatches:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", np.asarray(C, dtype=np.int32))
        coords = np.empty(len(V) * 3, dtype="<f4")
        mesh.vertices.foreach_get("co", coords)
        coords = coords.reshape(-1, 3)[:, [0, 2, 1]].copy()
        coords[:, 2] *= -1
        loc = np.array([[x, ground(x, z), z] for x, z, _, _ in G])
        steps = np.diff([g[2] for g in G] + [len(V)])
        coords -= np.repeat(loc, steps, axis=0)
        assert np.max(abs(coords)) < 1023, (uid, np.max(abs(coords)))
        faces = np.empty(len(F) * 3, dtype="<u4")
        mesh.loops.foreach_get("vertex_index", faces)
        draw = np.rint(coords * 32).astype("<i2").tobytes() + faces.tobytes() + bytes(C)
        collection = next((c for c in bpy.data.collections if c.name.startswith("WH_%04d_" % uid)), None)
        if collection:
            o = bpy.data.objects.new(mesh.name, mesh)
            o.location.x = next(iter(collection.objects)).location.x
            collection.objects.link(o)
            o["source"] = photo["url"] if photo else "Local map and surface data"
        else:
            bpy.data.meshes.remove(mesh)
    else:
        draw = b""
    payload = (
        struct.pack("<4s5I", b"ST10", n, len(G), len(V), len(F), facadeTris)
        + mask
        + b"".join(struct.pack("<ffII", *g) for g in G)
        + draw
    )
    data = gzip.compress(payload, compresslevel=4, mtime=0)
    if not selected:
        (out / (id + ".gz")).write_bytes(data)
    return dict(
        id=uid,
        type=spec,
        facades=blocks,
        openings=openings,
        ledges=cornices,
        forms=landforms,
        facetris=facadeTris,
        faces=len(F),
        paint=photo["id"] if photo else None,
        cover=sorted(int(k) for k in info["counts"] if k != "0"),
        cells=info["size"],
        half=half,
        habitat=dict(forms),
        bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )


rows = []
for r in base["records"]:
    if selected and str(r["id"]) not in selected:
        continue
    rows.append(bake(r))
    if len(rows) % 100 == 0:
        print(len(rows), flush=True)
if not selected:
    references = {
        k: {
            a: v
            for a, v in m.items()
            if a
            in [
                "wall",
                "leaf",
                "stone",
                "roof",
                "pattern",
                "bays",
                "edge",
                "bands",
                "url",
                "license",
                "author",
                "km",
                "title",
                "terms",
            ]
        }
        for k, m in measure.items()
    }
    write(
        out / "credits.json",
        {
            "usage": "Reference only. No source photographs distributed. Colour studies and heuristic edge periodicity. File page provides the original and complete attribution.",
            "sources": {
                k: {a: m.get(a) for a in ("title", "entity", "url", "license", "terms", "author")}
                for k, m in measure.items()
            },
        },
    )
    write(out / "index.json", dict(version=1, palette=palette, rows=rows, references=references))
    bpy.ops.wm.save_as_mainfile(
        filepath=str(Path("models/heritage-studio.blend").resolve()), compress=True
    )
else:
    write(root / "trial.json", rows)
    bpy.ops.wm.save_as_mainfile(
        filepath=str(Path("models/heritage-selection.blend").resolve()), compress=True
    )
print(len(rows), sum(r["faces"] for r in rows), sum(r["facades"] for r in rows))
