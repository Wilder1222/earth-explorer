"""Deterministic models and material bakes for the globe and alpine diorama."""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, label, zoom
from skimage.measure import marching_cubes
from PIL import Image


def mix(a, b, weight):
    return a + (b - a) * np.asarray(weight)[..., None]


def world_forest(work, image, elevation, water):
    rng = np.random.default_rng(8421)
    # Equal-area sampling maintains forest density towards the poles.
    lon = rng.uniform(-180, 180, 28_000)
    lat = np.rad2deg(np.arcsin(rng.uniform(-.97, .95, lon.size)))
    height, width = image.shape[:2]
    x = ((lon + 180) / 360 * width).astype(int)
    y = ((90 - lat) / 180 * height).astype(int)
    red, green, blue = image[y, x].T
    forest = np.clip((green - .88 * red - 1) / 18, 0, 1)
    forest *= np.clip((green - blue * 1.01) / 24, 0, 1)
    h = elevation[y, x]
    enough_land = ~water[y, x] & (h > 14)
    treeline = 3370 - np.abs(lat) * 33
    selected = enough_land & (h < treeline) & (rng.random(lon.size) < forest * .79)
    size = (.009 + rng.random(lon.size) ** 1.5 * .026) * (.76 + forest * .24)
    kind = np.where(np.abs(lat) > 42, 1, 0)
    clusters = np.stack((lon, lat, size, kind, rng.random(lon.size)), axis=1)[selected]
    clusters.astype("<f4").tofile(work / "world-forest.f32")
    return len(clusters)


def bake_cloud(work, variant):
    rng = np.random.default_rng(172 + variant * 97)
    shape = (89, 49, 53)
    x, y, z = np.meshgrid(*[np.linspace(-1, 1, n) for n in shape], indexing="ij")
    density = np.zeros(shape, np.float32)
    spread = (.82, .63, .70)[variant]
    for offset in np.linspace(-spread, spread, 12):
        cy = rng.uniform(-.33, .18) + (1 - abs(offset)) * .12
        cz = rng.uniform(-.43, .44)
        sx, sy, sz = rng.uniform(.23, .43, 3)
        shell = (x-offset)**2/sx**2 + (y-cy)**2/sy**2 + (z-cz)**2/sz**2
        density += np.exp(-shell * .83) * rng.uniform(.66, 1.4)
        # Uneven turrets rise above the common base.
        cy += rng.uniform(.29, .53)
        shell = (x-offset)**2/(sx*.71)**2 + (y-cy)**2/(sy*.91)**2 + (z-cz)**2/(sz*.77)**2
        density += np.exp(-shell) * .71
    for resolution, magnitude in [(7, .40), (14, .23), (24, .14), (43, .055)]:
        series = rng.normal(0, 1, (resolution,) * 3)
        fine = zoom(series, np.array(shape) / resolution, order=1)
        density += fine * magnitude * np.clip(density, 0, 1)
    density[[0, -1], :, :] = 0
    density[:, [0, -1], :] = 0
    density[:, :, [0, -1]] = 0
    points, faces, _, _ = marching_cubes(density, level=.55, step_size=2, allow_degenerate=False)
    points = points / (np.array(shape) - 1) * 2 - 1
    points *= [1.0, .55, .88]
    points[:, 1] += .31
    a, b, c = (points[faces[:, j]] for j in range(3))
    if np.sum(a * np.cross(b, c)) < 0:
        faces = faces[:, [0, 2, 1]]
    whiteness = np.clip(.72 + points[:, 1] * .43, .62, 1.0)
    with (work / f"cumulus-{variant}.mesh").open("wb") as stream:
        np.array([len(points), len(faces)], dtype="<u4").tofile(stream)
        np.column_stack([points, whiteness]).astype("<f4").tofile(stream)
        faces.astype("<u4").tofile(stream)
    return {"vertices": len(points), "triangles": len(faces)}


def normalize(a):
    return (a - a.mean()) / max(a.std(), .00001)


def alpine_materials(work, raw, cover, bounds):
    height, width = raw.shape
    ids, count = label(cover == 80)
    sizes = np.bincount(ids.ravel())
    water = (ids > 0) & (sizes[ids] >= 8)
    ids = np.where(water, ids, 0)
    surface = raw.copy()
    for lake in np.unique(ids[water]):
        mask = ids == lake
        surface[mask] = np.median(raw[mask])
    shore = distance_transform_edt(water)

    west, south, east, north = bounds
    dx = 111195 * np.cos(np.deg2rad((south+north)/2)) * (east-west) / width
    dy = 111195 * (north-south) / height
    gy, gx = np.gradient(surface, dy, dx)
    slope = np.hypot(gx, gy)
    bowl = gaussian_filter(surface, 4) - surface
    crevice = np.clip(bowl / 110, 0, 1)
    rng = np.random.default_rng(98)
    grid = rng.normal(size=raw.shape)
    waves = normalize(gaussian_filter(grid, 1.2))
    grain = np.clip(waves * .15 + grid * .04, -.34, .36)
    shaded_forest = mix(np.array([54., 79., 42.]), np.array([91., 108., 62.]),
                        np.clip(.51 + grain - crevice * .25, 0, 1))
    alpine_grass = mix(np.array([110., 122., 72.]), np.array([155., 144., 96.]),
                       np.clip(.34 + grain * .9, 0, 1))
    layers = np.sin(raw * .017 + waves * .96)
    rock = mix(np.array([98., 92., 82.]), np.array([166., 158., 145.]),
               np.clip(.57 + layers * .15 + grain * .8 - crevice * .2, 0, 1))
    ice = mix(np.array([169., 191., 201.]), np.array([236., 235., 224.]),
              np.clip(.75 - slope * .16 - crevice * .28 + grain * .25, 0, 1))
    tree = gaussian_filter((cover == 10).astype(float), 1.35)
    bare = np.clip((slope - .32) / .63, 0, 1) * .78
    bare = np.maximum(bare, gaussian_filter((cover == 60).astype(float), .8) * .98)
    dry = mix(mix(alpine_grass, shaded_forest, tree), rock, bare * (1 - tree))
    built = gaussian_filter((cover == 50).astype(float), .85) * .48
    dry = mix(dry, np.array([154., 132., 105.]), built)
    permanent_ice = gaussian_filter((cover == 70).astype(float), .65)
    snow = np.clip(np.maximum(permanent_ice, (raw - 3450) / 720 * (1.28 - slope*.64)), 0, 1)
    dry = mix(dry, ice, snow)
    deep = mix(np.array([75., 156., 153.]), np.array([27., 95., 121.]), 1 - np.exp(-shore / 13))
    color = np.where(water[..., None], deep, dry * (1 - crevice * .17)[..., None])
    Image.fromarray(np.uint8(np.clip(color, 0, 255))).save(work / "alps-color.jpg", quality=95, subsampling=0)
    Image.fromarray(water.astype("u1") * 255).save(work / "alps-lakes.png", optimize=True)
    cover.astype("u1").tofile(work / "alps-cover.u8")
    # Filter out slopes already represented in the contact geometry.
    grain_height = (surface - gaussian_filter(surface, 2.3)) * .46 + grain * 3.5
    ny, nx = np.gradient(grain_height, dy, dx)
    nx[water] = 0
    ny[water] = 0
    normal = np.stack((-nx, -ny, np.ones_like(nx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    Image.fromarray(np.uint8((normal * .5 + .5) * 255)).save(work / "alps-normal.png", optimize=True)
    return surface, int(np.count_nonzero(water)), int(np.count_nonzero(sizes[1:] >= 8))
