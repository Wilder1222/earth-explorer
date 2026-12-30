"""Fit the saved station review camera to an existing Mont Blanc master and render it."""
import json
from math import cos, radians, sin, tan
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_tools import ROOT, look_at


def render_review(output, save_model=False):
    views = json.loads((ROOT / "src/engine/review-views.json").read_text())
    shot = views["station"]
    scene = bpy.context.scene
    station = next(o for o in scene.objects if o.name.startswith("SM_Aiguille du Midi"))
    origin = station.matrix_world.translation
    target = origin + Vector(shot["targetBlenderLocal"])
    yaw, pitch = shot["yaw"], shot["pitch"]
    direction = Vector((-sin(yaw)*cos(pitch), cos(yaw)*cos(pitch), sin(pitch)))
    camera = bpy.data.objects["CAM_Aiguille du Midi and its lift"]
    camera.location = target + shot["distanceInModelUnits"] * direction
    camera.data.type = "PERSP"
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 24
    camera.data.lens = 12 / tan(radians(shot["verticalFovDeg"] / 2))
    look_at(camera, target)
    lamp = next(o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
    lamp.location = Vector(shot["keyDirectionBlender"])
    look_at(lamp, (0, 0, 0))
    scene.camera = camera
    scene.frame_set(1)
    width, height = views["frame"]
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.filepath = "//" + output.name
    bpy.context.view_layer.update()
    marks = {}
    for name, coord in shot["landmarkVerticesBlender"].items():
        local = Vector(coord)
        vertex = min(station.data.vertices, key=lambda v: (v.co-local).length_squared)
        p = world_to_camera_view(scene, camera, station.matrix_world @ vertex.co)
        marks[name] = [p.x * width, (1 - p.y) * height]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".json").write_text(json.dumps(marks, indent=2))
    if save_model:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(output.with_suffix(".blend")), compress=True)
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    render_review(Path(args[0]).resolve(), "--save-model" in args)
