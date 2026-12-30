"""Produce projected, deduplicated building rings and a georeferenced height field for Blender."""

import sys, json, math, gzip, collections
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from collect import root, window, tiles, coord
from shapely import Polygon, union_all, simplify
from shapely.geometry.polygon import orient
from scipy.ndimage import map_coordinates


def height(s):
    z, step, half = window(s)
    x, y = coord(s["lon"], s["lat"], z)
    parts = list(tiles(s, "dem"))
    x0 = min(t[1] for t in parts)
    y0 = min(t[2] for t in parts)
    terrain = np.empty(
        ((max(t[2] for t in parts) - y0 + 1) * 256, (max(t[1] for t in parts) - x0 + 1) * 256), np.float32
    )
    for z, i, j in parts:
        img = root / "dem" / f"{z}-{i}-{j}"
        rgb = np.array(Image.open(img), np.float32)
        row = (j - y0) * 256
        col = (i - x0) * 256
        terrain[row : row + 256, col : col + 256] = (
            rgb[:, :, 0] * 256 + rgb[:, :, 1] + rgb[:, :, 2] / 256 - 32768
        )
    width = 129 if s["cat"] != "C" else 97
    line = np.linspace(-half / step, half / step, width)
    yy, xx = np.meshgrid((y - y0 + line) * 256 - 0.5, (x - x0 + line) * 256 - 0.5, indexing="ij")
    e = map_coordinates(terrain, (yy, xx), order=1, mode="nearest")
    return np.rint(e * 4).clip(-32768, 32767).astype("<i2"), half


def number(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def clean(site, source):
    size = 252 if site["cat"] == "C" else 136
    groups = collections.defaultdict(list)
    for p, c in source:
        if len(c[0]) < 4:
            continue
        poly = Polygon(c[0], c[1:])
        if not poly.is_valid:
            poly = poly.buffer(0)
        groups[p["id"]].append((p, poly))
    parents = {q[0][0]["building_id"] for q in groups.values() if "building_id" in q[0][0]}
    items = []

    def loop(ring):
        return [[round(a, 2), round(b, 2)] for a, b in list(ring.coords)[:-1]]

    for id, group in groups.items():
        p = group[0][0]
        if id in parents:
            continue
        poly = group[0][1] if len(group) == 1 else union_all([i[1] for i in group])
        for geom in getattr(poly, "geoms", [poly]):
            if geom.geom_type != "Polygon" or geom.area < 12:
                continue
            x, y = geom.centroid.coords[0]
            dist = math.hypot(x, y)
            if dist > size:
                continue
            geom = orient(simplify(geom, 0.36))
            coords = [loop(geom.exterior)] + [loop(r) for r in geom.interiors if Polygon(r).area > 3]
            if len(coords[0]) < 3 or max(max(map(abs, v)) for v in coords[0]) > 872:
                continue
            h = number(p.get("height"))
            levels = number(p.get("num_floors"))
            bottom = max(0, number(p.get("min_height")) or 3 * number(p.get("min_floor")))
            if h and h <= bottom:
                continue
            meta = [
                round(x, 2),
                round(y, 2),
                round(h, 2),
                round(bottom, 2),
                levels,
                p.get("roof_shape", ""),
                number(p.get("roof_height")),
                p.get("class") or p.get("subtype", ""),
                p.get("roof_color") or p.get("roof_material", ""),
                p.get("facade_color", ""),
                p.get("@name", ""),
                p["id"],
                p.get("@geometry_source", ""),
            ]
            items.append([dist, meta, coords])
    items.sort(key=lambda item: item[0])
    # Keep the replacement radius strictly inside the last retained footprint.
    if len(items) > 340:
        size = math.floor(items[340][0])
    return size, [[m, c] for d, m, c in items if d <= size]


def prepare(s):
    uid = s["uid"]
    f = root / "ready" / f"{uid}.json"
    if f.is_file() and np.ptp(np.fromfile(f.with_suffix(".height"), dtype="<i2")) > 0:
        return True
    try:
        raw = (root / "footprints" / f"{uid}.json").read_text(encoding="utf8")
        grid, half = height(s)
    except FileNotFoundError:
        return False
    if np.ptp(grid) == 0:
        import rasterio

        half = 24500
        with rasterio.open("data/raw/etopo-global.tif") as ds:
            line = np.linspace(-half, half, len(grid))
            yy, xx = np.meshgrid(
                (90 - s["lat"] + line / 111195) * 60 - 0.5,
                (180 + s["lon"] + line / (111195 * math.cos(math.radians(s["lat"])))) * 60 - 0.5,
                indexing="ij",
            )
            x0 = int(xx.min()) - 1
            y0 = int(yy.min()) - 1
            sample = ds.read(
                1,
                window=rasterio.windows.Window(x0, y0, int(xx.max()) - x0 + 3, int(yy.max()) - y0 + 3),
                boundless=True,
                fill_value=0,
            )
            grid = (
                np.rint(map_coordinates(sample.astype(float), (yy - y0, xx - x0), order=1) * 4)
                .clip(-32768, 32767)
                .astype("<i2")
            )
        s["bathy"] = True
    extent, buildings = clean(s, json.loads(raw))
    record = dict(s, width=grid.shape[1], half=round(half, 2), radius=extent, buildings=buildings)
    f.with_suffix(".height").write_bytes(grid.tobytes())
    f.write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    return True


if __name__ == "__main__":
    (root / "ready").mkdir(exist_ok=True)
    sites = json.loads((root / "sites.json").read_text(encoding="utf8"))
    with ProcessPoolExecutor(max_workers=6) as ex:
        print(sum(ex.map(prepare, sites, chunksize=5)), "complete", flush=True)
