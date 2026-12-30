"""Render RGB-alpha views and known poses for the Aiguille du Midi splat trial."""

import json
from math import cos, radians, sin, tan
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas_stage import paint
from atlas_terrain import grid_mesh
from scene_tools import ASSETS, bilinear, collection, look_at

ANCHOR = (6.8875, 45.8789)
REGION = (6.844, 45.840, 6.933, 45.909)
# Local training units per Three.js scene unit.
SCALE = 19
SIZE = (576, 512)


def get_surface():
    info = json.loads((ASSETS / 'geography.json').read_text(encoding='utf-8'))['alps']
    w, s, e, n = info['bounds']
    h, width = info['height'], info['width']
    visual = np.fromfile(ASSETS / 'alps-height.i16', '<i2').reshape(2, h, width)[1]
    cover = np.fromfile(ASSETS / 'alps-cover.u8', 'u1').reshape(h, width)
    metres = 6371000 * radians(e-w) * cos(radians((n+s)*.5))
    depth = 3.75 * 6371000 * radians(n-s) / metres
    factor = 3.75 * 3 / metres
    u0, v0 = (ANCHOR[0]-w)/(e-w), (n-ANCHOR[1])/(n-s)
    top = (bilinear(visual, u0, v0)-400)*factor
    x, y = np.meshgrid(np.linspace(REGION[0], REGION[2], 194), np.linspace(REGION[1], REGION[3], 216))
    u, v = (x-w)/(e-w), (n-y)/(n-s)
    gx, gz = u*560, v*430
    ix, iz = gx.astype(int), gz.astype(int)
    fx, fz = gx-ix, gz-iz
    # Match the browser's planar triangles so the splats stay aligned to the same ridge.
    a = bilinear(visual, ix/560, iz/430)
    b = bilinear(visual, (ix+1)/560, iz/430)
    c = bilinear(visual, ix/560, (iz+1)/430)
    d = bilinear(visual, (ix+1)/560, (iz+1)/430)
    height = np.where(fx+fz <= 1, a + (b-a)*fx + (c-a)*fz, d+(b-d)*(1-fz)+(c-d)*(1-fx))
    bx, by = (u-u0)*3.75*SCALE, (v0-v)*depth*SCALE
    land = (height-400)*factor
    classes = cover[(v*h).astype(int), (u*width).astype(int)]
    coarse = np.sin(bx*12.2 + by*5.1 + .44*np.sin(by*15.9))
    fine = np.cos(bx*57 - by*33 + .69*np.sin(bx*11))
    bare = np.where(classes == 70, .19, 1)
    terrain_detail = np.clip((bilinear(visual, u, v)-height)*factor*SCALE, -.158, .22)
    relief = (land-top+.0038)*SCALE + .72*terrain_detail + (.031*coarse + .010*fine)*bare

    image = bpy.data.images.load(str(ASSETS / 'alps-color.jpg'))
    pixels = np.empty(width*h*4, np.float32)
    image.pixels.foreach_get(pixels)
    base = pixels.reshape(h, width, 4)[:, :, :3][::-1]
    colors = np.stack([bilinear(base[:, :, i], u, v) for i in range(3)], axis=-1)
    colors = np.where(colors < .04045, colors / 12.92, ((colors + .055) / 1.055)**2.4)
    colors *= (1 + bare*(.11*coarse+.066*fine))[..., None]
    slope = np.hypot(*np.gradient(relief, by[1,0]-by[0,0], bx[0,1]-bx[0,0]))
    rock = np.maximum((classes == 60)*.83, np.clip((slope-.36)/2.4, 0, .76)) * bare
    obj = grid_mesh(collection('Splat training ridge'), bx, by, relief)
    paint(obj.data, colors, np.zeros_like(height), rock, 'Granite, exposed snow and mineral grain')
    return bx, by, relief, colors


def setup():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.render.use_persistent_data = True
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'AgX'
    scene.world = bpy.data.worlds.new('Alpine skylight')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (.77, .88, 1, 1)
    bg.inputs['Strength'].default_value = .9
    sun = bpy.data.lights.new('Warm alpine sun', 'SUN')
    sun.energy, sun.angle, sun.color = 2.35, .14, (1, .94, .84)
    light = bpy.data.objects.new('Sun', sun)
    scene.collection.objects.link(light)
    light.location = (-3.5, -1.9, 5.1)
    look_at(light, (0, 0, 0))
    lens = bpy.data.cameras.new('Training perspective cameras')
    lens.lens, lens.sensor_width, lens.sensor_fit = 42, 36, 'HORIZONTAL'
    camera = bpy.data.objects.new('Training camera', lens)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return scene, camera


def seed_points(path, x, y, z, color):
    srgb = np.clip(1.055 * np.maximum(color, 0)**(1/2.4)-.055, 0, 1)
    fields = np.dtype([('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('r', 'u1'), ('g', 'u1'), ('b', 'u1')])
    rows = np.empty(x[::2, ::2].size, dtype=fields)
    for field, values in zip(fields.names, (x, y, z, *np.moveaxis(srgb*255, -1, 0))):
        rows[field] = values[::2, ::2].ravel()
    header = (f'ply\nformat binary_little_endian 1.0\nelement vertex {len(rows)}\n'
              'property float x\nproperty float y\nproperty float z\nproperty uchar r\n'
              'property uchar g\nproperty uchar b\nend_header\n')
    path.write_bytes(header.encode('ascii') + rows.tobytes())


def main():
    target = Path(sys.argv[sys.argv.index('--')+1]).resolve()
    images = target/'images'
    images.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    x, y, z, rgb = get_surface()
    scene, camera = setup()
    seed_points(target/'init.ply', x, y, z, rgb)
    focal = SIZE[0]*camera.data.lens/camera.data.sensor_width
    format_info = {
        'camera_model': 'OPENCV', 'w': SIZE[0], 'h': SIZE[1], 'fl_x': focal, 'fl_y': focal,
        'cx': SIZE[0]/2, 'cy': SIZE[1]/2, 'camera_angle_x': camera.data.angle_x, 'ply_file_path': 'init.ply',
    }
    (target/'site.json').write_text(json.dumps({
        'anchor': list(ANCHOR), 'region': list(REGION), 'unitsPerSceneUnit': SCALE,
        'trainingCoordinates': 'Blender +Z up. Runtime transform (x,z,-y) / unitsPerSceneUnit.',
    }, indent=2), encoding='utf-8')
    target_pos = Vector((float(x.mean()), float(y.mean()), float((z.min()+z.max())*.47)))
    rings = [(17, 26, 16.2), (21, 46, 16.1), (17, 68, 16.7)]
    for split, poses in [('train', [(r, angle, elev) for count, elev, r in rings
                                     for angle in np.linspace(5+elev/7, 365+elev/7, count, endpoint=False)]),
                         ('val', [(16.0, i*45+17, 39 if i%2 else 56) for i in range(8)])]:
        frames = []
        for i, (radius, azimuth, elevation) in enumerate(poses):
            a, el = radians(azimuth), radians(elevation)
            camera.location = target_pos + radius*Vector((cos(a)*cos(el), sin(a)*cos(el), sin(el)))
            look_at(camera, target_pos)
            bpy.context.view_layer.update()
            file = f'images/{split}-{i:03d}.png'
            scene.render.filepath = str(target/file)
            bpy.ops.render.render(write_still=True)
            frames.append({'file_path': file, 'transform_matrix': [list(row) for row in camera.matrix_world]})
        (target/f'transforms_{split}.json').write_text(json.dumps({**format_info, 'frames': frames}, indent=2),
                                                      encoding='utf-8')


if __name__ == '__main__':
    main()
