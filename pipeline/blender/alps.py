"""Alpine cutaway, with a separate scenic watercourse over georeferenced terrain."""
from math import pi
import bpy
from mathutils import Matrix,Vector
import numpy as np

from scene_tools import (
    ASSETS, MeshParts, bilinear, bump, camera, collection, connect, icosphere,
    link, material, mesh, mix_color, node, noise, ramp, rgb, rock_material, outcrop_models,
    studio, texture_coords, tree_models, vertex_attribute,
)
from weather import flowing_ripples, math_node, valley_mist
from scans import cliff_stone,prototypes as scan_prototypes,triplanar

HALF_X, HALF_Y = 4.12, 2.88
LAKE_LEVEL = .145
FOUNDATION = -.32
PATH_X = np.array([-2.46,-1.72,-1.29,-.82,-.32,.24,.77,1.24,1.74,2.14,2.65])
PATH_Y = np.array([-.64,-.55,-.60,-.58,-.31,-.44,-.60,-.77,-.68,-1.01,-1.16])
RIVER_PROFILE = [(-2.46,.145),(-1.34,.145),(-1.22,.152),(-1.173,.219),(-.954,.228),
                 (-.915,.230),(-.867,.312),(-.37,.322),(.24,.348),(.47,.365),
                 (.537,.422),(.77,.46),(1.24,.53),(1.74,.66),(2.14,.91),(2.65,1.23)]
CASCADE_X = (-1.20,-.895,.505)
HUT_X,HUT_Y = -1.06,-1.21


def stream_axis(x):
    center = np.interp(x, PATH_X, PATH_Y) + .035*np.sin(x*10)
    xp,zp=zip(*RIVER_PROFILE)
    level=np.interp(x,xp,zp)
    return center, level


def edge_ratio(x,y):
    edge = (np.abs(x/HALF_X)**5.1 + np.abs(y/HALF_Y)**5.1)**.2
    return edge/(1 + .019*np.sin(1.75*x + 1.4*y) + .012*np.sin(4.3*y - 2.1*x))


def outline(x,y):
    return edge_ratio(x,y)<1


def basin(x,y):
    y0 = -.64 + .29*np.sin((x+3.13)*2) + .06*np.sin(x*8)
    px = (x+3.13)/1.84
    py = (y-y0)/(1.21+.11*np.cos(x*4))
    return 1 - px*px - py*py + .050*np.sin(17*x+7*y) + .038*np.cos(11*x-9*y)


class AlpineField:
    def __init__(self, info):
        self.info = info
        heights = np.fromfile(ASSETS/"alps-height.i16", dtype="<i2")
        self.original = heights.reshape(2,info["height"],info["width"])[0]
        self.cover = np.fromfile(ASSETS/"alps-cover.u8",dtype="u1").reshape(info["height"],info["width"])

    def geography(self,x,y):
        u = x/(2*HALF_X)+.5
        v = .5 - y/(2*HALF_Y)
        return bilinear(self.original,u,v)

    def classes(self,x,y):
        u = x/(2*HALF_X)+.5
        v = .5 - y/(2*HALF_Y)
        ix = np.clip((u*self.info["width"]).astype(int),0,self.info["width"]-1)
        iy = np.clip((v*self.info["height"]).astype(int),0,self.info["height"]-1)
        return self.cover[iy,ix]

    def relief(self,x,y):
        meters = self.geography(x,y)
        land = (meters-362)/1000 * .38
        # A design layer changes the foreground silhouette while the original elevation stays on the mesh.
        x0 = np.asarray(x)
        y0 = np.asarray(y)
        hills = .028 * np.sin(x0*4.3+y0*9.9) * np.sin(y0*6.4-x0*10.2)
        base = np.maximum(0, land + hills)
        rim=np.clip((edge_ratio(x0,y0)-.79)/.21,0,1)
        rim=rim*rim*(3-2*rim)
        base=base*(1-.76*rim)+.045*rim
        waters = basin(x0,y0)
        foothill = LAKE_LEVEL + np.clip(-waters,0,1.75)*(.10 + .051*np.sin(y0*8+x0*.6))
        weight = np.clip(waters*1.6 + 1.03,0,1)
        lakebed = LAKE_LEVEL - .04 - np.clip(waters,0,1) * .32
        combined = np.where(waters > 0,lakebed,base * (1-weight)+foothill*weight)
        center, level = stream_axis(x0)
        halfwidth = .29 + .12*np.maximum(0,1 - ((x0+1.27)/1.65)**2)
        distance = np.abs(y0-center)
        blend = np.exp(-(distance/halfwidth)**2.0) * np.clip((2.76-x0)*2.5,0,1) * np.clip((x0+2.45)*3.0,0,1)
        trench = level - .043 + .18 * np.minimum(distance/halfwidth,1.5)**1.45
        riverbed = combined * (1-blend) + trench * blend
        land=np.where(waters > .001, combined, riverbed)
        meadow=np.clip((.41-np.hypot(x0-HUT_X,(y0-HUT_Y)*1.15))/.21,0,1)
        meadow=meadow*meadow*(3-2*meadow)
        return land*(1-meadow)+.347*meadow


def quad_grid(kept):
    ny,nx=kept.shape
    flat=np.arange(nx*ny).reshape(ny,nx)
    valid=kept[:-1,:-1]&kept[1:,:-1]&kept[:-1,1:]&kept[1:,1:]
    quad=np.column_stack([flat[:-1,:-1][valid],flat[:-1,1:][valid],flat[1:,1:][valid],flat[1:,:-1][valid]])
    ji,remapped=np.unique(quad,return_inverse=True)
    return ji,remapped.reshape(-1,4)


def rim_faces(quad):
    edges=set()
    for a,b,c,d in quad:
        for edge in ((a,b),(b,c),(c,d),(d,a)):
            if edge[::-1] in edges:
                edges.remove(edge[::-1])
            else:
                edges.add(edge)
    return sorted(edges)


def terrain_material():
    mat, bsdf = material("Alpine pigment", "6f7746", .88)
    pigment = node(mat, "ShaderNodeVertexColor", "Baked color from land cover, altitude and slope")
    pigment.layer_name = "pigment"
    p = texture_coords(mat)
    grain = noise(mat, p, 21, 4, .67)
    fine = noise(mat, p, 115, 3, .68)
    color = ramp(mat, grain, [(.15,"716352"),(.44,"cbbd9b"),(.82,"fff5d9")])
    strata=node(mat,"ShaderNodeVectorMath","Tilted schist foliation")
    strata.operation="MULTIPLY"
    strata.inputs[1].default_value=(11,7,47)
    connect(mat,p,strata.inputs[0])
    folds=noise(mat,strata.outputs[0],1.4,3,.62)
    bed=ramp(mat,folds,[(.20,"596372"),(.44,"8c8a84"),(.57,"d7c7aa"),(.80,"eee3cb")])
    rock=node(mat,"ShaderNodeAttribute","Exposed rock mask")
    rock.attribute_name="outcrop"
    stone,relief,stone_rough=triplanar(mat,"rock_face_03",p,1.65)
    moss,humus,soil_rough=triplanar(mat,"forest_ground_04",p,2.2)
    soil=node(mat,"ShaderNodeAttribute","Forest floor and exposed soil")
    soil.attribute_name="forest_soil"
    base=mix_color(mat,.34,pigment.outputs["Color"],color,"MULTIPLY")
    organic=mix_color(mat,soil.outputs["Fac"],base,mix_color(mat,.54,base,moss,"MULTIPLY"))
    mineral_hue=node(mat,"ShaderNodeHueSaturation","Cool, weathered alpine stone")
    mineral_hue.inputs["Saturation"].default_value=.48
    connect(mat,stone,mineral_hue.inputs["Color"])
    mineral=mix_color(mat,.18,mineral_hue.outputs[0],rgb("526572"),"COLOR")
    mineral=mix_color(mat,.18,mineral,bed,"MULTIPLY")
    bedded=mix_color(mat,rock.outputs["Fac"],organic,mix_color(mat,.76,base,mineral))
    connect(mat,mix_color(mat,rock.outputs["Fac"],soil_rough,stone_rough),bsdf.inputs["Roughness"])
    shallow=node(mat,"ShaderNodeAttribute","Submerged lake bed")
    shallow.attribute_name="underwater"
    cells=node(mat,"ShaderNodeTexVoronoi","Shallow water caustic network")
    cells.voronoi_dimensions="2D"
    cells.feature="DISTANCE_TO_EDGE"
    cells.inputs["Scale"].default_value=14
    connect(mat,p,cells.inputs["Vector"])
    thread=ramp(mat,cells.outputs["Distance"],[(0,"ffffff"),(.025,"b4d5c1"),(.071,"101b1b")])
    glint=flowing_ripples(mat,p,(9,13,0),2)
    wet_light=math_node(mat,"MULTIPLY",math_node(mat,"MULTIPLY",thread,glint),shallow.outputs["Fac"])
    connect(mat,mix_color(mat,wet_light,bedded,rgb("b1dfc3")),bsdf.inputs["Base Color"])
    carved=mix_color(mat,rock.outputs["Fac"],mix_color(mat,.48,fine,humus),mix_color(mat,.78,folds,relief))
    bump(mat,bsdf,carved,.38,.040)
    return mat


def strata_material():
    mat, bsdf = material("Exposed strata", "a48865", .86)
    p = texture_coords(mat)
    waves = node(mat,"ShaderNodeTexWave")
    waves.bands_direction = "Z"
    waves.inputs["Scale"].default_value = 3.1
    waves.inputs["Distortion"].default_value = 8.7
    waves.inputs["Detail Scale"].default_value = 1.35
    connect(mat,p,waves.inputs["Vector"])
    detail = noise(mat,p,35,3)
    stone = ramp(mat,waves.outputs["Fac"],[(.10,"84796d"),(.31,"998b79"),(.82,"b2a18b")])
    face,height,rough=triplanar(mat,"rock_face_03",p,1.27)
    connect(mat,mix_color(mat,.47,face,stone,"MULTIPLY"),bsdf.inputs["Base Color"])
    connect(mat,rough,bsdf.inputs["Roughness"])
    bump(mat,bsdf,mix_color(mat,.80,mix_color(mat,.67,waves.outputs["Fac"],detail),height),.45,.055)
    return mat


def alpine_colors(field,x,y,z,raw):
    code = field.classes(x,y)
    gy,gx = np.gradient(z, y[1,0]-y[0,0], x[0,1]-x[0,0])
    slope = np.hypot(gx,gy)
    mixed = np.clip(.56+.22*np.sin(x*2.6-y*3.5)+.14*np.sin(x*7.2+y*9.8),0,1)
    colors = []
    for hex_a,hex_b,t in [
        ("506837","829449",mixed),("354f32","5c733e",mixed),
        ("686c75","a39a86",mixed),("b8cadd","fcfaf1",mixed),
        ("517976","a7ab81",mixed)
    ]:
        a,b = np.array(rgb(hex_a)[:3]),np.array(rgb(hex_b)[:3])
        colors.append(a + (b-a)*t[...,None])
    grass,trees,stone,snow,sand = colors
    land=np.where((code == 10)[...,None],trees,grass)
    rock=np.maximum((code==60)*.98,np.clip((slope-.30)/1.26,0,.97)) * np.clip((raw-990)/1400,.14,1)
    rock *= np.where(code==10,.40,1)
    land += (stone-land)*rock[...,None]
    snowline=2670 + np.clip(-gy,-1,1)*210 + (mixed-.5)*190
    ice=np.clip(np.maximum((code==70)*.99,(raw-snowline)/570*(1.17-np.minimum(slope,1.4)*.29)),0,1)
    land += (snow-land)*ice[...,None]
    land=np.where((basin(x,y)>.004)[...,None],sand,land)
    return np.concatenate([land,np.ones((*land.shape[:2],1))],axis=2),rock*(1-ice)


def scenic_terrain(folder, field):
    x,y=np.meshgrid(np.linspace(-HALF_X*1.03,HALF_X*1.03,972),np.linspace(-HALF_Y*1.03,HALF_Y*1.03,706))
    kept=outline(x,y)
    vertex_ids,quads=quad_grid(kept)
    rim=rim_faces(quads)
    # Round the section cut in plan so the edge does not expose the square sampling grid.
    pairs = {}
    for a,b in rim:
        pairs.setdefault(a,[]).append(b)
        pairs.setdefault(b,[]).append(a)
    perimeter = sorted(pairs)
    planar = np.column_stack([x.ravel()[vertex_ids],y.ravel()[vertex_ids]])
    for _ in range(5):
        targets = np.array([planar[pairs[i]].mean(axis=0) for i in perimeter])
        planar[perimeter] += (targets - planar[perimeter]) * .58
    x.ravel()[vertex_ids],y.ravel()[vertex_ids]=planar.T
    meters=field.geography(x,y)
    visual=field.relief(x,y)
    points=np.stack([x,y,visual],axis=-1).reshape(-1,3)[vertex_ids]
    colors,outcrop=alpine_colors(field,x,y,visual,meters)
    colors=colors.reshape(-1,4)[vertex_ids]
    top_count=len(points)
    parts=MeshParts()
    parts.add(points.tolist(),quads.tolist(),0)
    original_rim=sorted({index for edge in rim for index in edge})
    index_for={value:i for i,value in enumerate(original_rim)}
    previous=original_rim
    original=points[original_rim]
    slices=[(-.046,1.004),(-.10,1.008),(-.137,1.002),(-.176,1.008),(-.242,1.003),(FOUNDATION,.980)]
    for level,scale in slices:
        start=len(parts.vertices)
        current=list(range(start,start+len(original_rim)))
        vox=original.copy()
        vox[:,:2]*=scale
        vox[:,2]=level + .020*(np.sin(vox[:,0]*5.7)*np.cos(vox[:,1]*6.6))*(level>FOUNDATION)
        parts.vertices.extend(vox.tolist())
        parts.faces.extend([(previous[index_for[b]],previous[index_for[a]],current[index_for[a]],current[index_for[b]]) for a,b in rim])
        parts.slots.extend([1]*len(rim))
        previous=current
    middle=len(parts.vertices)
    parts.vertices.append((0,0,FOUNDATION))
    parts.faces.extend([(previous[index_for[b]],previous[index_for[a]],middle) for a,b in rim])
    parts.slots.extend([1]*len(rim))
    data=mesh("Alpine geological cutaway",parts.vertices,parts.faces,[terrain_material(),strata_material()],parts.slots)
    attribute=data.color_attributes.new(name="pigment",type="FLOAT_COLOR",domain="POINT")
    attribute.data.foreach_set("color",np.vstack([colors,np.tile(rgb("8b7558"),(len(parts.vertices)-top_count,1))]).astype("f4").ravel())
    padding=np.zeros(len(parts.vertices)-top_count)
    vertex_attribute(data,"outcrop",np.r_[outcrop.ravel()[vertex_ids],padding])
    soil=np.where(field.classes(x,y)==10,.82,.25)*np.clip((2750-meters)/640,0,1)
    vertex_attribute(data,"forest_soil",np.r_[soil.ravel()[vertex_ids],padding])
    vertex_attribute(data,"underwater",np.r_[np.clip(basin(x,y)*4,0,1).ravel()[vertex_ids],padding])
    vertex_attribute(data,"source_elevation_m",
        np.r_[meters.ravel()[vertex_ids],np.full(len(parts.vertices)-top_count,-9999)])
    surface=link("Alpine geological cutaway",data,folder)
    surface["geography"] = "Copernicus DEM and ESA WorldCover, WGS84"
    surface["visual_edit"] = "Concept relief, wetland and coastal cutaway design"
    return x,y,visual,kept


def snow_cornices(folder,field,x,y,z,kept):
    """Snow deposits have an exposed edge and a small thickness on cold high ridges."""
    meters=field.geography(x,y)
    gy,gx=np.gradient(z,y[1,0]-y[0,0],x[0,1]-x[0,0])
    grade=np.hypot(gx,gy)
    snowline=2940+np.clip(-gy,-1,1)*210+87*np.sin(x*16+y*9)+43*np.cos(23*y)
    pack=np.clip((meters-snowline)/560,0,1)*np.clip((3.1-grade)/2.2,.09,1)
    ids,faces=quad_grid(kept & (edge_ratio(x,y)<.956) & (pack>.14))
    rim=rim_faces(faces)
    width=len(ids)
    mass=pack.ravel()[ids]
    top=np.column_stack([x.ravel()[ids],y.ravel()[ids],z.ravel()[ids]+.005+.027*mass])
    base=top.copy()
    base[:,2]=z.ravel()[ids]-.009
    cap,shader=material("Wind packed ridge snow","e9eff1",.62)
    p=texture_coords(cap)
    crystal=noise(cap,p,84,2,.65)
    pigment=ramp(cap,noise(cap,p,9,3,.60),[(.17,"b6cad7"),(.53,"eef2f1"),(.81,"fffbee")])
    connect(cap,pigment,shader.inputs["Base Color"])
    bump(cap,shader,crystal,.17,.009)
    side,shader=material("Cold snow fracture","a3becd",.56)
    facets=faces.tolist()+np.flip(faces+width,axis=1).tolist()+[(b,a,a+width,b+width) for a,b in rim]
    data=mesh("Snow cornices",np.vstack([top,base]).tolist(),facets,[cap,side],[0]*(len(faces)*2)+[1]*len(rim))
    link("Wind packed snow cornices",data,folder)


def lake_material():
    mat,bsdf=material("Turquoise cast water", "9de0d8", .125)
    bsdf.inputs["IOR"].default_value=1.333
    bsdf.inputs["Transmission Weight"].default_value=.94
    bsdf.inputs["Coat Weight"].default_value=.14
    p=texture_coords(mat)
    wave=flowing_ripples(mat,p,(13,44,0),15)
    # Keep the vertical resin cut polished; ripples belong to the upward-facing surface.
    geo=node(mat,"ShaderNodeNewGeometry")
    normal=node(mat,"ShaderNodeSeparateXYZ")
    connect(mat,geo.outputs["True Normal"],normal.inputs[0])
    up=math_node(mat,"GREATER_THAN",normal.outputs["Z"],.8)
    water_skin=mix_color(mat,.24,noise(mat,p,26,3,.57),wave)
    bump(mat,bsdf,math_node(mat,"MULTIPLY",up,water_skin),.22,.008)
    output=next(n for n in mat.node_tree.nodes if n.type=="OUTPUT_MATERIAL")
    absorption=node(mat,"ShaderNodeVolumeAbsorption")
    absorption.inputs["Color"].default_value=rgb("399c96")
    absorption.inputs["Density"].default_value=1.65
    connect(mat,absorption.outputs["Volume"],output.inputs["Volume"])
    return mat


def glacier(folder, field):
    # The snout meets the stream head. The ice widens upslope to a snow accumulation bowl.
    t=np.linspace(0,1,149)
    x=2.53-.65*t
    width=.044+.163*np.sin(pi*t*.93)**.79
    center=stream_axis(x[0])[0]-.23*t-.04*np.sin(pi*t)
    across=np.linspace(-1,1,39)
    xx=np.tile(x[:,None],(1,len(across)))
    yy=center[:,None]+width[:,None]*across
    upward=(1-across**2)[None,:]
    phase=t[:,None]*9.6+.55*across[None,:]**2+.18*np.sin(t[:,None]*28+across[None,:]*3)
    fissures=np.exp(-(np.sin(phase*pi)/.36)**2)*np.clip(upward*3,0,1)
    height=.012+(.068-.028*fissures)*upward
    z=field.relief(xx,yy)+height
    points=np.stack((xx,yy,z),axis=-1).reshape(-1,3)
    step=len(across)
    faces=[(i*step+j,i*step+j+1,(i+1)*step+j+1,(i+1)*step+j) for i in range(len(x)-1) for j in range(step-1)]
    ice,bsdf=material("Glacial blue ice", "9ec4d1", .32)
    ridges=noise(ice,texture_coords(ice),27,3,.67)
    cracks=node(ice,"ShaderNodeAttribute","Blue light inside crevasses")
    cracks.attribute_name="ice_fissure"
    frost=ramp(ice,ridges,[(.19,"90b7c4"),(.51,"b9d4d8"),(.80,"e9efea")])
    connect(ice,mix_color(ice,cracks.outputs["Fac"],frost,rgb("417e99")),bsdf.inputs["Base Color"])
    bsdf.inputs["Subsurface Weight"].default_value=.11
    bump(ice,bsdf,ridges,.51,.018)
    data=mesh("Glacial tongue",points.tolist(),faces,[ice])
    vertex_attribute(data,"ice_fissure",fissures)
    link("Crevassed glacial tongue",data,folder)


def water_models(folder,x,y,z,kept):
    water=lake_material()
    lake=kept&(basin(x,y)>-.046)
    ji,quads=quad_grid(lake)
    rim=rim_faces(quads)
    points=np.column_stack([x.ravel()[ji],y.ravel()[ji],np.full(len(ji),LAKE_LEVEL)])
    bottom=points.copy()
    bottom[:,2] = np.minimum(LAKE_LEVEL-.027,z.ravel()[ji]+.007)
    offset = len(points)
    faces=quads.tolist()+np.flip(quads+offset,axis=1).tolist()+[(b,a,a+offset,b+offset) for a,b in rim]
    lake_object=link("Cast lake and exposed water section",mesh("Cast lake",np.vstack([points,bottom]).tolist(),faces,[water],smooth=False),folder)
    lake_object["role"]="The visible resin cross-section is part of the same closed lake mesh."
    current, bsdf=material("Glacial stream", "75b6ba", .24)
    bsdf.inputs["IOR"].default_value=1.33
    bsdf.inputs["Coat Weight"].default_value=.27
    p=texture_coords(current)
    riffles=flowing_ripples(current,p,(48,7,1),8)
    breakup=noise(current,p,27,3,.7)
    rapid=node(current,"ShaderNodeAttribute","Steep riffles and plunge pools")
    rapid.attribute_name="whitewater"
    whitewater=math_node(current,"ADD",math_node(current,"MULTIPLY",riffles,breakup),
                         math_node(current,"MULTIPLY",rapid.outputs["Fac"],.38))
    connect(current,ramp(current,whitewater,[(.12,"31747c"),(.41,"77adb2"),(.65,"d2e5df"),(.85,"fffef3")]),bsdf.inputs["Base Color"])
    bump(current,bsdf,riffles,.32,.013)
    xp=np.linspace(-2.49,2.548,375)
    yp,zp=stream_axis(xp)
    enter=np.flatnonzero(basin(xp,yp) > .045)
    if len(enter):
        start=enter[-1]
        xp,yp,zp=xp[start:],yp[start:],zp[start:]
        zp[0]=LAKE_LEVEL-.008
    w=(.068+.033*np.sin(xp*4)**2+.017*np.exp(-((xp+1.05)/.45)**2))*np.clip((2.62-xp)*4,.31,1)
    stream_verts=np.stack([np.tile(xp[:,None],(1,7)),yp[:,None]+w[:,None]*np.linspace(-1,1,7),
                           zp[:,None]+np.tile(.004*np.sin(4*np.linspace(-1,1,7)),(len(xp),1))],axis=-1)
    river_faces=[(i*7+j,(i+1)*7+j,(i+1)*7+j+1,i*7+j+1) for i in range(len(xp)-1) for j in range(6)]
    data=mesh("Glacial stream",stream_verts.reshape(-1,3).tolist(),river_faces,[current])
    energy=sum(np.exp(-((xp-lip+.025)/.098)**2) for lip in CASCADE_X)
    vertex_attribute(data,"whitewater",energy[:,None]*np.array([.43,.74,.96,1,.91,.72,.42]))
    link("Glacial stream terrain ribbon",data,folder)


def rock_ledges(folder,field):
    rock=outcrop_models("Split alpine gneiss",cliff_stone("Split alpine gneiss",.73),"54565a",81)
    rng=np.random.default_rng(841)
    for i,lip in enumerate(CASCADE_X):
        y,z=stream_axis(lip)
        for j,(offset,span) in enumerate([(-.16,.115),(.15,.13),(-.05,.069),(.05,.062)]):
            pos=(lip+.013*rng.normal(),y+offset,z-(.055 if j<2 else .081))
            sill=link(f"Cascade sill {i+1} stone {j+1}",rock[(i+j)%4],folder,pos)
            sill.scale=(span*.89,span,span*.68)
            sill.rotation_euler=(.05*rng.normal(),.11*rng.normal(),rng.uniform(-.48,.42))
    # Follow the measured ridges and bedding direction; keep the rock rooted in the visual surface.
    x=rng.uniform(-3.86,3.86,680)
    y=rng.uniform(-2.68,2.68,680)
    z=field.relief(x,y)
    gx=(field.relief(x+.025,y)-field.relief(x-.025,y))/.05
    gy=(field.relief(x,y+.025)-field.relief(x,y-.025))/.05
    sites=(field.geography(x,y)>1640)&(field.geography(x,y)<3330)&(np.hypot(gx,gy)>.73)&(edge_ratio(x,y)<.95)
    sites &= np.abs(y-stream_axis(x)[0])>.21
    for i in np.flatnonzero(sites):
        size=float(rng.uniform(.034,.091))
        normal=Vector((-gx[i],-gy[i],1)).normalized().lerp(Vector((0,0,1)),.25).normalized()
        strike=Vector((-gy[i],gx[i],0)).normalized()
        position=Vector((x[i],y[i],z[i]))-normal*size*.21
        face=link(f"Broken ridge bed {i:03d}",rock[i%4],folder,position)
        face.scale=(size*1.6,size*.83,size*.71)
        face.rotation_euler=Matrix((strike,normal.cross(strike),normal)).transposed().to_euler()


def forest_and_rocks(forest,rock_folder,field):
    prototypes=tree_models(alpine=True)
    fir=scan_prototypes("fir_tree_01","mature.gltf",tree=True)[0]
    young=scan_prototypes("fir_tree_01","crown.gltf",tree=True)[0]
    moss_rocks=scan_prototypes("rock_moss_set_01","model.gltf")
    rng=np.random.default_rng(771)
    ii,jj=np.meshgrid(np.linspace(-4.11,4.11,151),np.linspace(-2.86,2.86,109))
    x=ii.ravel()+rng.uniform(-.026,.026,ii.size)
    y=jj.ravel()+rng.uniform(-.026,.026,jj.size)
    z=field.relief(x,y)
    meters=field.geography(x,y)
    cover=field.classes(x,y)
    river,_=stream_axis(x)
    ascent=np.abs(field.relief(x+.026,y)-z)/.026+np.abs(field.relief(x,y+.026)-z)/.026
    actual=cover==10
    foliage=np.clip(.67+.28*np.sin(x*2.9+y*3.9)*np.sin(y*2.8),.25,.98)
    green=actual | ((cover<50)&(cover>0)&(rng.random(len(cover))<.25))
    kept=outline(x*1.016,y*1.016)&(basin(x,y)<-.045)&green&(meters<2450)&(ascent<1.37)
    kept &= ~((x>-2.30)&(x<2.57)&(np.abs(y-river)<.111))
    kept &= (rng.random(len(kept))<foliage)
    # A clearing around the hut supplies a visible scale reference.
    kept &= np.hypot(x-HUT_X,y-HUT_Y)>.40
    for count,i in enumerate(np.flatnonzero(kept)):
        size=rng.uniform(.11,.27)*(.83 + .17*(1-np.clip(z[i],0,1)))
        style=int(rng.integers(4)) if meters[i]>1300 or rng.random()<.78 else int(rng.integers(4,8))
        close=(x[i]<1.72 and -2.1<y[i]<.92 and basin(x[i],y[i])<-.19)
        detailed=close and (style<4 or count%5==0)
        model=fir if detailed else prototypes[style]
        if detailed:
            if count%9==0:
                model=young
            size*=1.41
        tree=link(f"Alpine Forest {count+1:04d}",model,forest,(x[i],y[i],z[i]-.011))
        tree.rotation_euler=(rng.normal(0,.035),rng.normal(0,.035),rng.uniform(0,2*pi))
        tree.scale=(size*1.13,size*1.13,size)

    stone=rock_material("Granite boulders","625b53","a49683",17)
    template=icosphere(2)
    rock=[]
    for i in range(3):
        parts=MeshParts()
        parts.ellipsoid(template,(0,0,0),(.85,.66,.53+i*.065),i*2,0,i*13)
        rock.append(mesh(f"Weathered boulder variant {i+1}",parts.vertices,parts.faces,[stone]))
    sizes=rng.uniform(.035,.135,len(x))
    edge=basin(x,y)
    stones=outline(x*1.006,y*1.006)&((edge>-.08)&(edge<.72)|((ascent>.55)&(cover==60)))
    stones &= rng.random(len(stones)) < .43
    for count,i in enumerate(np.flatnonzero(stones)):
        shore=edge[i]>-.08
        size=sizes[i]*(.84 if shore else .35)
        form=moss_rocks[count%len(moss_rocks)] if shore else rock[count%3]
        prop=link(f"Weathered rock {count+1:03d}",form,rock_folder,(x[i],y[i],z[i]+size*.08))
        prop.scale=(size*1.27,size,size*.72)
        prop.rotation_euler=(rng.random()*.8,rng.random()*.45,rng.random()*2*pi)


def shore_detail(folder,field):
    rng=np.random.default_rng(2655)
    x=rng.uniform(-4.15,-1.23,4800)
    y=rng.uniform(-2.08,1.04,len(x))
    edge=basin(x,y)
    keep=outline(x*1.014,y*1.014) & (edge>-.14) & (edge<.64)
    z=field.relief(x,y)
    gravel=MeshParts()
    grain=icosphere(1)
    shades=[rock_material("Littoral "+name,low,high,15) for name,low,high in [
        ("quartz","928f81","c8c2ad"),("shale","5e6968","8b9290"),("ochre","837465","b3a18b")]]
    for i in np.flatnonzero(keep):
        size=rng.uniform(.010,.043)
        gravel.ellipsoid(grain,(x[i],y[i],z[i]+size*.26),(size*1.38,size,size*.58),
                         rng.uniform(0,pi),int(rng.integers(3)),i)
    link("Waterline gravel and submerged cobbles",mesh("Shore cobbles",gravel.vertices,gravel.faces,shades,gravel.slots),folder)
    blades=MeshParts()
    herbs=[material("Meadow "+name,hue,.88)[0] for name,hue in [
        ("shade","68753f"),("straw","9e9d56"),("sunlit tips","b1ad6d")]]
    for i in np.flatnonzero(keep & (edge<-.03) & (z>LAKE_LEVEL+.018)):
        for j in range(6):
            angle=rng.uniform(0,2*pi)
            outward=np.array([np.cos(angle),np.sin(angle),0])
            side=np.array([-np.sin(angle),np.cos(angle),0])*rng.uniform(.002,.005)
            foot=np.array([x[i],y[i],z[i]-.003])+outward*rng.uniform(.002,.011)
            height=rng.uniform(.028,.072)
            bend=foot+outward*(height*.19)+(0,0,height*.61)
            tip=foot+outward*(height*.56)+(0,0,height)
            blades.add([foot-side,foot+side,bend+side*.66,bend-side*.66,tip],
                       [(0,1,2,3),(3,2,4)],(i+j)%3)
    link("Lakeside grass tufts",mesh("Lakeside tuft blades",blades.vertices,blades.faces,herbs,blades.slots),folder)


def hut(folder,field):
    wood=rock_material("Weathered chalet timber","503935","986745",12)
    roof=rock_material("Dark slate roofing","2d3235","615950",20)
    pane,bsdf=material("Warm window", "85765e", .29)
    bsdf.inputs["Coat Weight"].default_value=.28
    foot=rock_material("Chalet foundation","64594e","a9a08b",16)
    origin=(HUT_X,HUT_Y,float(field.relief(HUT_X,HUT_Y)))
    def box(name,xmin,xmax,ymin,ymax,zmin,zmax,mat):
        p=[(a,b,d) for d in (zmin,zmax) for a,b in [(xmin,ymin),(xmax,ymin),(xmax,ymax),(xmin,ymax)]]
        f=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        return link(name,mesh(name,p,f,[mat],smooth=False),folder,origin)
    box("Hut stacked stone base",-.172,.172,-.120,.12,-.045,.030,foot)
    box("Hut weathered timber",-.150,.150,-.103,.103,.029,.190,wood)
    box("Hut door",-.041,.015,-.109,-.102,.036,.144,roof)
    box("Hut west window",-.122,-.072,-.110,-.102,.10,.15,pane)
    box("Hut east window",.055,.108,-.110,-.102,.10,.15,pane)
    box("Hut chimney",.074,.100,.018,.052,.221,.309,foot)
    for i in range(6):
        bz=.050+i*.024
        box(f"Hut plank seam {i+1}",-.152,.152,-.106,-.102,bz,bz+.003,wood)
    roof_points=[(-.180,-.132,.181),(.180,-.132,.181),(-.180,0,.292),(.180,0,.292),
                 (-.180,.132,.181),(.180,.132,.181)]
    shape=mesh("Hut roof",roof_points,[(0,1,3,2),(2,3,5,4),(0,2,4),(1,5,3)],[roof],smooth=False)
    link("Hut slate roof",shape,folder,origin)


def build(meta):
    root=collection("Alps")
    mountains=collection("Relief",root)
    water=collection("Water design",root)
    plants=collection("Forest",root)
    boulders=collection("Stone set dressing",root)
    cabin=collection("Mountain hut",root)
    cams=collection("Cameras",root)
    field=AlpineField(meta["alps"])
    x,y,z,kept=scenic_terrain(mountains,field)
    water_models(water,x,y,z,kept)
    glacier(water,field)
    forest_and_rocks(plants,boulders,field)
    snow_cornices(mountains,field,x,y,z,kept)
    rock_ledges(boulders,field)
    shore_detail(boulders,field)
    hut(cabin,field)
    valley_mist(collection("Valley mist",root),field)
    studio(root,FOUNDATION-.006,.5)
    scene=bpy.context.scene
    scene.camera=camera(cams,"Alps hero",(-8.0,-12,5.7),(0,0,.40),9.93)
    camera(cams,"Alps water detail",(-3.5,-3.75,2.0),(-1.24,-.70,.32),2.72)
    camera(cams,"Alps plan",(0,-.01,13),(0,0,.02),9.4)
    scene["art_direction"]="Concept v2. Glacier to lake. Scenic water routing is a design layer."
    scene["geography_grids"]="Copernicus & ESA WGS84. Original heights in source_elevation_m."
