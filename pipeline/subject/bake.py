"""Quantise the site-local relief geometry for both Blender and Web. No photos in export."""

from pathlib import Path
import json, struct, gzip, hashlib, numpy as np, collections, sys

base = Path("data/raw/subject")
out = Path("assets/subjects")
read = lambda path: json.loads(Path(path).read_bytes())
out.mkdir(exist_ok=True)
palette = read(base / "palette.json")


def encode(path):
    with np.load(path, allow_pickle=False) as data:
        r = json.loads(str(data["meta"]))
        v = data["v"].astype(float) - r["origin"]
        prec = 2 ** min(6, int(np.floor(np.log2(32760 / np.max(np.abs(v))))))
        q = np.rint(v * prec).astype("<i2")
        faces = data["f"]
        a, b, c = q[faces].astype(float).transpose(1, 0, 2)
        keep = np.any(np.cross(b - a, c - a) != 0, axis=1)
        # Remove coincident duplicated triangles without joining independent architectural parts.
        t = np.sort(faces[keep], axis=1)
        ix = np.flatnonzero(keep)[np.sort(np.unique(t, axis=0, return_index=True)[1])]
        f = faces[ix].astype("<u4")
        shade = data["c"][ix]
        kind = data["k"][ix]
        grid = data["grid"]
        assert len(f) and shade.max() < len(palette) and kind.min() >= 6 and kind.max() <= 8, r
        stream = (
            struct.pack("<4s3I", b"WH11", len(q), len(f), grid.size)
            + grid.tobytes()
            + q.tobytes()
            + f.tobytes()
            + shade.tobytes()
            + kind.tobytes()
        )
        raw = gzip.compress(stream, compresslevel=5, mtime=0)
        (out / f"{r['id']}.gz").write_bytes(raw)
        r.update(precision=prec, faces=len(f), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return r


selected = sys.argv[1:]
rows = {r["id"]: r for r in read(out / "index.json")["rows"]} if selected else {}
for file in (base / "prepared").glob("*.npz"):
    if selected and file.stem not in selected:
        continue
    row = encode(file)
    rows[row["id"]] = row
assert len(rows) == 1247 and len(set(r["sha256"] for r in rows.values())) == 1247, len(rows)
result = dict(version=1, palette=palette, rows=sorted(rows.values(), key=lambda r: r["id"]))
(out / "index.json").write_text(
    json.dumps(result, separators=(",", ":"), ensure_ascii=False), encoding="utf8"
)
print(
    collections.Counter(r["type"] for r in rows.values()),
    sum(r["faces"] for r in rows.values()),
    sum(r["bytes"] for r in rows.values()),
)
