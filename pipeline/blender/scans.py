"""Photographed materials and shared high-resolution meshes for the editable close-ups."""
import bpy
import numpy as np
from mathutils import Matrix,Vector

from scene_tools import ROOT,bump,connect,image_texture,material,node,texture_coords

SOURCE=ROOT/"data/raw/lookdev"


def triplanar(mat,asset,p,scale):
    projection=node(mat,"ShaderNodeVectorMath",asset+" · local scale")
    projection.operation="SCALE"
    projection.inputs["Scale"].default_value=scale
    connect(mat,p,projection.inputs[0])
    layers=[]
    for name,is_color in [("diffuse.jpg",True),("displacement.exr",False),("rough.jpg",False)]:
        tex=image_texture(mat,SOURCE/asset/name,color=is_color)
        tex.projection="BOX"
        tex.projection_blend=.26
        tex.label=asset+" · "+name
        tex.image.name=asset+" · "+name
        connect(mat,projection.outputs[0],tex.inputs["Vector"])
        layers.append(tex.outputs["Color"])
    return layers


def prototypes(asset,name,tree=False):
    """Remove the catalog layout and anchor each source mesh at a reusable local pivot."""
    path=SOURCE/asset/name
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    imported=sorted(set(bpy.data.objects)-before,key=lambda obj:obj.name)
    result=[]
    for obj in imported:
        if obj.type!="MESH":
            continue
        data=obj.data
        data.transform(obj.matrix_world)
        coords=np.empty((len(data.vertices),3),dtype=np.float32)
        data.vertices.foreach_get("co",coords.ravel())
        lo,hi=coords.min(axis=0),coords.max(axis=0)
        pivot=(lo+hi)*.5
        if tree:
            # The fir has a leaning leader, so use the root wood to center the planted tree.
            foot=coords[coords[:,2]<lo[2]+(hi[2]-lo[2])*.032]
            pivot[:2]=np.median(foot[:,:2],axis=0)
            pivot[2]=lo[2]
        size=1/(hi[2]-lo[2]) if tree else 2/max(hi[:2]-lo[:2])
        data.transform(Matrix.Scale(float(size),4) @ Matrix.Translation(-Vector(pivot)))
        data.name="Scan · "+obj.name
        data["source_asset"]=asset
        result.append(data)
    if not result:
        raise ValueError(f"No scan meshes in {path}")
    for obj in imported:
        bpy.data.objects.remove(obj,do_unlink=True)
    if tree:
        part,mask=("twig","twig_alpha.png") if asset=="fir_tree_01" else ("leaves","leaf_alpha.png")
        twig=next(m for m in result[0].materials if part in m.name)
        shader=next(n for n in twig.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        alpha=shader.inputs["Alpha"]
        original=alpha.links[0].from_socket if alpha.is_linked else None
        cutout=image_texture(twig,SOURCE/asset/mask,color=False).outputs["Color"]
        if original is not None:
            both=node(twig,"ShaderNodeMath","Photographed needle silhouette")
            both.operation="MULTIPLY"
            connect(twig,cutout,both.inputs[0])
            connect(twig,original,both.inputs[1])
            cutout=both.outputs[0]
        connect(twig,cutout,alpha)
    return result


def cliff_stone(name,scale):
    mat,shader=material(name,"8c8174",.78)
    diffuse,height,rough=triplanar(mat,"rock_face_03",texture_coords(mat),scale)
    connect(mat,diffuse,shader.inputs["Base Color"])
    connect(mat,rough,shader.inputs["Roughness"])
    bump(mat,shader,height,.33,.026)
    return mat
