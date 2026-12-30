"""Materials, miniature tree instancing and physical cloud lighting shared by the two shots."""
import json
from math import cos, pi, sin

import bpy
import numpy as np
from mathutils import Vector

from scene_tools import (ROOT, MeshParts, area, bump, camera, collection, connect, icosphere, link,
                         look_at, material, mesh, mix_color, node, noise, ramp, rgb,
                         texture_coords, vertex_attribute)
from weather import math_node
from scans import triplanar

RELIEF_PALETTE = json.loads((ROOT/"src/engine/relief-palette.json").read_text(encoding="utf-8"))


def field(name, material_tree):
    attr=node(material_tree, "ShaderNodeAttribute", name)
    attr.attribute_name=name
    return attr


def paint(data, colors, wet, rock, name, carved=False):
    attr=data.color_attributes.new(name="Terrain pigment",type="FLOAT_COLOR",domain="POINT")
    rgba=np.ones((len(data.vertices),4),np.float32)
    rgba[:,:3]=colors.reshape(-1,3)
    attr.data.foreach_set("color",rgba.ravel())
    vertex_attribute(data,"Water and ice",wet)
    vertex_attribute(data,"Exposed mineral",rock)
    mat,bsdf=material(name,"939a69",.73)
    base=field("Terrain pigment",mat).outputs['Color']
    mineral=field("Exposed mineral",mat).outputs['Fac']
    water=field("Water and ice",mat).outputs['Fac']
    coords=texture_coords(mat)
    broad=noise(mat,coords,6.3,4,.63)
    micro=noise(mat,coords,125,2.7,.65)
    strata=node(mat,'ShaderNodeVectorMath','Foliation direction')
    strata.operation='MULTIPLY'
    connect(mat,coords,strata.inputs[0])
    strata.inputs[1].default_value=(8,4,31)
    bands=noise(mat,strata.outputs[0],2.8,3,.61)
    pigment=ramp(mat,broad,[(.20,"aca793"),(.50,"e3dfc8"),(.78,"fff9e6")])
    mottled=mix_color(mat,.45,base,pigment,"MULTIPLY")
    layers=ramp(mat,bands,[(.23,"85827c"),(.45,"cbbda4"),(.69,"f5eed9")])
    shaded=mix_color(mat,mineral,mottled,mix_color(mat,.59,mottled,layers,"MULTIPLY"))
    stone,grain,_=triplanar(mat,"rock_face_03",coords,1.8)
    neutral=node(mat,'ShaderNodeHueSaturation','Cool mineral pigment')
    neutral.inputs['Saturation'].default_value=.30
    connect(mat,stone,neutral.inputs['Color'])
    shaded=mix_color(mat,mineral,shaded,mix_color(mat,.57,shaded,neutral.outputs[0]))
    if carved:
        palette=RELIEF_PALETTE
        lamina=node(mat,'ShaderNodeTexWave','Interrupted stone bedding')
        lamina.bands_direction='DIAGONAL'
        lamina.inputs['Scale'].default_value=5
        lamina.inputs['Distortion'].default_value=8.5
        lamina.inputs['Detail'].default_value=3.5
        lamina.inputs['Detail Scale'].default_value=1.6
        connect(mat,coords,lamina.inputs['Vector'])
        bed=ramp(mat,lamina.outputs['Fac'],[(.08,palette['graniteShade']),(.39,palette['graniteFace']),
                                            (.76,palette['graniteEdge'])])
        shaded=mix_color(mat,mineral,shaded,mix_color(mat,.24,shaded,bed))
        bands=mix_color(mat,.32,bands,lamina.outputs['Fac'])
    connect(mat,shaded,bsdf.inputs['Base Color'])
    connect(mat,mix_color(mat,water,(.84,.84,.84,1),(.33,.33,.33,1)),bsdf.inputs["Roughness"])
    bsdf.inputs['Specular IOR Level'].default_value=.32
    mineral_height=mix_color(mat,.86 if carved else .66,bands,grain)
    microrelief=mix_color(mat,mineral,micro,mineral_height)
    bump(mat,bsdf,microrelief,.25 if carved else .23,.012 if carved else .009)
    data.materials.append(mat)


def tree_prototypes():
    prototypes=bpy.data.collections.new("LIB • spruce, larch and deciduous crowns")
    rng=np.random.default_rng(912)
    for i in range(6):
        p=MeshParts()
        palette=([("2e4838","49654c","638052","87925b"),("3c5236","5d784e","85915b","a4a065")][i%2]
                 if i<3 else [("486141","6a824d","899554","a8a461"),("345742","5d794c","829857","a5a36a")][i%2])
        mats=[]
        for j,s in enumerate((*palette,"745944")):
            leaf, shader=material(f"Canopy {i} tone {j}",s,.89)
            if j < 4:
                grain=noise(leaf,texture_coords(leaf),47,2,.62)
                tonal=ramp(leaf,grain,[(.23,'90a48d'),(.51,'e2dfb7'),(.79,'fff3d1')])
                connect(leaf,mix_color(leaf,.38,rgb(s),tonal,'MULTIPLY'),shader.inputs['Base Color'])
            mats.append(leaf)
        p.branch((0,0,-.06),(0,0,.91),.038,.014,4)
        if i<3:
            for k in range(7):
                h=.16+k*.119
                r=(.31-k*.035)*(1+i*.044)
                rings=[]
                for j in range(13):
                    a=2*pi*j/13+.86*k
                    radius=r*rng.uniform(.78,1.13)
                    rings.append((radius*cos(a),radius*sin(a),h+rng.uniform(-.055,.048)))
                points=rings+[(x*.65,y*.65,z+.135) for x,y,z in rings]+[(.012,0,h+.255)]
                faces=[(j,(j+1)%13,13+(j+1)%13,13+j) for j in range(13)]
                p.add(points,faces+[(13+j,13+(j+1)%13,26) for j in range(13)]+[tuple(range(12,-1,-1))],min(3,k//2))
        else:
            sphere=icosphere(2)
            for j in range(12):
                angle=j*2.40; outer=.21*(1-j/18)
                center=(cos(angle)*outer,sin(angle)*outer,.43+j*.035)
                p.ellipsoid(sphere,center,(.22,.19,.24),angle,int(rng.integers(1,4)),j+i)
        link(f"Tree prototype {i}",mesh(f"Tree form {i}",p.vertices,p.faces,mats,p.slots),prototypes)
    return prototypes


def forest(folder,positions,ups,sizes,types,rng):
    data=bpy.data.meshes.new("Tree root positions")
    data.from_pydata(positions.tolist(),[],[])
    vertex_attribute(data,'Tree scale',sizes)
    inds=data.attributes.new('Species',type='INT',domain='POINT')
    inds.data.foreach_set('value',np.asarray(types,np.int32))
    angles=[]
    for up,a in zip(ups,rng.uniform(-pi,pi,len(positions))):
        q=Vector(up).to_track_quat('Z','Y').to_euler()
        q.rotate_axis('Z',float(a))
        angles.append(tuple(q))
    orientation=data.attributes.new('Tree orientation',type='FLOAT_VECTOR',domain='POINT')
    orientation.data.foreach_set('vector',np.asarray(angles,np.float32).ravel())
    ob=link("Forest • terrain-following tree instances",data,folder)
    graph=bpy.data.node_groups.new("Plant from surveyed root points","GeometryNodeTree")
    for direction in ('INPUT','OUTPUT'):
        graph.interface.new_socket(name="Geometry",in_out=direction,socket_type='NodeSocketGeometry')
    source=graph.nodes.new('NodeGroupInput')
    result=graph.nodes.new('NodeGroupOutput')
    library=graph.nodes.new('GeometryNodeCollectionInfo')
    library.inputs['Collection'].default_value=tree_prototypes()
    library.inputs['Separate Children'].default_value=True
    instance=graph.nodes.new('GeometryNodeInstanceOnPoints')
    instance.inputs['Pick Instance'].default_value=True
    graph.links.new(source.outputs[0],instance.inputs['Points'])
    graph.links.new(library.outputs[0],instance.inputs['Instance'])
    for name,kind,socket in [('Tree scale','FLOAT','Scale'),('Species','INT','Instance Index'),
                              ('Tree orientation','FLOAT_VECTOR','Rotation')]:
        n=graph.nodes.new('GeometryNodeInputNamedAttribute')
        n.data_type=kind
        n.inputs['Name'].default_value=name
        graph.links.new(n.outputs['Attribute'],instance.inputs[socket])
    graph.links.new(instance.outputs[0],result.inputs[0])
    ob.modifiers.new('Live botanical instances','NODES').node_group=graph
    ob['tree_count']=len(positions)


def cloud_crests(folder,globe,ymin,ymax,bottom,top):
    # A field of overlapping soft lobes gives the cloud sea relief at both camera distances.
    rng=np.random.default_rng(4431)
    xs=np.linspace(-36,36,780); ys=np.linspace(ymin,ymax,460)
    x,y=np.meshgrid(xs,ys)
    crests=np.zeros_like(x)
    for scale,number in [(2.4,380),(.92,1800)]:
        layer=np.zeros_like(x)
        for _ in range(number):
            cx,cy=rng.uniform(-37,37),rng.uniform(ymin-1,ymax+1)
            rx=scale*rng.uniform(.60,1.65); ry=rx*rng.uniform(.63,1.2)
            ix=np.searchsorted(xs,[cx-rx,cx+rx]); iy=np.searchsorted(ys,[cy-ry,cy+ry])
            sel=np.s_[iy[0]:iy[1],ix[0]:ix[1]]
            arch=np.maximum(0,1-((x[sel]-cx)/rx)**2-((y[sel]-cy)/ry)**2)**1.45
            layer[sel]=np.maximum(layer[sel],arch*rng.uniform(.52,1.08))
        crests+=layer*(.78 if scale>1 else .27)
    undulation=.18*np.sin(x*.61+np.cos(y*.85))+.105*np.cos(y*.84+x*.45)
    h=bottom+(top-bottom)*(.46+.37*crests+.23*undulation)
    idx=np.arange(x.size).reshape(x.shape)
    quads=np.stack([idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[1:,:-1]],axis=-1).reshape(-1,4)
    m=bpy.data.meshes.new("Cloud bank rolling upper surface")
    m.vertices.add(x.size)
    m.vertices.foreach_set('co',np.stack([x,y,h],axis=-1).astype(np.float32).ravel())
    m.loops.add(quads.size); m.loops.foreach_set('vertex_index',quads.astype(np.int32).ravel())
    m.polygons.add(len(quads)); m.polygons.foreach_set('loop_start',np.arange(0,quads.size,4,dtype=np.int32))
    m.polygons.foreach_set('use_smooth',np.ones(len(quads),bool)); m.update(calc_edges=True)
    mat,bsdf=material("Sunlit cloud crests","fff3df",.96)
    bsdf.inputs["Subsurface Weight"].default_value=.18
    bsdf.inputs["Subsurface Scale"].default_value=.20
    bsdf.inputs["Emission Color"].default_value=(1.0,.89,.73,1)
    bsdf.inputs["Emission Strength"].default_value=.13
    p=texture_coords(mat); vapour=noise(mat,p,2.9,4,.61)
    cloudcolor=ramp(mat,vapour,[(.18,"d6c9bb"),(.51,"f4e7d4"),(.82,"fff8e6")])
    connect(mat,cloudcolor,bsdf.inputs['Base Color']); bump(mat,bsdf,vapour,.31,.13)
    m.materials.append(mat)
    return link("Cloud sea • nested billow crests",m,folder)


def atmosphere(folder,globe):
    scene=bpy.context.scene
    world=bpy.data.worlds.new("Pearl sky • warm horizon and diffuse skylight")
    world.use_nodes=True
    tree=world.node_tree
    sky=tree.nodes.get("Background")
    sky.inputs['Color'].default_value=(.65,.77,1,1)
    sky.inputs['Strength'].default_value=.51
    visible=node(tree,'ShaderNodeBackground')
    view_axis=node(tree, 'ShaderNodeSeparateXYZ', 'Backdrop horizon direction')
    connect(tree, node(tree,'ShaderNodeTexCoord').outputs['Normal'], view_axis.inputs[0])
    heat=math_node(tree,'ADD',math_node(tree,'MULTIPLY',view_axis.outputs['Z'],.63),.52)
    key_sky=ramp(tree,heat,[(.16,'63594d'),(.53,'b8a68e'),(.86,'e7c99b')])
    connect(tree,key_sky,visible.inputs['Color'])
    visible.inputs['Strength'].default_value=1.08
    combine=node(tree,'ShaderNodeMixShader')
    connect(tree,node(tree,'ShaderNodeLightPath').outputs['Is Camera Ray'],combine.inputs[0])
    connect(tree,sky.outputs[0],combine.inputs[1]); connect(tree,visible.outputs[0],combine.inputs[2])
    connect(tree,combine.outputs[0],tree.nodes.get('World Output').inputs[0])
    scene.world=world
    sun=bpy.data.lights.new("Golden morning",'SUN')
    sun.energy=3.35; sun.angle=.11; sun.color=(1,.83,.65)
    ob=bpy.data.objects.new("LGT • low morning sun",sun); folder.objects.link(ob)
    ob.location=(-7,-4,7.5) if globe else (-8,3.0,6.8); look_at(ob,(0,0,0))
    area(folder,"Cool softbox",(6,-3,7),(0,0,0),410,8,(.73,.84,1))
    # A single participating medium produces self-shadowed banks and genuinely translucent edges.
    bottom=-4.17 if globe else -.36
    top=-.87 if globe else 1.13
    if globe:
        ymin,ymax=-15,30
    else:
        ymin,ymax=4.95,34
    crests=cloud_crests(folder,globe,ymin,ymax,bottom,top)
    verts=[(x,y,z) for z in (bottom,top) for x,y in [(-35,ymin),(35,ymin),(35,ymax),(-35,ymax)]]
    cube=mesh("Cloud deck domain",verts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],smooth=False)
    cloud=bpy.data.materials.new('VOL • wind-sheared cumulus sea')
    cloud.use_nodes=True
    t=cloud.node_tree
    t.nodes.clear()
    out=node(t,'ShaderNodeOutputMaterial'); vol=node(t,'ShaderNodeVolumePrincipled')
    connect(t,vol.outputs['Volume'],out.inputs['Volume'])
    vol.inputs['Color'].default_value=(.99,.95,.88,1)
    vol.inputs['Anisotropy'].default_value=.25
    vol.inputs['Emission Color'].default_value=(1,.84,.64,1)
    pos=node(t,'ShaderNodeTexCoord').outputs['Object']
    height=node(t,'ShaderNodeSeparateXYZ')
    connect(t,pos,height.inputs[0])
    h=math_node(t,'MULTIPLY',math_node(t,'SUBTRACT',height.outputs['Z'],bottom),1/(top-bottom))
    large=noise(t,pos,.50 if globe else .33,4.3,.58)
    small=noise(t,pos,2.1,3,.65)
    profile=math_node(t,'ADD',math_node(t,'MULTIPLY',large,1.56),math_node(t,'MULTIPLY',small,.29))
    level=math_node(t,'SUBTRACT',math_node(t,'SUBTRACT',profile,.30),h)
    density=math_node(t,'MULTIPLY',math_node(t,'MAXIMUM',level,0),3.7)
    connect(t,density,vol.inputs['Density'])
    connect(t,math_node(t,'MULTIPLY',density,.09),vol.inputs['Emission Strength'])
    cube.materials.append(cloud)
    bank=link("Cloud sea • procedural volumetric banks",cube,folder)
    for ob in (crests,bank):
        ob.rotation_euler.x=-.48 if globe else -.24
        ob.location.z=.24 if globe else 1.15


def shot(folder,name,eye,target,span):
    cam=camera(folder,name,eye,target,span)
    scene=bpy.context.scene
    cam.data.type="PERSP"
    cam.data.lens=36*float((Vector(eye)-Vector(target)).length)/span
    cam.data.clip_end=170
    scene.camera=cam
    return cam
