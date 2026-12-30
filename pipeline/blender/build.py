"""Build and render either Earth Explorer authoring scene in an isolated Blender process."""
import argparse
import json
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import alps
import earth
from scene_tools import ASSETS, ROOT
from weather import FPS, FRAMES


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", choices=["earth", "alps", "europe", "mont-blanc"])
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--output-dir",type=Path)
    return parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])


def render_settings(scene, variant, draft):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 9 if draft else 36
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .08 if draft else .043
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 6
    scene.cycles.volume_bounces = 2
    scene.cycles.sample_clamp_indirect = 3.0
    scene.render.fps=FPS
    scene.frame_start,scene.frame_end=1,FRAMES
    scene.render.resolution_x,scene.render.resolution_y = (1392,1392) if variant=="earth" else (1536,1024)
    scene.render.resolution_percentage = 54 if draft else 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .0
    sky = bpy.data.worlds.new("Studio neutral world")
    if sky.node_tree is None:
        sky.use_nodes = True
    light = next(n for n in sky.node_tree.nodes if n.type == "BACKGROUND")
    light.inputs["Color"].default_value=(.69,.73,.78,1)
    light.inputs["Strength"].default_value=.35
    scene.world=sky
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=.075


def prepare_viewport():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_perspective="CAMERA"
                area.spaces.active.overlay.show_overlays=False
                area.spaces.active.shading.color_type="MATERIAL"


def arrange_nodes(tree):
    """Lay out the branching weather fields and material layers for editing in the node editor."""
    ends=[n for n in tree.nodes if n.type in {"OUTPUT_MATERIAL","GROUP_OUTPUT"}]
    depths={}
    def walk(n,depth):
        if depths.get(n,-1)>=depth:
            return
        depths[n]=depth
        for socket in n.inputs:
            for edge in socket.links:
                walk(edge.from_node,depth+1)
    for last in ends:
        walk(last,0)
    heights={}
    for n,depth in depths.items():
        y=heights.get(depth,0)
        n.location=(-depth*245,y)
        heights[depth]=y-(540 if n.type.startswith("TEX_") or n.type.startswith("BSDF_") else 280)


def main():
    args=arguments()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name="Earth Explorer · " + args.scene
    meta=json.loads((ASSETS/"geography.json").read_text(encoding="utf-8"))
    render_settings(scene,args.scene,args.draft)
    atlas = args.scene in {"europe", "mont-blanc"}
    if atlas:
        from atlas_terrain import europe_scene, massif_scene
        scene.render.resolution_x,scene.render.resolution_y = ((1200,1500) if args.scene=="europe" else (1536,1024))
        scene.cycles.samples=12 if args.draft else 40
        scene.cycles.adaptive_threshold=.055 if args.draft else .032
        scene.cycles.volume_bounces=1
        scene.cycles.volume_max_steps=128
        scene.frame_end=112
        (europe_scene if args.scene=="europe" else massif_scene)()
    else:
        (earth if args.scene=="earth" else alps).build(meta)
    scene.frame_set(1)
    for material in bpy.data.materials:
        if material.node_tree:
            arrange_nodes(material.node_tree)
    for tree in bpy.data.node_groups:
        if tree.name.endswith("density field"):
            arrange_nodes(tree)
    notes = bpy.data.texts.new("DATA_AND_ATTRIBUTION")
    notes.write((ROOT/"assets"/"LICENSE-NOTES.txt").read_text(encoding="utf-8"))
    if atlas:
        notes.write("\nOriginal modelled architecture, vegetation, cloud volumes and materials. "
                    "Landscape relief and architecture have separate artistic scale exaggeration. "
                    "The European globe uses a regional focus projection. The alpine cable route, "
                    "glacial detail and station buildings are schematic.\n"
                    "Site references: https://www.toureiffel.paris/en/the-monument ; "
                    "https://colosseo.it/en/area/the-colosseum/ ; "
                    "https://aiguilledumidi.montblancnaturalresort.com/en\n"
                    "River and lake cartography: Natural Earth 1:10m, public domain. "
                    "https://www.naturalearthdata.com/downloads/10m-physical-vectors/ "
                    "https://www.naturalearthdata.com/about/terms-of-use/\n")
    prepare_viewport()
    name={"earth":"miniature-earth", "alps":"alps-diorama", "europe":"europe-atlas",
          "mont-blanc":"mont-blanc-atlas"}[args.scene]
    directory=ROOT/"models"
    if args.draft:
        directory=ROOT/"reports"/"blender-lookdev"
    if args.output_dir:
        directory=args.output_dir.resolve()
    directory.mkdir(exist_ok=True,parents=True)
    scene.render.filepath="//"+name+".png"
    bpy.ops.wm.save_as_mainfile(filepath=str(directory/(name+".blend")),compress=True)
    stats={
        "meshes":sum(len(m.polygons) > 0 for m in bpy.data.meshes),
        "vertices":sum(len(m.vertices) for m in bpy.data.meshes),
        "faces":sum(len(m.polygons) for m in bpy.data.meshes),
        "mesh_instances":sum(obj.type=="MESH" for obj in scene.objects),
        "materials":len(bpy.data.materials),"cameras":sum(obj.type=="CAMERA" for obj in scene.objects),
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "packed_images":[img.name for img in bpy.data.images if img.packed_file],
    }
    print("SCENE_REPORT "+json.dumps(stats),flush=True)
    if not args.skip_render:
        bpy.ops.render.render(write_still=True)
        if not args.draft:
            detail={"earth":"Atlantic shelf detail", "alps":"Alps water detail",
                    "europe":"Italy and the Roman amphitheatre", "mont-blanc":"Aiguille du Midi and its lift"}
            scene.camera=bpy.data.objects["CAM_"+detail[args.scene]]
            if atlas:
                scene.render.resolution_x,scene.render.resolution_y=1120,800
            scene.render.filepath=str(directory/(name+"-detail.png"))
            bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    main()
