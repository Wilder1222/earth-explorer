"""Bake real tree silhouettes, a cliff texture and three lightweight shoreline meshes for both builds."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from scans import SOURCE,prototypes
from scene_tools import ROOT,area,camera,collection,link,look_at

TILE=320


def tree_views(output,directory,masters):
    scene=bpy.context.scene
    rig=collection("Atlas studio")
    cam=camera(rig,"Foliage capture",(0,-4,.57),(0,0,.5),1.25)
    scene.camera=cam
    scene.render.engine="CYCLES"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.cycles.transparent_max_bounces=12
    scene.render.resolution_x=scene.render.resolution_y=TILE
    scene.render.resolution_percentage=100
    scene.render.film_transparent=True
    scene.render.image_settings.color_mode="RGBA"
    scene.view_settings.view_transform="AgX"
    world=bpy.data.worlds.new("Diffuse daylight")
    world.use_nodes=True
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.85
    scene.world=world
    area(rig,"Diffuse sky",(-2,-4,5),(0,0,.5),570,5,(1,.95,.81))
    area(rig,"Leaf rim",(3,2,4),(0,0,.5),430,4,(.79,.90,1))
    atlas=np.zeros((TILE*2,TILE*3,4),dtype="f4")
    spans={}
    for row,(species,source,file) in enumerate([("fir","fir_tree_01","mature.gltf"),("broadleaf","tree_small_02","model.gltf")]):
        if masters:
            model="alps-diorama" if species=="fir" else "miniature-earth"
            mesh_name="Scan · fir_tree_01_a_LOD0" if species=="fir" else "Scan · tree_small_02_LOD0"
            with bpy.data.libraries.load(str(masters/(model+".blend")),link=False) as (available,loaded):
                if mesh_name not in available.meshes:
                    raise ValueError("Master is missing "+mesh_name)
                loaded.meshes=[mesh_name]
            data=loaded.meshes[0]
        else:
            data=prototypes(source,file,tree=True)[0]
        obj=link("Capture "+species,data,rig)
        coords=np.empty((len(data.vertices),3),dtype="f4")
        data.vertices.foreach_get("co",coords.ravel())
        span=max(1.12,float(np.abs(coords[:,:2]).max())*2.16)
        spans[species]=round(span,5)
        cam.data.ortho_scale=span
        for col,position in enumerate([(0,-4,.55),(4,0,.55),(0,-.001,4)]):
            cam.location=position
            look_at(cam,(0,0,.5))
            scene.render.filepath=str(directory/f"{species}-{col}.png")
            bpy.ops.render.render(write_still=True)
            source_img=bpy.data.images.load(scene.render.filepath,check_existing=False)
            pixels=np.empty((TILE,TILE,4),dtype="f4")
            source_img.pixels.foreach_get(pixels.ravel())
            y=(1-row)*TILE
            atlas[y:y+TILE,col*TILE:(col+1)*TILE]=pixels
            bpy.data.images.remove(source_img)
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(data)
    result=bpy.data.images.new("Tree atlas",width=TILE*3,height=TILE*2,alpha=True)
    result.alpha_mode="STRAIGHT"
    result.pixels.foreach_set(atlas.ravel())
    result.filepath_raw=str(output/"canopy-atlas.png")
    result.file_format="PNG"
    result.save()
    return spans


def cliff_tile(output):
    image=bpy.data.images.load(str(SOURCE/"rock_face_03/diffuse.jpg"))
    w,h=image.size
    scale=1024/max(w,h)
    image.scale(round(w*scale),round(h*scale))
    image.filepath_raw=str(output/"rock-grain.jpg")
    image.file_format="JPEG"
    image.save()


def rock_meshes(output):
    stones=prototypes("rock_moss_set_01","model.gltf")
    scene=bpy.context.scene
    rig=collection("Shore stone export")
    for i,shape in enumerate(stones[::2]):
        rock=link(f"Shore stone {i+1}",shape,rig)
        mod=rock.modifiers.new("Retain the scanned silhouette","DECIMATE")
        mod.ratio=.13
        evaluated=rock.evaluated_get(bpy.context.evaluated_depsgraph_get())
        data=evaluated.to_mesh()
        data.calc_loop_triangles()
        uv=data.uv_layers.active.data
        rows=[]
        for tri in data.loop_triangles:
            for j in tri.loops:
                vert=data.vertices[data.loops[j].vertex_index]
                x,y,z=vert.co
                nx,ny,nz=data.corner_normals[j].vector
                u,v=uv[j].uv
                rows.append((x,z,-y,nx,nz,-ny,u,1-v))
        with (output/f"shore-stone-{i}.mesh").open("wb") as stream:
            stream.write(b"ESM1")
            stream.write(len(rows).to_bytes(4,"little"))
            stream.write(np.asarray(rows,dtype="<f4").tobytes())
        evaluated.to_mesh_clear()
    texture=bpy.data.images.load(str(SOURCE/"rock_moss_set_01/textures/rock_moss_set_01_diff_2k.jpg"),check_existing=True)
    texture.scale(1024,1024)
    texture.filepath_raw=str(output/"shore-stone.jpg")
    texture.file_format="JPEG"
    texture.save()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    output=ROOT/"assets/lookdev"
    output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        stage=Path(temp)
        masters=Path(sys.argv[sys.argv.index("--")+1]).resolve() if "--" in sys.argv else None
        spans=tree_views(stage,stage,masters)
        for shot in stage.glob("*-?.png"):
            shot.unlink()
        cliff_tile(stage)
        rock_meshes(stage)
        files={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(stage.glob("*"))}
        meta={"schemaVersion":1,"version":"scans-1","sources":["fir_tree_01","tree_small_02","rock_face_03","rock_moss_set_01"],
              "license":"CC0-1.0","sourceLock":"pipeline/config/lookdev-sources.json","canopySpans":spans,"files":files}
        (stage/"lookdev.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
        for path in sorted(stage.iterdir(),key=lambda p:p.name=="lookdev.json"):
            path.replace(output/path.name)
        print("RUNTIME_LOOKDEV",json.dumps(meta))


main()
