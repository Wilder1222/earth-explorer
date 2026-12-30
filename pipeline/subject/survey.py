"""Fetch metre-referenced surface & ground coverage. Reject nodata instead of flooding geometry."""

from views import *
import numpy as np
import pyproj
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import rasterio
from rasterio.io import MemoryFile

dest = root / "survey"
dest.mkdir(exist_ok=True, parents=True)
centers = {
    80: (-1.51145, 48.6361),
    81: (1.48796, 48.44765),
    83: (2.12035, 48.80488),
    601: (4.03402, 49.25352),
    344: (4.5352, 43.94725),
    345: (2.3632, 43.206),
    163: (4.80895, 44.13568),
    164: (4.63099, 43.6778),
    228: (4.80751, 43.9507),
    162: (2.30205, 49.89458),
    1337: (2.14242, 43.92825),
    818: (4.64058, 51.88058),
}


def get(uid, country, layer):
    r = records[uid]
    lon, lat = centers.get(uid, (r["x"], r["y"]))
    w = 768 if country == "FR" else 640
    epsg = {"FR": 2154, "NL": 28992}[country]
    forward = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
    fx, fy = forward.transform(lon, lat)
    x, y = round(fx), round(fy)
    dx, dy = forward.transform(lon + 0.001, lat)
    theta = math.atan2(dy - fy, dx - fx)
    half = w // 4
    box = ",".join(str(t) for t in [x - half, y - half, x + half, y + half])
    if country == "FR":
        url = "https://data.geopf.fr/wms-r"
        params = dict(
            SERVICE="WMS",
            VERSION="1.3.0",
            REQUEST="GetMap",
            CRS="EPSG:2154",
            BBOX=box,
            WIDTH=w,
            HEIGHT=w,
            STYLES="",
            LAYERS="IGNF_LIDAR-HD_" + layer + "_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93",
            FORMAT="image/x-bil;bits=32",
        )
    else:
        url = "https://service.pdok.nl/rws/ahn/wcs/v1_0"
        params = dict(
            service="WCS",
            version="1.0.0",
            request="GetCoverage",
            coverage="dsm_05m" if layer == "MNS" else "dtm_05m",
            format="image/tiff",
            crs="EPSG:28992",
            bbox=box,
            width=w,
            height=w,
        )
    p = dest / f"{uid}-{layer}.npz"
    if p.is_file():
        return np.load(p)["coverage"].item()
    res = requests.get(url, params=params, headers={"User-Agent": http.headers["User-Agent"]}, timeout=55)
    res.raise_for_status()
    if country == "FR":
        if len(res.content) != w * w * 4:
            raise ValueError(res.text[:180])
        a = np.frombuffer(res.content, "<f4").reshape(w, w).copy()
    else:
        if len(res.content) < 1200:
            raise ValueError(res.text[-195:])
        with MemoryFile(res.content) as mem, mem.open() as src:
            if src.width != w or src.height != w or abs(src.res[0] - 0.5) > 0.01:
                raise ValueError(src.res)
            a = src.read(1).astype("f4")
    valid = (a > -80) & (a < 5000)
    a[~valid] = np.nan
    coverage = float(valid.mean())
    if coverage < 0.04:
        return 0
    np.savez_compressed(
        p,
        height=a,
        origin=[lon, lat],
        delta=[x - fx, y - fy],
        angle=theta,
        pitch=0.5,
        coverage=coverage,
        provider=country,
        epsg=epsg,
        source=res.url,
    )
    return round(coverage, 3)


def pair(uid):
    c = "NL" if "NL" in countries[uid] and "FR" not in countries[uid] else "FR"
    try:
        first = get(uid, c, "MNS")
        second = get(uid, c, "MNT") if first else 0
        print(uid, c, first, second, flush=True)
    except Exception as e:
        print(uid, c, str(e)[:210], flush=True)


if __name__ == "__main__":
    rows = load("assets/heritage.json")["rows"]
    countries = {r[0]: r[5] for r in rows}
    ids = [
        p[0]
        for p in rows
        if p[0] in records
        and ("FR" in p[5] or "NL" in p[5])
        and -5 < records[p[0]]["x"] < 10
        and 41 < records[p[0]]["y"] < 54
    ]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(pair, sorted(ids, key=lambda k: k not in centers)))
