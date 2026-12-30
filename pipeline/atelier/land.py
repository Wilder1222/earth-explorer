"""Sample ESA WorldCover 2021 v200 10 m categorical pixels, using COG range requests."""

from pathlib import Path
from io import BytesIO
import tifffile, numpy as np, math, json, requests, zlib, time, threading, os
from concurrent.futures import ThreadPoolExecutor, as_completed

base = Path("data/raw/atelier")
parts = base / "landcache"
parts.mkdir(exist_ok=True, parents=True)
dest = base / "land"
dest.mkdir(exist_ok=True)
local = threading.local()


def read(site, offset, length):
    f = parts / (site + "-" + str(offset) + "-" + str(length))
    if f.exists():
        return f.read_bytes()
    if not hasattr(local, "s"):
        local.s = requests.Session()
    url = (
        "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_"
        + site
        + "_Map.tif"
    )
    for j in range(4):
        try:
            with local.s.get(
                url, headers={"Range": f"bytes={offset}-{offset+length-1}"}, timeout=19, stream=True
            ) as r:
                if r.status_code == 404 and offset == 0:
                    data = b""
                else:
                    if r.status_code != 206:
                        raise ValueError((site, r.status_code))
                    data = r.content
                    if len(data) != length:
                        raise ValueError("short read")
            t = f.with_suffix(".tmp" + str(threading.get_ident()))
            t.write_bytes(data)
            os.replace(t, f)
            return data
        except Exception:
            if j == 3:
                raise
            time.sleep(1 + j * 1.5)


def job(args):
    site, tiles = args
    header = read(site, 0, 32768)
    if not header:
        return
    with tifffile.TiffFile(BytesIO(header)) as tif:
        p = tif.pages[0]
        assert (
            p.shape == (36000, 36000) and p.compression == 8 and p.predictor == 1 and p.tilewidth == 1024
        )
        for i in tiles:
            if p.databytecounts[i]:
                raw = read(site, p.dataoffsets[i], p.databytecounts[i])
                if len(zlib.decompress(raw)) != 1048576:
                    raise ValueError(site)


def tab(r):
    s = min(4800, r["half"])
    n = (r["n"] - 1) * 4 + 1
    lines = np.linspace(-s, s, n)
    xs = np.floor((r["x"] + lines / (111195 * math.cos(math.radians(r["y"])))) * 12000).astype(np.int64)
    ys = np.ceil((r["y"] - lines / 111195) * 12000).astype(np.int64) - 1
    for a in np.unique(xs // 36000):
        for b in np.unique(ys // 36000):
            x, y = (a * 3 + 180) % 360 - 180, b * 3
            site = f'{"W" if x<0 else "E"}{abs(x):03}'
            site = f'{"S" if y<0 else "N"}{abs(y):02}' + site
            I = np.flatnonzero(xs // 36000 == a)
            J = np.flatnonzero(ys // 36000 == b)
            xx = xs[I] % 36000
            yy = 35999 - ys[J] % 36000
            for m in np.unique(xx // 1024):
                for k in np.unique(yy // 1024):
                    i = xx // 1024 == m
                    j = yy // 1024 == k
                    yield site, int(m + 36 * k), np.ix_(J[j], I[i]), np.ix_(yy[j] % 1024, xx[i] % 1024)


def assemble(r):
    n = (r["n"] - 1) * 4 + 1
    grid = np.zeros((n, n), dtype="u1")
    for site, i, target, origin in tab(r):
        header = read(site, 0, 32768)
        if not header:
            continue
        with tifffile.TiffFile(BytesIO(header)) as tif:
            p = tif.pages[0]
            if p.databytecounts[i]:
                data = read(site, p.dataoffsets[i], p.databytecounts[i])
                grid[target] = np.frombuffer(zlib.decompress(data), dtype="u1").reshape(1024, 1024)[
                    origin
                ]
    out = dest / (str(r["id"]) + ".z")
    out.write_bytes(zlib.compress(grid.tobytes()))
    return dict(
        id=r["id"],
        size=n,
        half=min(4800, r["half"]),
        counts={int(k): int(v) for k, v in zip(*np.unique(grid, return_counts=True))},
    )


if __name__ == "__main__":
    rows = json.loads(Path("assets/editions/index.json").read_text())["records"]
    tasks = {}
    for r in rows:
        for site, i, *rest in tab(r):
            tasks.setdefault(site, set()).add(i)
    print(len(tasks), sum(map(len, tasks.values())), flush=True)
    bad = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        fs = {ex.submit(job, t): t[0] for t in tasks.items()}
        for i, f in enumerate(as_completed(fs)):
            if f.exception():
                print("Error", fs[f], str(f.exception())[:112], flush=True)
                bad.append(fs[f])
            if i % 80 == 0:
                print(i, "done", len(bad), "errors", flush=True)
    if bad:
        raise ValueError(bad)
    results = [assemble(r) for r in rows]
    (base / "land.json").write_text(json.dumps(results))
    print("complete", len(results), sum(set(r["counts"]) != {0} for r in results))
