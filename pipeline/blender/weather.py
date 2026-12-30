"""Procedural weather, ripples and closed-loop motion shared by the two miniatures."""
from math import cos, pi, sin

import bpy
from mathutils import Vector

from scene_tools import connect, link, mesh, node, noise, rgb

FPS = 24
FRAMES = 96
PHASE = f"((frame-1)%{FRAMES})*{2*pi/FRAMES:.16f}"


def math_node(mat, operation, a, b=0, label=None):
    op = node(mat, "ShaderNodeMath", label)
    op.operation = operation
    for socket, value in zip(op.inputs, (a, b)):
        if isinstance(value, bpy.types.NodeSocket):
            connect(mat, value, socket)
        else:
            socket.default_value = value
    return op.outputs[0]


def cycle_phase(mat):
    value = node(mat, "ShaderNodeValue", "4 s · loop phase in radians")
    value.outputs[0].driver_add("default_value").driver.expression = PHASE
    return value.outputs[0]


def flowing_ripples(mat, p, vector, strength=3.2):
    """A travelling wave packet with stationary bank noise. Phase wraps by exactly 2π."""
    direction = node(mat, "ShaderNodeVectorMath", "Wave fronts")
    direction.operation = "DOT_PRODUCT"
    connect(mat, p, direction.inputs[0])
    direction.inputs[1].default_value = vector
    turbulence = noise(mat, p, 8.5, 3, .62)
    front = math_node(mat, "ADD", direction.outputs["Value"], math_node(mat, "MULTIPLY", turbulence, strength))
    angle = math_node(mat, "ADD", front, cycle_phase(mat))
    wave = math_node(mat, "SINE", angle)
    return math_node(mat, "ADD", math_node(mat, "MULTIPLY", wave, .5), .5)


def drift(obj, offset, lift, seed):
    """Orbit around the placed center. The tangent ellipse closes without a direction cut."""
    origin = tuple(obj.location)
    for i in range(3):
        if offset[i] or lift[i]:
            driver = obj.driver_add("location", i).driver
            driver.expression = (f"{origin[i]:.8f}+{offset[i]:.8f}*sin({PHASE}+{seed:.6f})"
                                 f"+{lift[i]:.8f}*cos({PHASE}+{seed:.6f})")


def vapor(name, variant, mist=False):
    """Author the density as a local Geometry Nodes volume, entirely inside the blend."""
    mat_name="MAT_Valley mist" if mist else "MAT_Daylit cumulus"
    mat=bpy.data.materials.get(mat_name)
    if mat is None:
        mat=bpy.data.materials.new(mat_name)
        mat.use_nodes=True
        mat.node_tree.nodes.clear()
        out=node(mat,"ShaderNodeOutputMaterial")
        phase=node(mat,"ShaderNodeVolumePrincipled","Daylight scattering in condensed water")
        phase.inputs["Color"].default_value=rgb("e7eff2" if mist else "fffdf7")
        phase.inputs["Density"].default_value=3.4 if mist else 15.5
        phase.inputs["Anisotropy"].default_value=.13
        phase.inputs["Emission Color"].default_value=rgb("eaf0f5")
        particles=node(mat,"ShaderNodeVolumeInfo")
        ambient=math_node(mat,"MULTIPLY",particles.outputs["Density"],.24 if mist else 1.05,"Diffuse skylight fill")
        connect(mat,ambient,phase.inputs["Emission Strength"])
        connect(mat,phase.outputs["Volume"],out.inputs["Volume"])

    group=bpy.data.node_groups.new(name+" · density field","GeometryNodeTree")
    group.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    erosion=group.interface.new_socket(name="Edge breakup",in_out="INPUT",socket_type="NodeSocketFloat")
    erosion.default_value=1.02 if mist else 1.16
    erosion.min_value=0
    erosion.max_value=1.2
    controls=node(group,"NodeGroupInput")
    p=node(group,"GeometryNodeInputPosition").outputs["Position"]
    lobes=[(-.61,-.13,-.15,.28,.27,.22),(-.39,.12,.01,.33,.32,.36),
           (-.16,.26,.19,.30,.34,.50),(.10,-.03,.08,.34,.36,.40),
           (.37,.19,-.03,.30,.32,.33),(.56,-.04,-.10,.23,.27,.20),
           (-.29,-.27,-.12,.28,.24,.23),(.14,-.34,-.09,.28,.23,.21),
           (.74,-.17,-.17,.18,.19,.15),(.81,-.35,-.22,.12,.12,.10),
           (-.56,.35,-.14,.16,.18,.15)]
    if mist:
        lobes=[(-.51,-.08,-.13,.42,.39,.26),(-.12,.14,.08,.55,.41,.37),
               (.31,-.06,-.05,.42,.36,.31),(.60,.14,.15,.30,.30,.25)]
    distance=None
    for i,(x,y,z,rx,ry,rz) in enumerate(lobes):
        y+=.078*sin(variant*1.7+i)
        z+=.065*cos(variant+i*1.93)
        delta=node(group,"ShaderNodeVectorMath",f"Billow {i+1}")
        delta.operation="SUBTRACT"
        connect(group,p,delta.inputs[0])
        delta.inputs[1].default_value=(x,y,z)
        scale=node(group,"ShaderNodeVectorMath")
        scale.operation="MULTIPLY"
        connect(group,delta.outputs[0],scale.inputs[0])
        scale.inputs[1].default_value=(1/rx,1/ry,1/rz)
        length=node(group,"ShaderNodeVectorMath")
        length.operation="LENGTH"
        connect(group,scale.outputs[0],length.inputs[0])
        radial=length.outputs["Value"]
        distance=radial if distance is None else math_node(group,"MINIMUM",distance,radial)
    coarse=noise(group,p,3.9,3,.63)
    fine=noise(group,p,20,2,.63)
    grain=math_node(group,"ADD",math_node(group,"MULTIPLY",coarse,1.95),math_node(group,"MULTIPLY",fine,.81))
    cells=node(group,"ShaderNodeTexVoronoi","Small billows inside the cloud bank")
    cells.inputs["Scale"].default_value=9.4
    connect(group,p,cells.inputs["Vector"])
    billows=math_node(group,"MULTIPLY",math_node(group,"SUBTRACT",.52,cells.outputs["Distance"]),.86)
    warp=math_node(group,"ADD",math_node(group,"SUBTRACT",grain,1.38),billows)
    edge=math_node(group,"MULTIPLY",warp,controls.outputs["Edge breakup"])
    density=math_node(group,"MAXIMUM",0,math_node(group,"ADD",math_node(group,"SUBTRACT",.94,distance),edge))
    density=math_node(group,"POWER",density,1.48)
    cube=node(group,"GeometryNodeVolumeCube","Build sparse fog density")
    for axis in "XYZ":
        cube.inputs["Resolution "+axis].default_value=76 if mist else 120
    cube.inputs["Min"].default_value=(-1,-1,-1)
    cube.inputs["Max"].default_value=(1,1,1)
    connect(group,density,cube.inputs["Density"])
    assign=node(group,"GeometryNodeSetMaterial")
    assign.inputs["Material"].default_value=mat
    connect(group,cube.outputs["Volume"],assign.inputs["Geometry"])
    end=node(group,"NodeGroupOutput")
    connect(group,assign.outputs["Geometry"],end.inputs["Geometry"])
    return mesh(name,[],[],[mat]),group


def place_vapor(name,formation,folder,position):
    carrier,group=formation
    obj=link(name,carrier,folder,position)
    mod=obj.modifiers.new("Cloud density","NODES")
    mod.node_group=group
    return obj


def valley_mist(folder, field):
    ribbon = vapor("Valley inversion", 2, mist=True)
    for i, (x,y,width) in enumerate([(-.72,-.46,.83),(.66,-.50,.71),(1.85,-.93,.50)]):
        z = float(field.relief(x,y))
        bank = place_vapor(f"Valley mist {i+1}",ribbon,folder,(x,y,z+.14))
        bank.scale = (width,.24,.090)
        bank.rotation_euler.z = -.17 + i*.09
        drift(bank,Vector((.20,.035,0)),Vector((.012,-.035,.026)),i*1.46)
