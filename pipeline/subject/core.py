"""Work in the site's projected east, south, up frame with full metre precision until the Blender pass."""

from views import *
import numpy as np, struct, random, math, collections, zlib
from math import sin, cos, pi, hypot, atan2
from shapely.geometry import Polygon
from scipy import ndimage as nd
from scipy.spatial import Delaunay

studio = load("assets/atelier/index.json")
chapters = {r["id"]: r for r in studio["rows"]}
palette = [
    "f2e3be",
    "e2c99e",
    "c5a478",
    "a98869",
    "c5b6a2",
    "d3c7ac",
    "a19182",
    "7c7161",
    "4e4440",
    "36373b",
    "42646a",
    "326e6a",
    "a54324",
    "df8951",
    "e0a84b",
    "f9d66a",
    "49525a",
    "61727b",
    "768a8d",
    "9eb1ad",
    "8b412c",
    "b25a34",
    "c87446",
    "a0715c",
    "989283",
    "71645b",
    "957552",
    "b08966",
    "d4af76",
    "d4d6ca",
    "e8ede3",
    "faf8e7",
    "276157",
    "376e40",
    "89a546",
    "748439",
    "39583a",
    "256252",
    "5b8744",
    "b6b640",
    "9bc7b5",
    "a6dede",
    "77c4bf",
    "f8ecd2",
    "edd889",
    "b79355",
    "92a39b",
    "50595c",
]


class Work:
    def __init__(self, uid, signals):
        self.id = uid
        self.r = r = records[uid]
        self.art = chapters[uid]
        self.s = load("data/raw/batch/ready/" + str(uid) + ".json")
        self.ai = signals.get(str(uid), {})
        self.rng = random.Random(uid * 37)
        self.v = []
        self.f = []
        self.c = []
        self.kind = []
        self.meta = {"id": uid, "skip": [], "depth": bool(self.ai)}
        data = gzip.decompress(Path(f"assets/editions/{uid}.gz").read_bytes())
        n, ng, nv, nf, coarse = struct.unpack_from("<5I", data, 4)
        self.grid = (
            np.frombuffer(data, dtype="<i2", count=n * n, offset=24).reshape(n, n).astype(float) * 0.25
        )
        off = 24 + 2 * n * n
        self.base_f = np.frombuffer(data, "<u4", offset=off + ng * 12 + 6 * nv, count=nf * 3).reshape(-1, 3)
        self.base_c = np.frombuffer(data, "u1", offset=off + ng * 12 + 6 * nv + 12 * nf, count=nf)
        self.groups = np.frombuffer(data, "<f4", count=ng * 3, offset=off).reshape(ng, 3)
        self.pts = np.frombuffer(data, "<i2", count=nv * 3, offset=off + ng * 12).reshape(nv, 3) / 32
        self.shapes = collections.defaultdict(list)
        for meta, loops in self.s["buildings"]:
            self.shapes[tuple(meta[:2])].append((meta, loops))
        self.override = False

    def ground(self, x, z):
        n = len(self.grid)
        s = 0.5 * (n - 1) / self.r["half"]
        u = x * s + (n - 1) * 0.5
        v = z * s + (n - 1) * 0.5
        a = max(0, min(n - 2, int(u)))
        b = max(0, min(n - 2, int(v)))
        f = u - a
        g = v - b
        return float(
            max(
                0.0,
                (1 - g) * ((1 - f) * self.grid[b, a] + f * self.grid[b, a + 1])
                + g * ((1 - f) * self.grid[b + 1, a] + f * self.grid[b + 1, a + 1]),
            )
        )

    def sample(self, x, z):
        n = len(self.grid)
        return np.maximum(
            0.0,
            nd.map_coordinates(
                self.grid,
                [(z / self.r["half"] + 1) * (n - 1) * 0.5, (x / self.r["half"] + 1) * (n - 1) * 0.5],
                order=1,
                mode="nearest",
            ),
        )

    def push(self, pts, f, c, k=6):
        n = len(self.v)
        self.v.extend(pts)
        self.f.extend(tuple(int(i) + n for i in face) for face in f)
        self.c.extend([c] * len(f) if np.isscalar(c) else c)
        self.kind.extend([k] * len(f) if np.isscalar(k) else k)

    def face(self, pts, c, k=6):
        self.push(pts, [(0, j - 1, j) for j in range(2, len(pts))], c, k)

    def shell(self, rows, c, k=6, caps=True):
        w = len(rows[0])
        fs = []
        for i in range(len(rows) - 1):
            for j in range(w):
                a = i * w + j
                b = i * w + (j + 1) % w
                fs.extend([(a, b, b + w), (b + w, a + w, a)])
        if caps:
            t = w * (len(rows) - 1)
            for j in range(2, w):
                fs.extend([(0, j, j - 1), (t, t + j - 1, t + j)])
        self.push([p for row in rows for p in row], fs, c, k)

    def box(self, x, z, y, w, d, h, c, a=0, k=6, taper=1):
        u = cos(a)
        v = sin(a)
        self.shell(
            [
                [
                    (x + (i * w * u - j * d * v) * t, z + (j * d * u + i * w * v) * t, yy)
                    for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                ]
                for yy, t in [(y, 0.5), (y + h, 0.5 * taper)]
            ],
            c,
            k,
        )

    def drum(self, x, z, y, r, h, c, top=None, n=10, a=0, ratio=1, k=6):
        if top is None:
            top = r
        self.shell(
            [
                [
                    (x + cos(2 * pi * j / n + a) * radius, z + sin(2 * pi * j / n + a) * radius * ratio, t)
                    for j in range(n)
                ]
                for radius, t in [(r, y), (max(0.035, top), y + h)]
            ],
            c,
            k,
        )

    def focus(self, x, z, d, lift, yaw=26, tilt=60):
        self.meta["focus"] = [round(float(i), 3) for i in (x, z, d, lift, yaw, tilt)]

    def bounds(self, x, z, r):
        self.meta["mask"] = [round(float(k), 2) for k in (x, z, r)]
        self.meta["skip"] = [i for i, (a, b, j) in enumerate(self.groups) if hypot(x - a, z - b) < r]

    def export(self):
        v = np.asarray(self.v, dtype="f4")
        f = np.asarray(self.f, dtype="i4")
        assert (
            np.all(np.isfinite(v))
            and len(f) == len(self.c) == len(self.kind)
            and f.min() >= 0
            and f.max() < len(v)
        ), self.id
        x, z = self.meta["focus"][:2]
        h = self.ground(x, z)
        origin = [x, z, h]
        self.meta["origin"] = origin
        self.meta["name"] = self.meta.get("name", self.s["name"])
        if self.ai:
            self.meta["planes"] = len(self.ai["planes"])
        (root / "prepared").mkdir(exist_ok=True)
        np.savez(
            root / "prepared" / f"{self.id}.npz",
            v=v,
            f=f,
            c=np.asarray(self.c, "u1"),
            k=np.asarray(self.kind, "u1"),
            grid=np.rint(self.grid * 4).astype("<i2") if self.override else np.empty(0, dtype="<i2"),
            meta=json.dumps(self.meta, ensure_ascii=False),
        )


def surface(m):
    """Fuse returned surface and terrain grids with the local DEM. Each TIN vertex is anchored in the survey CRS."""
    uid = m.id
    p = root / "survey" / f"{uid}-MNS.npz"
    g = root / "survey" / f"{uid}-MNT.npz"
    if not (p.exists() and g.exists()):
        return False
    with np.load(p) as cloud, np.load(g) as bare:
        if cloud["coverage"] < 0.25 or bare["coverage"] < 0.18:
            return False
        top = cloud["height"]
        ground = bare["height"]
        pitch = float(cloud["pitch"])
        axis = float(cloud["angle"])
        lon, lat = cloud["origin"]
        dx, dy = cloud["delta"]
        source = dict(
            crs=int(cloud["epsg"]),
            country=str(cloud["provider"]),
            pitch=pitch,
            surface=str(cloud["source"]),
            ground=str(bare["source"]),
        )
    X = (lon - m.r["x"]) * 111195 * cos(lat * pi / 180)
    Z = (m.r["y"] - lat) * 111195
    if max(abs(X), abs(Z)) > m.r["half"] * 0.7:
        return False
    if np.isnan(ground).any():
        ground = ground[
            tuple(
                nd.distance_transform_edt(~np.isfinite(ground), return_distances=False, return_indices=True)
            )
        ]
    n = len(top)
    u, v = cos(axis), sin(axis)
    radius = 132 if uid in (80, 83, 345, 818, 600, 933, 228) else 100
    if uid in (965, 1683, 230, 867):
        radius = 60
    # Resample local ground elevation, retaining the previous DEM on a wide blending collar.
    q = np.linspace(-m.r["half"], m.r["half"], len(m.grid))
    ex, sz = np.meshgrid(q - X, q - Z)
    ix = (ex * u + sz * v - dx) / pitch + (n - 1) * 0.5
    iy = (-ex * v + sz * u + dy) / pitch + (n - 1) * 0.5
    patch = nd.map_coordinates(ground, [iy, ix], order=1, mode="nearest")
    weight = np.clip((pitch * n * 0.5 - np.maximum(abs(ex), abs(sz)) - 8) / 34, 0, 1)
    m.grid = np.round((m.grid + (patch - m.grid) * weight * weight * (3 - 2 * weight)) * 4) / 4
    m.override = True
    h = nd.median_filter(np.nan_to_num(top - ground, nan=0.0), size=3)
    # Suppress vegetation using the land mask and roof roughness. Retain narrow spires.
    t = (np.arange(n) - (n - 1) * 0.5) * pitch
    a, b = np.meshgrid(t + dx, t - dy)
    x = X + u * a - v * b
    z = Z + v * a + u * b
    cover = np.frombuffer(
        zlib.decompress(Path(f"data/raw/atelier/land/{uid}.z").read_bytes()), "u1"
    ).reshape((m.art["cells"],) * 2)
    idx = lambda a: (
        np.rint((a / m.art["half"] + 1) * 0.5 * (len(cover) - 1)).clip(0, len(cover) - 1).astype("i")
    )
    land = cover[idx(z), idx(x)]
    stable = abs(nd.gaussian_filter(h, 2) - h) < 1.6
    volume = (h > 2.7) & (h < 230) & ((land == 50) | ((land != 10) & stable) | (h > 32))
    volume = nd.binary_closing(volume, iterations=2)
    label, count = nd.label(volume)
    solid = volume & (np.bincount(label.ravel())[label] > 50)
    ring = np.hypot(a, b)
    solid &= ring < radius + 6
    # Mask only where there are sufficient roof samples. Natural scenes use a ground mesh instead.
    m.meta["survey"] = source
    if uid in (344, 1569):
        return False
    if solid.sum() < 640 or m.s["cat"] == "N":
        return False
    roof = nd.median_filter(h, 3)
    roof = np.where(solid, np.maximum(2.0, roof) * np.clip((radius + 6 - ring) / 6, 0, 1), 0.0)
    water = nd.binary_dilation(solid, iterations=2)
    outline = (nd.maximum_filter(roof, 3) - nd.minimum_filter(roof, 3)) > 1.4
    # Preserve silhouettes and ridge lines; decimate nearly-flat roof sections.
    rows, cols = np.indices(roof.shape)
    features = (
        (outline & ((rows + cols) % 2 == 0))
        | ((rows % 4 == 0) & (cols % 4 == 0))
        | (solid & (roof > 7) & (roof == nd.maximum_filter(roof, 13)) & ((rows + cols) % 3 == 0))
    )
    where = np.flatnonzero(water & features)
    if len(where) > 28500:
        where = where[np.linspace(0, len(where) - 1, 28500).astype(int)]
    xs = x.ravel()[where]
    zs = z.ravel()[where]
    alt = roof.ravel()[where]
    datum = m.sample(xs, zs)
    ys = datum + np.where(alt > 0.2, alt, -1.25)
    pts = np.stack([xs, zs, ys], axis=1)
    tri = Delaunay(pts[:, :2]).simplices
    q = pts[tri]
    trim = (
        (np.ptp(q[:, :, 0], axis=1) < 5.2) & (np.ptp(q[:, :, 1], axis=1) < 5.2) & (alt[tri].max(axis=1) > 1)
    )
    tri = tri[trim]
    q = pts[tri]
    if len(tri) < 80:
        return False
    normal = np.cross(q[:, 2] - q[:, 0], q[:, 1] - q[:, 0])
    light = np.abs(normal[:, 2]) / np.maximum(np.linalg.norm(normal, axis=1), 1e-6)
    steep = light < 0.51
    roofcolour = 17 if uid not in (164, 1337, 345, 163, 228, 867, 818, 965, 1349) else 22
    marker = np.where(steep, 1, np.where(light > 0.98, 18, roofcolour))
    # Do not fabricate a building where a fixture footprint only grazes this survey.
    m.push(pts, tri, marker, np.where(steep, 7, 8))
    m.bounds(X, Z, radius)
    m.meta.update(type="scan", samples=int(solid.sum()), tops=round(float(alt.max()), 1))
    m.focus(
        X,
        Z,
        245 if uid in (80, 83, 345) else 235 if uid == 601 else radius * 1.86,
        min(58, np.percentile(alt, 98) * 0.53),
        {80: -31, 83: 99, 601: -47, 162: -65}.get(uid, 27),
        62,
    )
    return True
