"""Fetch only the public S3 data around registered locations, with cached range reads."""

import sys, json, threading, math, time, requests, gzip, collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.append("data/.libs/catalog")
from pmtiles.reader import Reader

root = Path("data/raw/batch")
base = "https://overturemaps-extras-us-west-2.s3.us-west-2.amazonaws.com/tiles/2026-12-16.0/buildings.pmtiles"
local = threading.local()


def get(url, span=None):
    if not hasattr(local, "s"):
        local.s = requests.Session()
        local.s.headers.update({"User-Agent": "EarthExplorer/0.9 (heritage map, local research)"})
    for k in range(4):
        try:
            with local.s.get(
                url,
                headers={"Range": f"bytes={span[0]}-{span[0]+span[1]-1}"} if span else {},
                stream=True,
                timeout=14,
            ) as r:
                if r.status_code == 404 and not span:
                    return None
                if span and (
                    r.status_code != 206
                    or not r.headers.get("Content-Range", "").startswith(f"bytes {span[0]}-")
                ):
                    raise ValueError((r.status_code, r.headers.get("Content-Range")))
                r.raise_for_status()
                data = r.content
                if span and len(data) != span[1]:
                    raise ValueError("size")
                return data
        except Exception:
            if k == 3:
                raise
            time.sleep(k + 1)


def save(path, data):
    tmp = path.with_suffix("." + str(threading.get_ident()) + ".part")
    tmp.write_bytes(data)
    try:
        tmp.replace(path)
    except PermissionError:
        if not path.exists() or path.read_bytes() != data:
            raise
        tmp.unlink(missing_ok=True)


def region(pos, size):
    if pos + size <= 16384:
        return header[pos : pos + size]
    p = root / "ranges" / f"{pos}-{size}"
    if not p.exists():
        save(p, get(base, (pos, size)))
    return p.read_bytes()


def coord(lon, lat, z):
    n = 2**z
    return (lon + 180) / 360 * n, (0.5 - math.asinh(math.tan(math.radians(lat))) / (2 * math.pi)) * n


def window(s):
    z = 12 if s["cat"] != "C" else 13
    step = 40030173.6 * math.cos(math.radians(s["lat"])) / (2**z)
    half = min(4300 if z == 12 else 1120, step * 0.34)
    return z, step, half


def tiles(s, layer):
    z, step, r = window(s)
    if layer == "map":
        z = 14
        step = 40030173.6 * math.cos(math.radians(s["lat"])) / 2**z
        r = 310 if s["cat"] == "C" else 150
    a, b = coord(s["lon"], s["lat"], z)
    d = r / step + (0.0079 if layer == "dem" else 0)
    for x in range(int(a - d), int(a + d) + 1):
        for y in range(int(b - d), int(b + d) + 1):
            yield z, x, y


def fetch(job):
    layer, z, x, y = job
    f = root / layer / f"{z}-{x}-{y}"
    if f.exists():
        return
    if layer == "dem":
        content = get(f"https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x%(2**z)}/{y}.png")
        if not content or not content.startswith(b"\x89PNG"):
            raise ValueError("no DEM")
    else:
        data = Reader(region).get(z, x % (2**z), y)
        content = gzip.decompress(data) if data else b""
    save(f, content)


if __name__ == "__main__":
    sites = json.loads((root / "sites.json").read_text(encoding="utf8"))
    for d in ["ranges", "map", "dem"]:
        (root / d).mkdir(exist_ok=True, parents=True)
    if not (root / "header").exists():
        save(root / "header", get(base, (0, 16384)))
    header = (root / "header").read_bytes()
    layers = sys.argv[1:] or ["dem", "map"]
    jobs = list(dict.fromkeys((l, *q) for s in sites for l in layers for q in tiles(s, l)))
    print(len(jobs), "jobs", flush=True)
    errors = []
    start = time.time()
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch, j): j for j in jobs}
        for i, f in enumerate(as_completed(futs)):
            if f.exception():
                errors.append(futs[f])
                if len(errors) < 8:
                    print("Failed", futs[f], str(f.exception())[:150], flush=True)
            if i % 100 == 0:
                print(
                    i, "finished", len(errors), "failed", round(time.time() - start, 2), "s", flush=True
                )
    (root / "failures.json").write_text(json.dumps(errors))
    print(len(errors), "errors", flush=True)
