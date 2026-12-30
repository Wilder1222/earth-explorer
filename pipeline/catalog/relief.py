"""Project public-domain Natural Earth reef lines into the Blender height grids.
Choose a closer overview of sloping terrain, always within the blended interior.
"""

import math, json, gzip, requests, shapefile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter

f = Path("data/raw/ne_10m_reefs.zip")
if not f.exists():
    data = requests.get("https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_reefs.zip", timeout=50)
    data.raise_for_status()
    f.write_bytes(data.content)
src = shapefile.Reader(str(f))
reefs = list(src.shapes())
out = Path("assets/editions")
catalog = json.loads((out / "index.json").read_text())
sites = {s["uid"]: s for s in json.loads(Path("data/raw/batch/sites.json").read_text(encoding="utf8"))}
layers = {}
for r in catalog["records"]:
    x0 = r["x"]
    y0 = r["y"]
    s = r["half"]
    n = r["n"]
    i = r["id"]
    east = 111195 * math.cos(math.radians(y0))
    # Slightly wider crop for the edges of the watercolor wash.
    a = s / east * 1.12
    b = s / 111195 * 1.12
    nearby = [
        t
        for t in reefs
        if t.bbox[0] < x0 + a and t.bbox[2] > x0 - a and t.bbox[1] < y0 + b and t.bbox[3] > y0 - b
    ]
    step = 2 * s / (n - 1)
    layer = {}
    h = (
        np.frombuffer(gzip.decompress((out / (str(i) + ".gz")).read_bytes()), "<i2", n * n, 24)
        .reshape(n, n)
        .astype(float)
        / 4
    )
    yy, xx = np.mgrid[-s : s : n * 1j, -s : s : n * 1j]
    rad = np.hypot(xx, yy)
    if nearby and h.min() <= 4:
        mask = Image.new("L", (n, n))
        ink = ImageDraw.Draw(mask)
        for t in nearby:
            for j, start in enumerate(t.parts):
                end = t.parts[j + 1] if j + 1 < len(t.parts) else len(t.points)
                ink.line(
                    [
                        (((x - x0) * east + s) / step, ((y0 - y) * 111195 + s) / step)
                        for x, y in t.points[start:end]
                    ],
                    fill=255,
                )
        if mask.getbbox():
            d = distance_transform_edt(np.asarray(mask) == 0) * step
            layer["reef"] = np.rint(np.clip(1 - d / 2200, 0, 1) * 255).astype(int).ravel().tolist()
            score = (d + rad * 0.27) + np.maximum(h, 0) * 55
            y, x = np.unravel_index(score.argmin(), h.shape)
            if not r["detail"] and rad[y, x] < 0.67 * s:
                layer["focus"] = [round(xx[y, x]), round(yy[y, x]), round(min(s * 0.53, 9350)), 0]
    if not r["detail"] and "focus" not in layer and sites[i]["cat"] != "C":
        dy, dx = np.gradient(h, step)
        contrast = gaussian_filter(np.hypot(dx, dy), 3)
        grade = contrast.max()
        if grade > 0.027:
            score = contrast / grade - 0.72 * rad / s
            score[(rad > s * 0.51) | (h < 5)] = -10
            y, x = np.unravel_index(score.argmax(), h.shape)
            if score[y, x] > 0:
                layer["focus"] = [round(xx[y, x]), round(yy[y, x]), round(min(2160, 0.57 * s)), 0]
    if layer:
        layers[i] = layer
(out / "relief.json").write_text(json.dumps(layers, separators=(",", ":")))
print(
    "Landform closeups",
    sum("focus" in p for p in layers.values()),
    "Reefs",
    [(i, p.get("focus")) for i, p in layers.items() if "reef" in p],
)
