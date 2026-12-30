"""Run with Blender --background --factory-startup --python-exit-code 1 -P pipeline/heritage_models.py"""
import bpy, bmesh, math, struct, random
from math import pi, sin, cos
from pathlib import Path
from mathutils import Matrix
assert bpy.app.background, 'Run in a separate background process'
bpy.ops.wm.read_factory_settings(use_empty=True)
root=Path(__file__).resolve().parents[1]
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1
scene['notes']='Illustrative architecture in metres. X east, Y north, Z up. Each model exports around its own local origin.'
def collection(name):
    c=bpy.data.collections.new('COL_'+name)
    scene.collection.children.link(c)
    return c
ref=collection('Reference')
block=collection('Blockout')
ref.hide_viewport=block.hide_viewport=ref.hide_render=block.hide_render=True
rng=random.Random(217)
palette={}
models={}
def stone(hexcolor):
    if hexcolor in palette:return palette[hexcolor]
    m=bpy.data.materials.new('Ochre_%06X'%hexcolor)
    c=tuple(((hexcolor>>n&255)/255)**2.2 for n in (16,8,0))+(1.,)
    m.diffuse_color=c
    m.use_nodes=True
    shader=next(node for node in m.node_tree.nodes if node.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=c
    shader.inputs['Roughness'].default_value=.85
    palette[hexcolor]=m
    return m

def solid(label,pts,faces,col,bevel=0,group=None):
    mesh=bpy.data.meshes.new(label)
    mesh.from_pydata(pts,[],faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert all(e.is_manifold for e in bm.edges)
    bm.to_mesh(mesh)
    bm.free()
    obj=bpy.data.objects.new('SM_'+label,mesh)
    (group or geo).objects.link(obj)
    obj.location.x=offset
    mesh.materials.append(stone(col))
    obj['pigment']=hex(col)
    if bevel:
        mod=obj.modifiers.new('Worn edge · preserve primary silhouette','BEVEL')
        mod.width=bevel
        mod.segments=1
    return obj
def rings(name,sections,col,bevel=0,group=None):
    n=len(sections[0])
    pts=sum(sections,[])
    faces=[tuple(range(n)),tuple(range(len(pts)-n,len(pts)))]
    for k in range(len(sections)-1):
        for j in range(n):
            a=k*n+j
            b=k*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    return solid(name,pts,faces,col,bevel,group)
def box(name,x,y,z,w,d,h,col,bevel=0,top=1,rot=0,group=None):
    return rings(name,[[(x+(cos(rot)*i*w-sin(rot)*j*d)*r*.5,y+(sin(rot)*i*w+cos(rot)*j*d)*r*.5,z+q) for i,j in [(-1,-1),(-1,1),(1,1),(1,-1)]] for q,r in [(0,1),(h,top)]],col,bevel,group)
def begin(model,x):
    global geo,offset
    offset=x
    geo=collection('Geo_'+model)
    models[model]=(geo,offset)
begin('kukulkan',-50)
box('OneMetre',0,0,0,1,1,1,0xcdd4c4,group=ref)
box('CastilloEnvelope',0,0,0,55.5,55.5,24,0xbc956a,top=.32,group=block)
box('Plaza',0,0,-2.8,63,63,2.92,0xd5b684,.1)
for i in range(9):
    size=55.5-i*4.72
    z=24*i/9
    box('Talud',0,0,z,size,size,2.53,rng.choice([0xc59460,0xbe9262,0xcba673]),.07,1-1.52/size)
    box('Tablero',0,0,z+2.36,size-1,size-1,.33,0xf2d598,.065)
    for j in range(4):
        a=j*pi/2
        for k in range(4,int(size/2)-2,2):
            for sign in [-1,1]:
                x=sign*(k+1)
                y=size/2-.35
                box('Recess',x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),z+1.04,1.64,.31,.87,0x996941,rot=a)
for j in range(4):
    a=j*pi/2
    def stair(x,y,z,w,d,h,col):
        return box('Escalinata',x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),z,w,d,h,col,rot=a)
    for i in range(91):
        y=29-i*.228
        z=i*24/91
        stair(0,y,-.08,5.76,.232,z+.38,0xe5c78e if i%4 else 0xdbb782)
    for sign in [-1,1]:
        x=sign*3.42
        rings('Balustrade',[[(u*cos(a)-v*sin(a),v*cos(a)+u*sin(a),z) for v,z in [(29.5,0),(29.5,1.02),(8.25,24.98),(8.25,0)]] for u in (x-.54,x+.54)],0xd3ad74,.06)
        stair(x,29.72,.05,1.46,1.9,1.05,0xd8b37a)
    stair(0,5.57,24.14,3.24 if not j else 2.08,.1,3.4,0x493524)
box('Sanctuary',0,0,24,11.1,11.1,4.3,0xd5ac70,.08)
for z,w,h,c in [(28,11.7,.4,0xffdfaa),(28.4,11.3,1.2,0xb98d58),(29.55,12,.45,0xedd29f)]:
    box('TempleFrieze',0,0,z,w,w,h,c,.04)
for x in [-.92,.92]: box('SerpentPillar',x,5.82,24,.42,.52,3.8,0xf1cf98,.06)
begin('parthenon',50)
box('NaosEnvelope',0,0,0,69.5,30.9,15,0xc7ab86,group=block)
for i in range(4):
    box('Crepidoma',0,0,-3 if i==0 else (i-1)*.41,73.4-i*1.12,35-i*1.12,3 if i==0 else .41,0xd9b991 if i%2 else 0xf2dabc,.046)
def column(x,y,h=10.42):
    color=rng.choice([0xedd7b3,0xf5e5c5,0xe1cba8,0xf2d4a5,0xe5cc9c])
    path=[]
    for z,r in [(0,.96),(.36,.96),(min(2,h*.42),.948),(h-.22,.747),(h,.744)]:
        path.append([(x+cos(a*pi/20)*r*(1 if a%2 else .945),y+sin(a*pi/20)*r*(1 if a%2 else .945),1.23+z) for a in range(40)])
    rings('DoricFlutedShaft',path,color)
    if h>9:
        rings('Echinus',[[(x+cos(a*pi/10)*r,y+sin(a*pi/10)*r,1.23+z) for a in range(20)] for z,r in [(h-.45,.762),(h-.33,1.07),(h,1.14)]],color)
        box('Abacus',x,y,h+1.23,2.3,2.3,.33,0xf6e8cb,.042)
for sign in [-1,1]:
    for i in range(17):
        x=(i-8)*4.2
        column(x,sign*14.35,10.42 if i not in ([6,8,9] if sign==1 else [7,8,9,10]) else rng.uniform(1.8,6))
    for j in range(1,7):column(sign*33.6,(j-3.5)*4.1)
    for j in range(6):column(sign*26.7,(j-2.5)*4.1)
    for x in [-33.6,-26.7]:
        box('EndArchitrave',x*sign,0,11.98,2.25,30.84,2.63,0xc4a17d,.07)
        for k in range(-7,8):box('Triglyph',x*sign,(k)*2.02,13.08,2.48,.7,1.49,0xf1debf,.04)
        box('Cornice',x*sign,0,14.55,2.82,31.62,.45,0xf9e5bd,.05)
    for end in [-1,1]:
        length=24 if sign<0 else 21
        cx=end*(34.55-length/2)
        box('Architrave',cx,sign*14.35,11.98,length,2.22,2.65,0xd4b892,.056)
        for j in range(int(length/2.1)):box('Triglyph',end*(32.5-2.1*j),sign*14.35,13.08,.71,2.47,1.5,0xf2debb,.032)
        box('Geison',cx,sign*14.35,14.61,length,2.7,.42,0xffebcf,.03)
        for j in range(5):
            box('Cella',sign*(21-3.2*j),end*10,1.23,3.21,1.32,10.29 if j<3 else (7-j)*1.63,0xc5a37d,.05)
    for end in [-1,1]:
        for i in range(5 if sign>0 else 10):
            box('RakingCornice',sign*33.6,end*(14.7-i*1.47),14.95,2.48,1.48,.45+i*.319,0xf3dfc3,.03)
for j in range(36):
    box('FallenBlock',rng.uniform(-8,9),rng.uniform(-12,12),1.23,rng.uniform(.8,2),rng.uniform(.47,1.18),rng.uniform(.35,.84),0xd6b88c,.06,rot=rng.random()*pi)
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
for model,(instances,origin) in models.items():
    raw=bytearray()
    for obj in instances.objects:
        result=obj.evaluated_get(graph)
        mesh=result.to_mesh()
        mesh.calc_loop_triangles()
        tint=int(obj['pigment'],16)
        vertices=[v.co for v in mesh.vertices]
        for tri in mesh.loop_triangles:
            assert tri.area>0
            for vid in tri.vertices:
                x,y,z=vertices[vid]
                raw+=struct.pack('<hhh',round(x*500),round(z*500),round(-y*500))
            raw+=struct.pack('BBB',tint>>16,(tint>>8)&255,tint&255)
        result.to_mesh_clear()
    print(model,len(instances.objects),'objects',len(raw)//21,'triangles')
    (root/'assets/landmarks'/(model+'.tri')).write_bytes(raw)
scene['credits']='Earth Explorer · original hand-built symbols with simplified silhouettes'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'assets/landmarks/heritage.blend'))
