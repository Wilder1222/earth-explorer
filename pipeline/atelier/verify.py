"""Check all projects by hash, Blender library directory and representative scene loads."""

import bpy, json, hashlib
from pathlib import Path

assert bpy.app.background
models = Path("models/heritage")
index = json.loads((models / "index.json").read_bytes())
records = {r["id"]: r for r in json.loads(Path("assets/editions/index.json").read_bytes())["records"]}
assert len(index) == 1273 and set(records) == {r["id"] for r in index}
assert len(set(r["sha256"] for r in index)) == 1273
samples = {}
size = 0
for i, m in enumerate(index):
    f = models / m["file"]
    size += f.stat().st_size
    assert hashlib.sha256(f.read_bytes()).hexdigest() == m["sha256"]
    with bpy.data.libraries.load(str(f.resolve())) as (src, dst):
        assert len(src.scenes) == 1 and len(src.objects) == m["objects"], m
        assert any("_Relief" in a for a in src.objects)
        if m["method"] != "monument":
            assert any("_Subject_" + m["method"] in a for a in src.objects)
    if i % 200 == 0:
        print(i, flush=True)
for uid in [
    344,
    1569,
    80,
    81,
    601,
    232,
    660,
    292,
    64,
    547,
    311,
    439,
    668,
    154,
    357,
    75,
    395,
    404,
    1418,
    640,
]:
    f = str((models / ("WH_%04d.blend" % uid)).resolve())
    bpy.ops.wm.open_mainfile(filepath=f, load_ui=False)
    s = bpy.context.scene
    origin = list(s["origin_lon_lat"])
    assert s["whc"].endswith("/%d/" % uid)
    assert max(abs(a - b) for a, b in zip(origin, [records[uid]["x"], records[uid]["y"]])) < 0.00005
    assert all(o.type == "MESH" and len(o.data.polygons) > 0 for o in s.objects)
    if uid == 439:
        assert any(o.get("model_id") == "palace" for o in s.objects)
    samples[uid] = dict(
        origin=origin,
        objects=len(s.objects),
        name=s["property"],
        faces=sum(len(o.data.polygons) for o in s.objects),
    )
Path("reports/subject").mkdir(parents=True, exist_ok=True)
Path("reports/subject/projects.json").write_text(
    json.dumps(
        dict(version=bpy.app.version_string, count=len(index), bytes=size, samples=samples),
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf8",
)
print("Passed", len(index), len(samples), flush=True)
