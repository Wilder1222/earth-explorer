"""Editable spherical miniature based on the project's ETOPO and imagery bake."""
from math import pi, radians

import bpy
from mathutils import Vector
import numpy as np

from scene_tools import (
    ASSETS, bilinear, bump, camera, collection, connect, corner_uv,
    image_texture, link, material, mesh, mix_color, node, noise, ramp, rgb, studio, outcrop_models,
    texture_coords, tree_models, vertex_attribute,
)
from weather import drift, flowing_ripples, math_node, place_vapor, vapor
from scans import cliff_stone,prototypes as scan_prototypes,triplanar

RADIUS = 3.05


def sphere_directions(longitude, latitude):
    return np.stack([np.cos(latitude) * np.cos(longitude),
                     np.cos(latitude) * np.sin(longitude), np.sin(latitude)], axis=-1)


def globe_uv(nx, ny):
    u = np.tile(np.arange(nx) / nx, ny - 1)
    v = np.repeat(1 - np.arange(1, ny) / ny, nx)
    return np.column_stack([np.r_[u, .5, .5], np.r_[v, 1, 0]])


def sphere_mesh(nx, ny, radius_at):
    uv = globe_uv(nx, ny)
    direction = sphere_directions((uv[:, 0] - .5) * 2 * pi, (.5 - uv[:, 1]) * pi)
    radius = radius_at(uv[:, 0], uv[:, 1], direction)
    positions = direction * np.asarray(radius)[..., None]
    faces = [(j*nx+i, j*nx+(i+1)%nx, (j+1)*nx+(i+1)%nx, (j+1)*nx+i)
             for j in range(ny - 2) for i in range(nx)]
    south = nx * (ny - 1)
    last = nx * (ny - 2)
    for i in range(nx):
        next_i = (i+1) % nx
        faces.extend([(south, next_i, i), (last+i, last+next_i, south+1)])
    return positions, faces, uv


def sphere_material_uv(data, uv, nx, ny):
    loops = np.empty(len(data.loops), dtype=np.int32)
    data.loops.foreach_get("vertex_index", loops)
    values = uv[loops].copy()
    quads = nx * (ny - 2) * 4
    quads_u = values[:quads, 0].reshape(-1, 4)
    quads_u[np.ptp(quads_u, axis=1) > .5] += (quads_u[np.ptp(quads_u, axis=1) > .5] < .5)
    for i in range(nx):
        s = quads + 6*i
        values[s:s+6, 0] = [(i+.5)/nx,(i+1)/nx,i/nx,i/nx,(i+1)/nx,(i+.5)/nx]
    values[:, 1] = 1 - values[:, 1]
    corner_uv(data, values)


def terrain_radius(elevation, direction):
    positive = np.maximum(elevation, 0)
    cliffs = .061 * (1 - np.exp(-positive / 85))
    ridges = 1 + .055 * np.sin(direction[:, 0]*223 + direction[:, 1]*79) * np.sin(direction[:, 2]*317)
    return RADIUS + RADIUS * positive * 116 * ridges / 6_371_000 + cliffs + np.minimum(elevation, 0) / 49000 - .006


def landscape_material():
    mat, shader = material("Pigmented sandstone and moss", "849155", .82)
    uv = texture_coords(mat, "UV")
    basemap = image_texture(mat, ASSETS/"world-color.jpg")
    connect(mat, uv, basemap.inputs["Vector"])
    p = texture_coords(mat)
    grain = noise(mat, p, 27, 4, .67)
    micro = noise(mat, p, 130, 3, .72)
    pigment = ramp(mat, grain, [(.14,"797263"),(.48,"cebea6"),(.78,"f7e8cd")])
    tinted = mix_color(mat, .42, basemap.outputs["Color"], pigment, "MULTIPLY")
    sand = node(mat,"ShaderNodeAttribute","Dry mineral pigment · artistic mask")
    sand.attribute_name = "desert_pigment"
    grain_color = ramp(mat,grain,[(.20,"815536"),(.49,"bd8850"),(.79,"d7aa73")])
    tinted = mix_color(mat,sand.outputs["Fac"],tinted,grain_color)
    outcrop=node(mat,"ShaderNodeAttribute","Rock faces derived from local relief")
    outcrop.attribute_name="outcrop_exposure"
    vein_coords=node(mat,"ShaderNodeVectorMath","Mineral laminations")
    vein_coords.operation="MULTIPLY"
    vein_coords.inputs[1].default_value=(37,18,92)
    connect(mat,p,vein_coords.inputs[0])
    veins=noise(mat,vein_coords.outputs[0],1.2,4,.67)
    pigment_lines=ramp(mat,veins,[(.23,"716050"),(.47,"a79582"),(.68,"e6d5b9"),(.84,"ffe7bd")])
    rock_photo,rock_height,rock_rough=triplanar(mat,"rock_face_03",p,4.1)
    minerals=mix_color(mat,.46,rock_photo,pigment_lines,"MULTIPLY")
    tinted=mix_color(mat,outcrop.outputs["Fac"],tinted,mix_color(mat,.61,tinted,minerals))
    connect(mat,mix_color(mat,outcrop.outputs["Fac"],(.85,.85,.85,1),rock_rough),shader.inputs["Roughness"])
    connect(mat, tinted, shader.inputs["Base Color"])
    strata = noise(mat,p,6,4,.63)
    rough = mix_color(mat,.45,strata,mix_color(mat,.44,grain,micro))
    rough = mix_color(mat,outcrop.outputs["Fac"],rough,mix_color(mat,.73,veins,rock_height))
    bump(mat, shader, rough, .41, .050)
    return mat


def ocean_material():
    mat, shader = material("Cast blue ocean", "155476", .37)
    depth = node(mat, "ShaderNodeAttribute", "Depth from ETOPO")
    depth.attribute_name = "deep_water"
    current = node(mat, "ShaderNodeAttribute", "Art-directed Atlantic current")
    current.attribute_name = "atlantic_current"
    base = ramp(mat, depth.outputs["Fac"], [(0,"4b948c"),(.08,"236f7a"),(.34,"105271"),(.92,"10374e"),(1,"0e3043")])
    p = texture_coords(mat)
    stride = node(mat, "ShaderNodeVectorMath")
    stride.operation = "MULTIPLY"
    stride.inputs[1].default_value = (1.2,2.0,.76)
    connect(mat, p, stride.inputs[0])
    ripple = noise(mat, stride.outputs[0], 51, 2, .64)
    wave = flowing_ripples(mat,p,(39,-18,62),16)
    thread = noise(mat,stride.outputs[0],23,4,.68)
    filaments=mix_color(mat,.22,thread,wave)
    streak = math_node(mat,"MULTIPLY",current.outputs["Fac"],math_node(mat,"ADD",.16,filaments))
    cirrus = mix_color(mat,streak,base,rgb("8dd1c3"))
    cap = ramp(mat, ripple, [(.16,"98ada9"),(.49,"dce8e3"),(.79,"ffffff")])
    connect(mat, mix_color(mat, .24, cirrus, cap, "MULTIPLY"), shader.inputs["Base Color"])
    shader.inputs["IOR"].default_value = 1.36
    shader.inputs["Specular IOR Level"].default_value = .24
    shader.inputs["Coat Weight"].default_value = .09
    shader.inputs["Coat Roughness"].default_value = .27
    bump(mat,shader,mix_color(mat,.27,ripple,wave),.29,.010)
    return mat


def current_mask(u,v):
    x = ((u - .5) * 360 + 29) * .92
    y = (.5 - v) * 180 - 11
    radius = np.hypot(x, y)
    angle = np.arctan2(y,x)
    twist = angle - radius*.192 + np.sin(radius*.35 + angle*2) * .19
    filament = (.5 + .5 * np.cos(twist*2)) ** 20
    diffuse = (.5 + .5*np.cos(twist + .26))**12
    fade = np.exp(-((radius - 14)/10.0)**4) * np.minimum(1, radius/5)
    breakup = .70 + .30*(.5 + .5*np.sin(x*.57 + np.sin(y*.43)*2.3))
    return np.clip((filament*.46 + diffuse*.16)*fade*breakup,0,.6)


def dune_relief(lon,lat):
    """Exhibition-scale dunes in three small dry regions; only the visual relief uses this field."""
    ridges=np.zeros_like(lon)
    for cx,cy,angle in [(-2,25,.63),(1,30,.80),(22.5,25,-.54)]:
        dx,dy=lon-cx,lat-cy
        patch=np.exp(-(dx/4.5)**4-(dy/2.3)**4)
        phase=(dx*np.cos(angle)+dy*np.sin(angle))*2.8+.85*np.sin(.77*dy+.25*dx)
        crest=(.5+.5*np.cos(phase))**2.8
        ridges+=patch*crest
    return ridges


def rocky_capes(folder, elevation, visual):
    templates=outcrop_models("Sandstone promontory",cliff_stone("Atlas weathered sandstone",.76),"796147",49)
    rng=np.random.default_rng(4908)
    placed=0
    # Only decorate positive, locally rugged DEM samples in the Atlas and its Atlantic foothills.
    for lon,lat in zip(rng.uniform(-11.5,11,500),rng.uniform(28.4,36.6,500)):
        u,v=(lon+180)/360,(90-lat)/180
        raw=elevation(u,v)
        if raw<600 or abs(elevation(u+.001,v)-elevation(u-.001,v))<110:
            continue
        normal=sphere_directions(np.array([radians(lon)]),np.array([radians(lat)]))
        radius=float(terrain_radius(np.array([visual(u,v)]),normal)[0])
        direction=Vector(normal[0])
        cap=link(f"Atlas broken ledge {placed+1:03d}",templates[placed%len(templates)],folder,direction*(radius-.012))
        cap.rotation_euler=direction.to_track_quat("Z","Y").to_euler()
        cap.rotation_euler.rotate_axis("Z",float(rng.uniform(.60,1.37)))
        size=float(rng.uniform(.019,.054))
        cap.scale=(size*1.45,size*.77,size*.54)
        placed+=1


def cloud_models(folder):
    formations = [vapor(f"Maritime cumulus {i+1}",i) for i in range(3)]
    specs = [(-29,11,.35,.55),(-51,29,.27,.5),(32,34,.22,2.1),(-11,-35,.24,.3),(11,57,.24,2.3),
             (69,4,.25,1.4),(111,9,.42,.5),(149,44,.33,1.1),(164,-31,.36,2.6),(-138,-14,.43,.7),(-84,-30,.33,1.4)]
    for i,(lon,lat,size,spin) in enumerate(specs):
        direction = Vector(sphere_directions(np.array(radians(lon)), np.array(radians(lat))))
        instance = place_vapor(f"Cloud {i+1:02d}", formations[i%3], folder, direction*(RADIUS+.18))
        instance.rotation_mode = "QUATERNION"
        instance.rotation_quaternion = direction.to_track_quat("Z","Y")
        instance.rotation_mode = "XYZ"
        instance.rotation_euler.rotate_axis("Z", spin)
        instance.scale = (size*1.63,size*1.02,size*.76)
        east = Vector((-direction.y,direction.x,0)).normalized()
        north = direction.cross(east)
        drift(instance,east*(.15+size*.14),north*.06+direction*.019,i*.81)


def build(meta):
    world = meta["world"]
    root = collection("Earth")
    ground = collection("Elevation", root)
    water = collection("Ocean", root)
    vegetation = collection("Forest", root)
    clouds = collection("Clouds", root)
    cams = collection("Cameras", root)
    pixels = np.fromfile(ASSETS/"world-height.i16", dtype="<i2").reshape(world["height"],world["width"])
    # Strengthen genuine regional ridges using only frequencies in the elevation source.
    smooth = pixels.astype(np.float32)*.36
    for step,weight in [(3,.08),(8,.08)]:
        smooth += weight*(np.roll(pixels,step,axis=1).astype("f4") + np.roll(pixels,-step,axis=1)
                          + np.roll(pixels,step,axis=0) + np.roll(pixels,-step,axis=0))
    relief = pixels + .60*(pixels-smooth)*np.clip(pixels/1500,0,1)

    def sample(u,v):
        return bilinear(pixels,u,v,wrap=True)

    def visual(u,v):
        lon,lat=(u-.5)*360,(.5-v)*180
        atlas = np.exp(-((lon+5)/9)**2-((lat-32)/4.0)**2)
        height = bilinear(relief,u,v,wrap=True)
        return height + np.maximum(height,0)*atlas*.98 + dune_relief(lon,lat)*390*np.clip(height/90,0,1)

    nx,ny = 1280, 640
    positions, faces, uv = sphere_mesh(nx,ny,lambda u,v,d: terrain_radius(visual(u,v),d))
    terrain = mesh("ETOPO Earth relief",positions.tolist(),faces,[landscape_material()])
    sphere_material_uv(terrain,uv,nx,ny)
    vertex_attribute(terrain,"elevation_meters",sample(*uv.T))
    lon,lat=(uv[:,0]-.5)*360,(.5-uv[:,1])*180
    vertex_attribute(terrain,"desert_pigment",.77*np.exp(-((lon-10)/27)**4-((lat-23)/8.8)**4))
    u,v=uv.T
    slope=np.hypot(sample(u+.0009,v)-sample(u-.0009,v),sample(u,v+.0014)-sample(u,v-.0014))
    vertex_attribute(terrain,"outcrop_exposure",np.clip((slope-110)/520,0,1))
    model = link("ETOPO Earth relief",terrain,ground)
    model["source"] = "NOAA ETOPO 2022; color derived from NASA Blue Marble"
    model["visual_height_exaggeration"] = 116
    rocky_capes(collection("Atlas escarpments",root),sample,visual)

    positions,faces,uv = sphere_mesh(576,288,lambda u,v,d: RADIUS)
    ocean = mesh("Ocean shell",positions.tolist(),faces,[ocean_material()])
    vertex_attribute(ocean,"deep_water",np.clip(-sample(*uv.T) / 5300,0,1))
    vertex_attribute(ocean,"atlantic_current",current_mask(*uv.T))
    link("Ocean shell",ocean,water)

    prototypes = tree_models(alpine=False)
    broadleaf=scan_prototypes("tree_small_02","model.gltf",tree=True)[0]
    rng = np.random.default_rng(6421)
    forest = np.fromfile(ASSETS/"world-forest.f32",dtype="<f4").reshape(-1,5)
    u,v = (forest[:,0]+180)/360,(90-forest[:,1])/180
    directions = sphere_directions(np.radians(forest[:,0]), np.radians(forest[:,1]))
    radii = terrain_radius(visual(u,v),directions)
    for i,(row,direction,radius) in enumerate(zip(forest,directions,radii)):
        lon,lat,size,kind,seed = row
        if rng.random() < (.20 if abs(lat)>46 else .12):
            continue
        normal = Vector(direction)
        distance = float(size) * (3.43 if kind else 4.0) * (1.18 if abs(lat) < 30 else 1)
        material_index = int(rng.integers(4)) + (0 if kind else 4)
        lush=not kind and (-88<lon<57) and -33<lat<48 and seed>.30
        crown=broadleaf if lush else prototypes[material_index]
        tree = link(f"Forest {i+1:04d}",crown,vegetation,normal*(radius-.004))
        tree.rotation_mode = "QUATERNION"
        tree.rotation_quaternion = normal.to_track_quat("Z","Y")
        tree.rotation_mode = "XYZ"
        tree.rotation_euler.rotate_axis("Z",float(seed)*pi*2)
        tree.scale=(distance*(1.42 if lush else 1.31),distance*1.17,distance*(1.14 if lush else .94))

    cloud_models(clouds)
    studio(root,-3.55,0,globe=True)
    viewpoint = sphere_directions(np.array(radians(-7)),np.array(radians(17))) * 15
    scene = bpy.context.scene
    scene.camera = camera(cams,"Earth hero",viewpoint,(0,0,-.03),7.55)
    center=sphere_directions(np.array(radians(-20)),np.array(radians(20))) * 3.12
    camera(cams,"Atlantic shelf detail",viewpoint,center,4.15)
    camera(cams,"Earth Pacific",(-15,-3,4.9),(0,0,0),7.6)
    scene["art_direction"] = "Concept v2. Specimen scale. Artistic currents and vegetation."
    scene["geography_grids"] = "WGS84 long/lat. Measured elevations in elevation_meters mesh field."
