"""Shared mesh and look-development helpers for the editable Blender scenes."""
from pathlib import Path
from math import cos, sin, pi

import bmesh
import bpy
from mathutils import Vector
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets/geography"


def rgb(hex_color):
    hex_color = hex_color.lstrip("#")
    srgb = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    values = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in srgb]
    return (*values, 1)


def collection(name, parent=None):
    result = bpy.data.collections.new(f"COL_{name}")
    (parent or bpy.context.scene.collection).children.link(result)
    return result


def mesh(name, verts, faces, materials=(), indices=None, smooth=True):
    data = bpy.data.meshes.new(f"Mesh_{name}")
    data.from_pydata(verts, [], faces)
    for material in materials:
        data.materials.append(material)
    if smooth:
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    if indices is not None:
        data.polygons.foreach_set("material_index", indices)
    data.update()
    return data


def link(name, data, folder, position=None):
    obj = bpy.data.objects.new(f"SM_{name}", data)
    folder.objects.link(obj)
    if position is not None:
        obj.location = position
    return obj


def vertex_attribute(data, name, values):
    attribute = data.attributes.new(name=name, type="FLOAT", domain="POINT")
    attribute.data.foreach_set("value", np.asarray(values, dtype=np.float32).ravel())


def corner_uv(data, values):
    uv = data.uv_layers.new(name="UV")
    uv.uv.foreach_set("vector", np.asarray(values, dtype=np.float32).ravel())


def vertex_uv(data, values):
    corners = np.empty(len(data.loops), dtype=np.int32)
    data.loops.foreach_get("vertex_index", corners)
    corner_uv(data, np.asarray(values)[corners])


def material(name, hex_color, roughness):
    mat = bpy.data.materials.new(f"MAT_{name}")
    mat.use_nodes = True
    mat.diffuse_color = rgb(hex_color)
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = roughness
    return mat, shader


def node(mat, kind, label=None):
    tree = mat if isinstance(mat,bpy.types.NodeTree) else mat.node_tree
    new = tree.nodes.new(kind)
    if label:
        new.label = label
    return new


def connect(mat, source, target):
    tree = mat if isinstance(mat,bpy.types.NodeTree) else mat.node_tree
    tree.links.new(source, target)


def texture_coords(mat, channel="Object"):
    return node(mat, "ShaderNodeTexCoord").outputs[channel]


def image_texture(mat, path, color=True):
    im = bpy.data.images.load(str(path), check_existing=True)
    if not color:
        im.colorspace_settings.name = "Non-Color"
    if not im.packed_file:
        im.pack()
    t = node(mat, "ShaderNodeTexImage", path.name)
    t.image = im
    return t


def noise(mat, vector, frequency, detail=2, roughness=.57):
    tex = node(mat, "ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = frequency
    tex.inputs["Detail"].default_value = detail
    tex.inputs["Roughness"].default_value = roughness
    connect(mat, vector, tex.inputs["Vector"])
    return tex.outputs["Fac"]


def mix_color(mat, factor, a, b, operation="MIX"):
    mix = node(mat, "ShaderNodeMixRGB")
    mix.blend_type = operation
    for i, value in enumerate((factor, a, b)):
        if isinstance(value, bpy.types.NodeSocket):
            connect(mat, value, mix.inputs[i])
        else:
            mix.inputs[i].default_value = value
    return mix.outputs[0]


def ramp(mat, source, stops):
    r = node(mat, "ShaderNodeValToRGB")
    elements = r.color_ramp.elements
    elements.remove(elements[1])
    for i, (position, value) in enumerate(stops):
        mark = elements.new(position) if i else elements[0]
        mark.position = position
        mark.color = rgb(value)
    connect(mat, source, r.inputs[0])
    return r.outputs["Color"]


def bump(mat, shader, height, strength, distance):
    effect = node(mat, "ShaderNodeBump")
    effect.inputs["Strength"].default_value = strength
    effect.inputs["Distance"].default_value = distance
    connect(mat, height, effect.inputs["Height"])
    connect(mat, effect.outputs["Normal"], shader.inputs["Normal"])


def rock_material(name, low, high, scale=28):
    mat, principled = material(name, high, .78)
    p = texture_coords(mat)
    detail = noise(mat, p, scale, 3, .72)
    color = ramp(mat, detail, [(.22, low), (.78, high)])
    connect(mat, color, principled.inputs["Base Color"])
    bump(mat, principled, noise(mat, p, scale * 3.5, 2), .27, .018)
    return mat


def outcrop_models(name, stone, seam_color, seed):
    """Fractured bedding with a dark recessed joint, a chipped cap and an inclined top."""
    joint=rock_material(name+" recessed seam",seam_color,seam_color,18)
    rng=np.random.default_rng(seed)
    shapes=[]
    for variant in range(4):
        count=9
        angles=np.arange(count)*2*pi/count+rng.uniform(-.16,.16,count)
        radius=rng.uniform(.71,1.12,count)
        outline=np.stack([np.cos(angles)*radius,np.sin(angles)*radius],axis=1)
        top=rng.uniform(-.16,.12,count)+outline[:,0]*.16
        parts=MeshParts()
        rings=[(-.52,.76),(-.31,.99),(.01,1.0),(.065,.86),(.15,1.00),(.44,.91),(.59,.73)]
        for i,(z,spread) in enumerate(rings):
            xy=outline*spread+rng.uniform(-.053,.053,(count,2))
            points=np.column_stack([xy,z+top*(.54+.07*i)])
            parts.vertices.extend(points.tolist())
            if i:
                for j in range(count):
                    a,b=j,(j+1)%count
                    parts.faces.append(((i-1)*count+a,(i-1)*count+b,i*count+b,i*count+a))
                    parts.slots.append(1 if i==3 else 0)
        parts.faces.append(tuple(reversed(range(count))))
        parts.slots.append(0)
        center=len(parts.vertices)
        parts.vertices.append((.04,-.10,.70))
        start=(len(rings)-1)*count
        for j in range(count):
            parts.faces.append((start+j,start+(j+1)%count,center))
            parts.slots.append(0)
        shapes.append(mesh(f"{name} {variant+1}",parts.vertices,parts.faces,[stone,joint],parts.slots,smooth=False))
    return shapes


def bilinear(field, u, v, wrap=False):
    height, width = field.shape
    xx = np.asarray(u) * width - .5
    if not wrap:
        xx = np.clip(xx, 0, width - 1)
    yy = np.clip(np.asarray(v) * height - .5, 0, height - 1)
    x0, y0 = np.floor(xx).astype(int), np.floor(yy).astype(int)
    fx, fy = xx - x0, yy - y0
    x1 = (x0 + 1) % width if wrap else np.minimum(x0 + 1, width - 1)
    x0 %= width
    y1 = np.minimum(y0 + 1, height - 1)
    return (field[y0, x0] * (1 - fx) + field[y0, x1] * fx) * (1 - fy) + (
        field[y1, x0] * (1 - fx) + field[y1, x1] * fx) * fy


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def camera(folder, name, position, target, span):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = span
    data.lens = 64
    obj = bpy.data.objects.new(f"CAM_{name}", data)
    folder.objects.link(obj)
    obj.location = position
    look_at(obj, target)
    return obj


def area(folder, name, position, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(f"LGT_{name}", data)
    folder.objects.link(obj)
    obj.location = position
    look_at(obj, target)


def studio(folder, floor_z, focus_z, globe=False):
    rig = collection("Studio", folder)
    floor_mat, floor_bsdf = material("Warm linen", "a9a098", .89)
    coords = texture_coords(floor_mat)
    cloth = noise(floor_mat, coords, 260, 1)
    bump(floor_mat, floor_bsdf, cloth, .10, .004)
    board = mesh("Backdrop", [(-200,-200,floor_z),(200,-200,floor_z),(200,200,floor_z),
                             (-200,200,floor_z)], [(0,1,2,3)], [floor_mat])
    link("Backdrop", board, rig)
    aim = (0,0,focus_z)
    # Keep highlights warm with a separate cool fill in the shadowed valleys.
    key = (5,-7,10) if globe else (-5,-3.8,7.0)
    spill = (-2.5,5,6) if globe else (5,2.6,6.5)
    area(rig, "Honey key", key, aim, 1510 if globe else 1280, 4.5, (1,.80,.55))
    area(rig, "Cool bounce", (2,4,5.2) if globe else (-1,5,4.5), aim, 420 if globe else 580, 6, (.68,.79,1))
    area(rig, "Rim", spill, aim, 880 if globe else 835, 5, (1,.90,.75))
    return rig


def icosphere(subdivisions):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1)
    bm.verts.index_update()
    vertices = np.asarray([tuple(v.co) for v in bm.verts])
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return vertices, faces


class MeshParts:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.slots = []

    def add(self, points, faces, slot):
        offset = len(self.vertices)
        self.vertices.extend(points)
        self.faces.extend([i + offset for i in face] for face in faces)
        self.slots.extend([slot] * len(faces))

    def ellipsoid(self, sphere, position, scale, angle, slot, seed):
        vertices, faces = sphere
        phases = vertices @ np.array([37.4, 12.5, 18.1])
        ripple = 1 + .095 * np.sin(phases + seed) + .045 * np.sin(phases * 2.6)
        x, y, z = (vertices * ripple[:, None] * scale).T
        points = np.stack([x * cos(angle) - y * sin(angle),
                           x * sin(angle) + y * cos(angle), z], axis=-1) + position
        self.add(points.tolist(), faces, slot)

    def branch(self, a, b, bottom, top, material_slot):
        axis = Vector(b) - Vector(a)
        rotation = axis.normalized().to_track_quat("Z", "Y")
        rings = [[tuple(Vector(p) + rotation @ Vector((r*cos(t*pi/3), r*sin(t*pi/3),0)))
                  for t in range(6)] for p, r in [(a, bottom), (b, top)]]
        sides = [(i, (i+1)%6, (i+1)%6+6, i+6) for i in range(6)]
        self.add(rings[0] + rings[1], sides + [(5,4,3,2,1,0),(6,7,8,9,10,11)], material_slot)

    def wood(self, a, b, radius, slot=0):
        self.branch(a, b, radius, radius * .42, slot)

    def needle_spray(self, z, radius, angle, droop, slot, rng):
        """A tapered bough with a lit spine, a shaded lower keel and forked tips."""
        outward = np.array([cos(angle),sin(angle),0])
        across = np.array([-sin(angle),cos(angle),0])
        vertices = []
        for u, breadth in [(0,.04),(.36,.27),(.67,.23),(.86,.12),(1,.015)]:
            mid = outward*(u*radius) + (0,0,z-droop*sin(u*pi*.85))
            w = radius*breadth
            vertices.extend([mid+across*w,mid+(0,0,w*.85),mid-across*w,mid-(0,0,w*.53)])
        sides = [(4*j+k,4*(j+1)+k,4*(j+1)+(k+1)%4,4*j+(k+1)%4)
                 for j in range(4) for k in range(4)]
        self.add(vertices,sides+[(3,2,1,0),(16,17,18,19)],slot)
        for sign in (-1,1):
            for u in (.43,.65,.80):
                mid = outward*(u*radius) + (0,0,z-droop*sin(u*pi*.85))
                w = radius*(1.09-u)
                a = mid + sign*across*w*.11
                b = mid + outward*w*.49 + sign*across*w*.29 + (0,0,w*.16)
                tip = mid + outward*w*rng.uniform(.72,.93) + sign*across*w*.64 - (0,0,w*.13)
                self.add([a,b,tip,mid+outward*w*.72],[(0,1,2),(0,2,3)],slot)


def tree_models(alpine):
    palettes = [
        ("Spruce", ["253c34", "304a37", "425e40", "668057", "735942"]),
        ("Larch", ["3e492b", "526333", "718047", "999851", "715439"]),
        ("Broadleaf", ["385038", "4c6534", "68803f", "8d9b4d", "66513a"]),
        ("Round oak", ["415132", "586f33", "74843e", "9ca24d", "725d41"])
    ]
    sphere = icosphere(1)
    smooth_sphere = icosphere(2)
    models = []
    rng = np.random.default_rng(36 if alpine else 39)
    for index, (name, palette) in enumerate(palettes):
        mats = []
        for i, hue in enumerate(palette):
            mat, shader = material(f"{name} {i}", hue, .85)
            if i < 4:
                p = texture_coords(mat)
                leaf = noise(mat,p,58,2,.62)
                variation = ramp(mat,leaf,[(.24,"829379"),(.58,"e0e0be"),(.81,"fff7d1")])
                connect(mat,mix_color(mat,.68,rgb(hue),variation,"MULTIPLY"),shader.inputs["Base Color"])
                shader.inputs["Subsurface Weight"].default_value = .013
            mats.append(mat)
        for variant in range(2):
            parts = MeshParts()
            parts.wood((0,0,-.035), (.009,0,.81), .037, 4)
            if index < 2:
                for tier in range(9):
                    level = .16+tier*.099
                    width = (.335-tier*.032)*(1.09 if index else .92)
                    count = 7 if tier<6 else 5
                    for branch in range(count):
                        angle = branch*2*pi/count + tier*2.40 + variant + rng.uniform(-.15,.15)
                        slot = min(3,int(rng.uniform(.25,2.7)+tier*.095))
                        parts.needle_spray(level+rng.uniform(-.014,.014),width*rng.uniform(.80,1.15),
                                          angle,width*rng.uniform(.21,.38),slot,rng)
                parts.branch((0,0,.90),(.007,0,1.065),.033,.002,2)
            else:
                for branch in range(8):
                    angle = 2.39996 * branch + variant
                    d = rng.uniform(.11,.32) * (1 - .05 * branch)
                    target = (d*cos(angle),d*sin(angle),rng.uniform(.54,.84))
                    parts.wood((0,0,.31+branch*.028), target, .012, 4)
                    for lobe in range(3 if alpine else 4):
                        delta = angle + lobe * 2.1
                        p = (target[0]+cos(delta)*.095,target[1]+sin(delta)*.095,target[2]+lobe*.073)
                        size = rng.uniform(.093,.143) * (1.1 if index==3 else 1)
                        primitive = smooth_sphere if lobe == 1 else sphere
                        parts.ellipsoid(primitive,p,(size*1.15,size,size*.89),delta,(branch+lobe)%4,variant*41+lobe)
                        tip=(p[0]+size*.70*cos(delta),p[1]+size*.70*sin(delta),p[2]+size*.36)
                        parts.ellipsoid(sphere,tip,(size*.58,size*.44,size*.5),delta,min(3,(branch+lobe)%4+1),branch)
            models.append(mesh(f"{name} variant {variant + 1}", parts.vertices, parts.faces, mats, parts.slots))
    return models
