"""Inspection only. Keep these unscaled photo reconstructions out of the geographic asset library."""

import bpy, json, numpy as np
from pathlib import Path

assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = "NONE"
scene.name = "Multi-view | unscaled relief studies"
mat = bpy.data.materials.new("Clay")
mat.diffuse_color = (0.68, 0.55, 0.37, 1)
observations = json.loads(Path("reports/subject/multiview.json").read_bytes())
for i, (uid, meta) in enumerate(observations.items()):
    group = bpy.data.collections.new("WH " + uid + " | unregistered")
    scene.collection.children.link(group)
    data = np.load(Path(meta["local"]) / "patch.npz")
    for key, name in [("vertices", "Depth patch"), ("tracks", "Sparse landmarks")]:
        mesh = bpy.data.meshes.new("WH_" + uid + " " + name)
        mesh.from_pydata(data[key].tolist(), [], data["faces"].tolist() if key == "vertices" else [])
        assert not mesh.validate()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(mesh.name, mesh)
        group.objects.link(obj)
        obj.location = ((i % 3 - 1) * 5, 0, (0.5 - i // 3) * 5)
        obj["photo_view"] = meta["view"]
        obj["scale"] = "relative. No world registration."
        obj["rms_px"] = meta["sfm"]["reprojectionRms"]
        obj["sources"] = "See reports/subject/multiview.json"
        if key == "tracks":
            obj.hide_set(True)
for a in bpy.context.screen.areas:
    if a.type == "VIEW_3D":
        a.spaces.active.shading.color_type = "MATERIAL"
        a.spaces.active.shading.show_cavity = True
        a.spaces.active.region_3d.view_rotation = (0.70710678, 0.70710678, 0, 0)
        a.spaces.active.region_3d.view_distance = 19
path = Path("models/photogrammetry.blend").resolve()
bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
assert len(bpy.context.scene.objects) == len(observations) * 2
print("Verified", len(observations), "relative studies")
