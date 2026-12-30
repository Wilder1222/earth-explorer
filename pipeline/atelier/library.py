"""Convert the two production geometry streams to small, editable, site-local Blender projects."""

from pathlib import Path
import bpy, json, struct, numpy as np, gzip, sys, hashlib, math

assert bpy.app.background
read = lambda f: json.loads(Path(f).read_text(encoding="utf-8-sig"))
out = Path("models/heritage")
out.mkdir(exist_ok=True, parents=True)
assets = Path("assets")
catalog = read(assets / "editions/index.json")
studio = read(assets / "atelier/index.json")
layers = {r["id"]: r for r in studio["rows"]}
subjects = read(assets / "subjects/index.json")
studies = {r["id"]: r for r in subjects["rows"]}
sites = {p[0]: p[1] for p in read(assets / "heritage.json")["rows"]}
pieces = {p[0]: p for p in read("src/engine/pieces.json") if p[0]}

colors = (
    catalog["colors"]
    + studio["palette"]
    + [
        "447645",
        "91a94b",
        "bfce73",
        "b3ba62",
        "debc86",
        "cfb48a",
        "e8edef",
        "65b1b5",
        "73a975",
        "368568",
        "9ea771",
        "7e8366",
    ]
)
first_subject = len(colors)
colors.extend(subjects["palette"])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.context.preferences.filepaths.save_version = 0
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "METERS"
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.light = "STUDIO"
scene.display.shading.show_cavity = True
mats = []
for rgb in colors:
    m = bpy.data.materials.new("Gouache " + rgb)
    m.diffuse_color = tuple((k / 255) ** 2.2 for k in bytes.fromhex(rgb)) + (1.0,)
    mats.append(m)


def attach(name, v, f, colors):
    m = bpy.data.meshes.new(name)
    m.from_pydata(v.tolist(), [], f.tolist())
    for k in np.unique(colors):
        m.materials.append(mats[int(k)])
    m.polygons.foreach_set("material_index", np.searchsorted(np.unique(colors), colors).astype("i"))
    m.update()
    if m.validate():
        raise ValueError(name)
    obj = bpy.data.objects.new(name, m)
    scene.collection.objects.link(obj)
    return obj


def xyz(data, origin, nv, nf, groups, shade, name, parents=None):
    if nf == 0:
        return
    pts = np.frombuffer(data, "<i2", offset=origin, count=3 * nv).reshape(-1, 3).astype(float) / 32
    sizes = np.diff(np.r_[groups[:, 2], nv]).astype("i")
    x, y = groups[:, 0], groups[:, 1]
    pts[:, [0, 2]] += np.repeat(groups[:, :2], sizes, axis=0)
    pts[:, 1] += np.repeat(elev(x, y), sizes)
    pts[:, 2] *= -1
    ix = np.frombuffer(data, "<u4", offset=origin + nv * 6, count=3 * nf).reshape(-1, 3)
    pigment = np.frombuffer(data, "u1", offset=origin + nv * 6 + 12 * nf, count=nf).astype("i")
    skip = subject["skip"].copy() if subject else []
    if subject and "replaceBase" in subject and parents is None:
        skip.append(subject["replaceBase"])
    if skip:
        gids = np.arange(len(groups)) if parents is None else parents
        keep = ~np.isin(np.repeat(gids, sizes)[ix[:, 0]], skip)
        ix, pigment = ix[keep], pigment[keep]
        if not len(ix):
            return
        used, remap = np.unique(ix.ravel(), return_inverse=True)
        pts, ix = pts[used], remap.reshape(-1, 3)
    attach(name, pts[:, [0, 2, 1]], ix, pigment + shade)


def elev(x, y):
    u = (x + span) * (n - 1) / (2 * span)
    v = (y + span) * (n - 1) / (2 * span)
    i = np.clip(u.astype(int), 0, n - 2)
    j = np.clip(v.astype(int), 0, n - 2)
    a = u - i
    b = v - j
    return (1 - a) * ((1 - b) * dem[j, i] + b * dem[j + 1, i]) + a * (
        (1 - b) * dem[j, i + 1] + b * dem[j + 1, i + 1]
    )


def unit(buf, n, offset, num, kind):
    return np.frombuffer(buf, kind, offset=offset, count=n * num).reshape(num, n)


selected = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
manifest = []
for r in catalog["records"]:
    uid = r["id"]
    row = layers[uid]
    if selected and str(uid) not in selected:
        continue
    tag = "WH_%04d" % uid
    target = out / (tag + ".blend")
    scene.name = tag + " " + sites[uid][:20]
    scene["property"] = sites[uid]
    scene["origin_lon_lat"] = [r["x"], r["y"]]
    scene["attribution"] = (
        "See assets/LICENSE-NOTES.txt | X east Y north | stylized metric relief and inferred architecture"
    )
    scene["reference"] = studio["references"][row["paint"]]["url"] if row["paint"] else ""
    scene["whc"] = "https://whc.unesco.org/en/list/%s/" % uid
    base = gzip.decompress((assets / "editions" / (str(uid) + ".gz")).read_bytes())
    art = gzip.decompress((assets / "atelier" / (str(uid) + ".gz")).read_bytes())
    n, ng, nv, nf, _ = struct.unpack_from("<5I", base, 4)
    m, ag, av, af, _ = struct.unpack_from("<5I", art, 4)
    span = r["half"]
    dem = unit(base, n, 24, n, "<i2").astype(float) / 4
    subject = studies.get(uid)
    scene["subject_method"] = subject["type"] if subject else "monument"
    if subject:
        blob = gzip.decompress((assets / "subjects" / f"{uid}.gz").read_bytes())
        key, sv, sf, cells = struct.unpack_from("<4s3I", blob)
        assert key == b"WH11" and cells in (0, n * n)
        if cells:
            dem = unit(blob, n, 16, n, "<i2").astype(float) / 4
        off = 16 + cells * 2
        v = unit(blob, 3, off, sv, "<i2").astype(float) / subject["precision"] + subject["origin"]
        v[:, 1] *= -1
        tri = unit(blob, 3, off + 6 * sv, sf, "<u4")
        pigment = unit(blob, 1, off + 6 * sv + 12 * sf, sf, "u1").flatten().astype("i")
        feature = attach(tag + "_Subject_" + subject["type"], v, tri[:, ::-1], pigment + first_subject)
        feature["source"] = (
            subject.get("survey", {}).get("surface", subject.get("footprint", "DEM & land cover"))
            or "Interpreted"
        )
        feature["photo_depth"] = subject["depth"]
    t = np.linspace(-span, span, n)
    x, y = np.meshgrid(t, t)
    p = np.stack([x, -y, dem], axis=-1).reshape(-1, 3)
    j = np.arange(n * n, dtype="i").reshape(n, n)[:-1, :-1].reshape(-1)
    f = np.stack([j, j + n, j + n + 1, j + 1], axis=-1)
    idx = np.rint((t / row["half"] + 1) * (m - 1) / 2).astype(int)
    ix = np.clip(idx, 0, m - 1)
    land = unit(art, m, 24, m, "u1")[np.ix_(ix, ix)]
    paint = np.where(dem <= 0, 7, np.where(np.hypot(*np.gradient(dem, 2 * span / (n - 1))) > 0.42, 5, 11))
    inside = (idx >= 0) & (idx < m)
    for k, c in enumerate((10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100)):
        paint[(land == c) & inside[:, None] & inside[None, :]] = k
    attach(tag + "_Relief", p, f, paint[:-1, :-1].flatten() + first_subject - 12)
    start = 24 + n * n * 2
    xyz(base, start + ng * 12, nv, nf, unit(base, 3, start, ng, "<f4"), 0, tag + "_Footprints_and_rocks")
    start = 24 + m * m
    groups = unit(art, 4, start, ag, "<f4").copy()
    groups[:, 2] = unit(art, 4, start, ag, "<u4")[:, 2]
    xyz(
        art,
        start + ag * 16,
        av,
        af,
        groups,
        len(catalog["colors"]),
        tag + "_Facades_and_habitat",
        unit(art, 4, start, ag, "<u4")[:, 3],
    )
    if uid in pieces:
        key = pieces[uid][1]
        with bpy.data.libraries.load(
            str(Path("models/landmark-collection.blend").resolve()), link=False
        ) as (src, dst):
            dst.objects = [next(name for name in src.objects if name.startswith(pieces[uid][2] + " / "))]
        obj = dst.objects[0]
        scene.collection.objects.link(obj)
        obj.location = (0, 0, dem[n // 2, n // 2])
        if key in {"liberty", "moai", "corcovado", "treasury", "gate", "arc", "petronas"}:
            obj.rotation_euler.z = math.radians(pieces[uid][8] - 14)
    for a in bpy.context.screen.areas:
        if a.type == "VIEW_3D":
            a.spaces.active.clip_end = 2000000.0
            a.spaces.active.clip_start = 0.2
            a.spaces.active.region_3d.view_distance = max(
                80, min(span * 1.7, r["r"] * 2.2 if r["structures"] else span * 1.5)
            )
            a.spaces.active.region_3d.view_location = (0, 0, dem[n // 2, n // 2])
            if subject:
                sx, sz, dist, lift, *_ = subject["focus"]
                a.spaces.active.region_3d.view_distance = dist * 1.4
                a.spaces.active.region_3d.view_location = (sx, -sz, subject["origin"][2] + lift)
            a.spaces.active.shading.color_type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(
        filepath=str(target.resolve()), copy=True, compress=True, check_existing=False
    )
    manifest.append(
        dict(
            id=uid,
            method=scene["subject_method"],
            file=target.name,
            objects=len(scene.objects),
            facades=row["facades"],
            sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        )
    )
    for obj in list(scene.collection.objects):
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0 and mat not in mats:
            bpy.data.materials.remove(mat)
    if len(manifest) % 100 == 0:
        print("saved", len(manifest), flush=True)
if not selected:
    (out / "index.json").write_text(json.dumps(manifest, indent=2))
print("Saved", len(manifest), "editable projects", flush=True)
