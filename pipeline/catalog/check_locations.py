"""Compare non-UNESCO landmarks with nearby named Overture building parts."""

from collect import root, tiles, fetch, coord, window
from pathlib import Path
import collect, json, math
from shapely.geometry import shape
from mapbox_vector_tile import decode

collect.header = (root / "header").read_bytes()
items = json.loads(Path("src/engine/pieces.json").read_text(encoding="utf-8-sig"))
for uid, name, zh, en, place, lon, lat, *_ in items:
    if uid:
        continue
    x, y = coord(lon, lat, 14)
    scale = 40030173.6 * math.cos(math.radians(lat)) / 2**14
    rows = []
    for j in range(int(x - 0.31), int(x + 0.31) + 1):
        for k in range(int(y - 0.31), int(y + 0.31) + 1):
            fetch(("map", 14, j, k))
            f = root / "map" / f"14-{j}-{k}"
            data = decode(f.read_bytes(), default_options={"y_coord_down": True})
            for v in data.values():
                for feat in v["features"]:
                    p = feat["properties"]
                    h = p.get("height", 0)
                    title = p.get("@name", "")
                    if not title and not h:
                        continue
                    u, w = shape(feat["geometry"]).centroid.coords[0]
                    dx = (j + u / v["extent"] - x) * scale
                    dy = (k + w / v["extent"] - y) * scale
                    rows.append((title[:26], round(h, 1), round(dx, 2), round(dy, 2)))
    print(
        name,
        sorted(rows, key=lambda r: math.hypot(r[2], r[3]))[:3],
        sorted(rows, key=lambda r: -r[1])[:2],
        flush=True,
    )
