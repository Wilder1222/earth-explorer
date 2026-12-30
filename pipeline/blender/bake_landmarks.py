"""Bake the atlas's original geometry into compact standalone landmark meshes."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas_landmarks import colosseum, eiffel, midi
from scene_tools import ROOT, collection


def write_mesh(ob, path, orientation):
    data=ob.data
    data.calc_loop_triangles()
    rows=[]
    pigment=data.color_attributes.get('Summit pigment')
    for tri in data.loop_triangles:
        tint=data.materials[tri.material_index].diffuse_color[:3]
        for loop in tri.loops:
            index=data.loops[loop].vertex_index
            p=data.vertices[index].co
            normal=data.corner_normals[loop].vector
            color=pigment.data[index].color[:3] if pigment else tint
            rows.append((*orientation(*p), *orientation(*normal), *color))
    vertices,indices=np.unique(np.asarray(rows,dtype='<f4').round(6),axis=0,return_inverse=True)
    if len(vertices)>65535:
        raise ValueError("Landmark exceeds the 16-bit index budget: "+path.name)
    payload=(struct.pack('<4sII',b'ELM2',len(vertices),len(indices))
             +vertices.astype('<f4',copy=False).tobytes()+indices.astype('<u2').tobytes())
    path.write_bytes(payload)
    return {"bytes":len(payload),"sha256":sha256(payload).hexdigest(),"triangles":len(rows)//3}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sites=collection('Runtime architectural landmark sources')
    tower=eiffel(sites,(0,0,0))
    arena=colosseum(sites,(0,0,0))
    # Local station and gondola meshes are invariant under the alpine scene's terrain transforms.
    midi(sites,lambda lon,lat: ((6.8875-lon)*39.4,(45.8789-lat)*56.55),lambda lon,lat: -1,0)
    source=[
        ('eiffel-tower',tower,lambda x,y,z:(x,z,-y)),
        ('colosseum',arena,lambda x,y,z:(x,z,-y)),
        ('aiguille-station',next(o for o in sites.objects if o.name.startswith('SM_Aiguille')),
         lambda x,y,z:(-x,z,y)),
        ('aiguille-gondola',next(o for o in sites.objects if o.name.startswith('SM_Lift • red')),
         lambda x,y,z:(-x,z,y)),
        ('aiguille-granite',next(o for o in sites.objects if o.name.startswith('SM_Summit granite')),
         lambda x,y,z:(-x,z,y)),
    ]
    out=ROOT/'assets/landmarks'
    out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        stage=Path(folder)
        entries={}
        for name,obj,orient in source:
            path=stage/(name+'.mesh')
            entries[path.name]=write_mesh(obj,path,orient)
        manifest=stage/'landmarks.json'
        manifest.write_text(json.dumps({"schemaVersion":1,"source":"pipeline/blender/atlas_landmarks.py","files":entries},
                                       indent=2)+'\n',encoding='utf-8')
        for name in entries:
            (stage/name).replace(out/name)
        manifest.replace(out/manifest.name)
        print('RUNTIME_LANDMARKS',json.dumps(entries))


main()
