"""Blender background build. Run from the repository root after prepare.py."""

from pathlib import Path
from math import sin, cos, pi, hypot, sqrt, atan2
import sys, hashlib, bpy, struct, json, gzip, numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
src = Path("data/raw/batch/ready")
dest = Path("assets/editions")
dest.mkdir(exist_ok=True)
selection = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
examples = {439, 668, 547, 75, 274, 395, 640, 292, 154, 880, 357, 1418, 637, 83, 326}
rad = {
    p[0]: p[11]
    for p in json.loads(Path("src/engine/pieces.json").read_text(encoding="utf-8-sig"))
    if p[0]
}
rad.update({483: 46, 404: 42, 166: 96, 881: 42, 252: 86, 426: 16, 86: 230, 438: 28})
# Separate palettes for plaster, brick, stone, painted roofs and natural outcrop.
colors = [
    "eddcb6",
    "dfc9a3",
    "fff2cd",
    "b79568",
    "d49a63",
    "dfb392",
    "d2c4a8",
    "c8704c",
    "aa4c31",
    "d27a45",
    "e3983c",
    "737371",
    "536369",
    "566e61",
    "aa9977",
    "dfd8bc",
    "c2d6d1",
    "acc3c1",
    "f4e0b1",
    "f5dec0",
    "b7412b",
    "e6a62a",
    "515344",
    "895637",
    "70685f",
    "af9673",
    "c99778",
    "ad7657",
    "826455",
    "ebe2cd",
    "9b8771",
    "deb391",
    "bcc6cc",
    "766658",
    "eeeeec",
    "7f8056",
]
mats = []
for i, hexcode in enumerate(colors):
    mat = bpy.data.materials.new("Wash_%02d_%s" % (i, hexcode))
    mat.diffuse_color = tuple((v / 255) ** 2.2 for v in bytes.fromhex(hexcode)) + (1.0,)
    mats.append(mat)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"


def layer(name, verts, faces, paint, offset, collection):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", np.asarray(paint, dtype=np.int32))
    if mesh.validate(verbose=False):
        raise ValueError("Invalid geometry " + name)
    mesh.update()
    if collection:
        o = bpy.data.objects.new(name, mesh)
        collection.objects.link(o)
        o.location.x = offset
    return mesh


def region(s):
    i = s["uid"]
    if s.get("bathy"):
        return "marine"
    if i in [75, 326, 357, 447, 1430, 712, 715, 1340]:
        return "ochre"
    if i in [547, 640, 637, 638, 437, 455, 779, 357, 672, 1083, 1693, 1414]:
        return "granite"
    if i in [120, 1418, 1237, 1179, 1037]:
        return "alpine"
    if any(w in s["en"].lower() for w in ["island", "reef", "lagoon", "marine", "bay"]):
        return "coast"
    if s["cat"] == "C":
        return "city"
    if s.get("iso") in ["DZ", "AE", "SA", "EG", "NE", "OM", "JO", "NA", "TD", "TN"]:
        return "ochre"
    if abs(s["lat"]) < 24:
        return "tropical"
    return "temperate"


def bake(s):
    i = s["uid"]
    tag = "WH_%04d" % i
    n = s["width"]
    span = s["half"]
    profile = region(s)
    offset = 0
    keep = i in examples or bool(selection)
    col = None
    if keep:
        col = bpy.data.collections.new(tag + "_" + s["name"][:24])
        scene.collection.children.link(col)
        col["geographic_origin"] = [s["lon"], s["lat"]]
        col["units"] = "metres, X east, Y north, Z up"
        offset = 18000 * len(scene.collection.children)
    h = np.fromfile(src / (str(i) + ".height"), dtype="<i2").reshape(n, n).astype(np.float32) / 4.0
    step = 2 * span / (n - 1)
    # Sculpt sharper watershed shoulders. Never alter the raw measurement layer.
    bl = (h[:-2, 1:-1] + h[2:, 1:-1] + h[1:-1, :-2] + h[1:-1, 2:]) * 0.25
    h[1:-1, 1:-1] += np.clip((h[1:-1, 1:-1] - bl) * (0.68 if profile == "granite" else 0.31), -7, 7)
    dy, dx = np.gradient(h, step)
    steep = np.hypot(dx, dy)
    z = np.arange(n * n, dtype=np.int32).reshape(n, n)[:-1, :-1].reshape(-1)
    faces = np.stack((z, z + n, z + n + 1, z + 1), axis=-1)
    xy = np.linspace(-span, span, n)
    xx, yy = np.meshgrid(xy, -xy)
    xyz = np.stack((xx, yy, h), axis=-1).reshape(-1, 3)
    surface = np.where(h <= 0, 17, np.where(steep > 0.4, 24, 35))[:-1, :-1].reshape(-1)
    grid = layer("SM_" + tag + "_Relief_LOD0", xyz.tolist(), faces.tolist(), surface, offset, col)
    loc = np.empty((n * n, 3), dtype=np.float32)
    grid.vertices.foreach_get("co", loc.reshape(-1))
    terrain = np.clip(np.rint(loc[:, 2] * 4), -32768, 32767).astype("<i2").tobytes()
    if not col:
        bpy.data.meshes.remove(grid)
    vs = []
    fs = []
    paints = []
    details = []
    groups = []

    def ground(x, y):
        fx = max(0, min(n - 1.01, (x + span) / step))
        fy = max(0, min(n - 1.01, (y + span) / step))
        a = int(fx)
        b = int(fy)
        u = fx - a
        v = fy - b
        return float(
            (1 - v) * (h[b, a] * (1 - u) + h[b, a + 1] * u)
            + v * (h[b + 1, a] * (1 - u) + h[b + 1, a + 1] * u)
        )

    def start(x, y):
        groups.append([round(x, 2), round(y, 2), len(vs)])

    def vertex(x, y, height):
        vs.append((x, -y, height + base))
        return len(vs) - 1

    def face(a, b, c, color, fine=False):
        if a == b or b == c or a == c:
            return
        fs.append((a, b, c))
        paints.append(color)
        details.append(fine)

    def join(low, high, ink, fine=False):
        for j, m in enumerate(low):
            face(low[j - 1], m, high[j], ink, fine)
            face(low[j - 1], high[j], high[j - 1], ink, fine)

    def ring(loop, z):
        return [vertex(x, y, z) for x, y in loop]

    def cap(loops, idx, tone):
        if len(loops) == 1 and len(idx) == 4:
            face(idx[0], idx[1], idx[2], tone)
            face(idx[0], idx[2], idx[3], tone)
            return
        triangles = tessellate_polygon([[Vector((x, -y, 0)) for x, y in loop] for loop in loops])
        for a, b, c in triangles:
            face(idx[a], idx[b], idx[c], tone)

    def scaled(loop, cx, cy, r):
        return [(cx + (x - cx) * r, cy + (y - cy) * r) for x, y in loop]

    def scale_ring(loop, z, k):
        return ring(scaled(loop, x, y, k), z)

    def make_roof(loop, last, z, rise, shape, tone):
        if shape in ["dome", "onion", "conical", "pyramidal", "spire", "cone"]:
            curve = {
                "dome": [(0.39, 0.92), (0.76, 0.65), (0.94, 0.34)],
                "onion": [(0.28, 1.14), (0.55, 0.92), (0.82, 0.3)],
            }.get(shape, [])
            for dz, sz in curve:
                top = scale_ring(loop, z + dz * rise, sz)
                join(last, top, tone)
                last = top
            apex = vertex(x, y, z + rise)
            for k, m in enumerate(last):
                face(last[k - 1], m, apex, tone)
        elif len(loop) == 4:
            q = (
                0
                if hypot(loop[1][0] - loop[0][0], loop[1][1] - loop[0][1])
                >= hypot(loop[2][0] - loop[1][0], loop[2][1] - loop[1][1])
                else 1
            )
            a, b, c, d = last[q:] + last[:q]
            l, m, u, v = loop[q:] + loop[:q]

            def peak(t):
                return vertex(
                    *[((l[j] + v[j]) * (1 - t) + (m[j] + u[j]) * t) * 0.5 for j in range(2)], z + rise
                )

            f = 0.013 if shape == "gabled" else 0.22
            p = peak(f)
            r = peak(1 - f)
            for tri in [(a, b, r), (a, r, p), (b, c, r), (c, d, p), (c, p, r), (d, a, p)]:
                face(*tri, tone)
        else:
            cap([loop], last, tone)

    count = known = roofCount = stones = 0
    focus = None
    best = -1e9
    iso = s.get("iso") or ""
    ruins = i in [274, 404, 483, 86, 326, 715, 373, 668, 87, 517, 829, 241, 364]
    temple = i in [439, 880, 881, 1334, 1714, 661, 660, 688, 707, 1004, 1113, 438, 1278]
    for meta, loops in s["buildings"]:
        x, y, ht, bt, floors, shape, rh, kind, roof, facade, name, uuid, source = meta
        dist = hypot(x, y)
        if dist < rad.get(i, 0) or i in (91, 600) or (i == 438 and "楼" in name):
            continue
        if i == 86 and ("Pyramid" in name or "Sphinx" in name):
            continue
        if bt > ht and ht:
            continue
        outer = loops[0]
        xx0, yy0 = zip(*outer)
        wide = max(xx0) - min(xx0)
        deep = max(yy0) - min(yy0)
        span0 = min(wide, deep)
        if span0 < 0.7:
            continue
        seed = int(uuid[:6], 16) % 19
        old = not ht and not floors
        if not old:
            known += 1
        if shape:
            roofCount += 1
        high = ht or floors * 3.05 or (3.9 if ruins else 6.2 if temple else 5.2 + seed % 3 * 2.25)
        high = min(850, max(bt + 0.22, high))
        if bt >= high:
            continue
        base = ground(x, y)
        start(x, y)
        count += 1
        wall = seed % 7
        if temple:
            wall = 20 if i not in [661, 660, 688, 707] else 2
        if ruins:
            wall = 25 + seed % 3
        if high > 52 or "glass" in facade:
            wall = 16 + seed % 2
        warm = iso in [
            "ES",
            "IT",
            "PT",
            "GR",
            "DE",
            "FR",
            "HU",
            "AT",
            "HR",
            "CZ",
            "CH",
            "SI",
            "MX",
            "PL",
            "BR",
            "PE",
            "RO",
            "RS",
        ]
        tone = 7 + seed % 3 if warm else 11 + seed % 5
        if "red" in roof or "tile" in roof:
            tone = 8
        if "slate" in roof or "grey" in roof:
            tone = 12
        if "copper" in roof or "green" in roof:
            tone = 13
        if high > 41:
            tone = 15
        if temple:
            tone = 21 if i in [439, 880, 1714, 707, 1004] else 12
        if ruins:
            tone = 30 if i != 274 else 25
        tower = kind in ["tower", "bell_tower", "minaret", "steeple"]
        if not shape:
            shape = (
                "spire"
                if tower
                else (
                    "hipped"
                    if high < 29
                    and len(outer) == 4
                    and (
                        temple or (warm and seed % 4) or iso in ["GB", "CN", "JP", "KR", "BE", "NL", "LA"]
                    )
                    and not ruins
                    else "flat"
                )
            )
        sculpt = len(loops) == 1 and (
            shape in ["dome", "onion", "pyramidal", "conical", "cone", "spire"]
            or (len(outer) == 4 and shape in ["hipped", "gabled", "half_hipped", "mansard", "gambrel"])
        )
        rise = 0
        if sculpt:
            rise = min(
                high - bt - 0.11,
                rh or min(10, span0 * (0.47 if shape in ["onion", "dome", "spire"] else 0.21)),
            )
            if old:
                high += max(0, rise * 0.54)
        eave = high - rise
        top = []
        for loop in loops:
            lip = ring(loop, eave)
            top.extend(lip)
            join(ring(loop, bt if bt > 0.01 else -min(36, 4 + max(wide, deep) * 0.19)), lip, wall)
        if sculpt:
            ext = min(1.14, 1 + (0.98 if temple else 0.44) / max(2, span0))
            rim = scale_ring(outer, eave, ext)
            join(top, rim, tone)
            make_roof(scaled(outer, x, y, ext), rim, eave, rise, shape, tone)
        else:
            cap(loops, top, tone)
        if bt == 0 and high > 3.2 and len(outer) <= 35 and not ruins:
            # Projecting cornice and matching gable shadow, removed at long range.
            for h0 in ([eave - 0.33, eave * 0.54] if temple and eave > 5 else [eave - 0.33]):
                k = min(1.13, 1 + 0.56 / max(span0, 2))
                ledge = scale_ring(outer, h0, k)
                join(ledge, scale_ring(outer, h0 + 0.29, k), tone if temple else 18, True)
                join(ledge, ring(outer, h0 + 0.29), tone, True)
        score = (
            10 * math_log(1 + min(9000, wide * deep))
            + min(high, 65) * 0.24
            + (28 if name else 0)
            - dist * 0.37
        )
        if score > best and max(wide, deep) < 260 and bt < 2:
            best = score
            focus = [x, y, round(max(82, min(530, 2.45 * max(wide, deep, high)))), round(high * 0.32, 1)]
    # Small cut-stone faces are placed only along relief the DEM identifies as steep.
    if profile != "marine" and not temple:
        rng = np.random.default_rng(i)
        rr = xx**2 + yy**2
        valid = (steep > (0.33 if profile == "granite" else 0.47)) & (h > 36) & (rr < (span * 0.78) ** 2)
        if count:
            valid &= rr > max(255, s["radius"]) ** 2
        idx = np.flatnonzero(valid)
        if len(idx):
            weights = steep.ravel()[idx] ** 2
            selected = rng.choice(
                idx,
                size=min(len(idx), 255 if s["cat"] != "C" else 67),
                replace=False,
                p=weights / weights.sum(),
            )
            for j in selected:
                y0, x0 = divmod(int(j), n)
                x = float(xx[y0, x0])
                y = float(-yy[y0, x0])
                if hypot(x, y) < rad.get(i, 0) + step:
                    continue
                base = ground(x, y)
                start(x, y)
                stones += 1
                pitch = steep[y0, x0]
                a = atan2(dy[y0, x0], dx[y0, x0])
                width = step * rng.uniform(0.20, 0.56)
                size = width * min(1.8, pitch) * (0.84 if profile != "granite" else 1.94)
                if profile == "ochre":
                    size *= 0.64
                rock = 27 if profile == "ochre" else 32 if base > 3450 else 24 + int(rng.integers(2))
                low = None
                for q, r, t in [(-1.9, 1, 0), (0.12, 0.85, 0.04), (0.77, 0.51, 0.12), (1, 0.21, 0.24)]:
                    loop = []
                    for k in range(6):
                        angle = pi * k / 3
                        m = width * (cos(angle) * r + t)
                        v = width * sin(angle) * r * 1.39
                        loop.append(
                            vertex(
                                x + m * cos(a) - v * sin(a),
                                y + m * sin(a) + v * cos(a),
                                q * size + m * min(pitch, 1.22) + width * rng.uniform(-0.15, 0.11),
                            )
                        )
                    if low:
                        join(low, loop, rock)
                    low = loop
                for k in range(1, 5):
                    face(loop[0], loop[k], loop[k + 1], rock)
    nv = len(vs)
    if vs:
        model = layer("SM_" + tag + "_Architecture_Rocks_LOD0", vs, fs, paints, offset, col)
        xyz = np.empty(nv * 3, np.float32)
        model.vertices.foreach_get("co", xyz)
        xyz = xyz.reshape(-1, 3)[:, [0, 2, 1]].copy()
        xyz[:, 2] *= -1
        origin = np.array([u for u, v, k in groups])
        offsets = np.asarray(groups, dtype="<f4")
        lengths = np.diff(np.append(offsets[:, 2], nv)).astype("i")
        xyz[:, [0, 2]] -= np.repeat(offsets[:, :2], lengths, axis=0)
        xyz[:, 1] -= np.repeat(np.array([ground(x, y) for x, y, k in groups]), lengths)
        assert np.max(np.abs(xyz)) < 1023.98, (i, np.max(np.abs(xyz)))
        xyz = np.rint(xyz * 32).astype("<i2")
        tris = np.empty(len(fs) * 3, np.int32)
        model.loops.foreach_get("vertex_index", tris)
        tris = tris.reshape(-1, 3)
        ink = np.empty(len(fs), np.int32)
        model.polygons.foreach_get("material_index", ink)
        fine = np.asarray(details)
        order = np.r_[np.flatnonzero(~fine), np.flatnonzero(fine)]
        payload = (
            offsets.tobytes()
            + xyz.tobytes()
            + tris[order].astype("<u4").tobytes()
            + ink[order].astype("u1").tobytes()
        )
        if not col:
            bpy.data.meshes.remove(model)
    else:
        payload = b""
    hdr = struct.pack("<4sIIIII", b"EE09", n, len(groups), nv, len(fs), len(fs) - sum(details))
    blob = gzip.compress(hdr + terrain + payload, compresslevel=5, mtime=0)
    if not selection:
        dest.joinpath(f"{i}.gz").write_bytes(blob)
    return dict(
        id=i,
        x=s["lon"],
        y=s["lat"],
        profile=profile,
        r=s["radius"],
        half=span,
        n=n,
        relief=[round(float(h.min()), 1), round(float(h.max()), 1)],
        structures=count,
        elevated=known,
        roofs=roofCount,
        rocks=stones,
        detail=focus,
        triangles=len(fs),
        coarse=len(fs) - sum(details),
        bytes=len(blob),
        sha256=hashlib.sha256(blob).hexdigest(),
    )


from math import log as math_log

allrows = []
sites = json.loads(Path("data/raw/batch/sites.json").read_text(encoding="utf8"))
for p in sites:
    uid = p["uid"]
    if selection and str(uid) not in selection:
        continue
    s = json.loads((src / f"{uid}.json").read_text(encoding="utf8"))
    assert s["lon"] == p["lon"] and s["lat"] == p["lat"]
    allrows.append(bake(s))
    if len(allrows) % 50 == 0:
        print(len(allrows), uid, flush=True)
if not selection:
    assert len(allrows) == len(sites)
    dest.joinpath("index.json").write_text(
        json.dumps(
            dict(version=1, blender=bpy.app.version_string, colors=colors, records=allrows),
            separators=(",", ":"),
        ),
        encoding="utf8",
    )
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(
    filepath=str(Path("models") / ("edition-selection.blend" if selection else "edition-examples.blend"))
)
print("Complete", len(allrows), sum(r["structures"] for r in allrows), flush=True)
