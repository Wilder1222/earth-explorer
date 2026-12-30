"""Bake terrain and color for the shared Web and Portable runtime."""
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling

from fetch_sources import ROOT, SOURCES, check_source, sha256
from prepare_dem import produce
from scenery import alpine_materials, bake_cloud, mix, world_forest

GLOBAL_WIDTH, GLOBAL_HEIGHT = 2160, 1080
ALPS_BOUNDS = (6.105, 45.69, 7.125, 46.235)
ALPS_WIDTH, ALPS_HEIGHT = 1536, 1184


def sample_global(values, lon, lat):
    height, width = values.shape
    x = (lon + 180) / 360 * width - 0.5
    y = np.clip((90 - lat) / 180 * height - 0.5, 0, height - 1)
    i, j = math.floor(x), math.floor(y)
    fx, fy = x - i, y - j
    a, b, c, d = values[[j, j, min(j + 1, height - 1), min(j + 1, height - 1)],
                        [i % width, (i + 1) % width, i % width, (i + 1) % width]]
    return float((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)


def bake_world(work, inputs):
    dem = work / "normalized"
    produce(inputs["etopo-global.tif"], dem, GLOBAL_WIDTH, GLOBAL_HEIGHT)
    shape = (GLOBAL_HEIGHT, GLOBAL_WIDTH)
    elevation = np.fromfile(dem / "height.f32", dtype="<f4").reshape(shape)
    controls = {
        "Everest region": (86.925, 27.988, 4800, 9000),
        "Mariana Trench region": (142.2, 11.35, -11500, -6500),
        "Mid Atlantic": (-35, 0, -6500, -1500),
        "Sahara": (10, 23, 100, 2500),
        "Antarctic Plateau": (0, -89, 1800, 4000)
    }
    samples = {}
    for name, (lon, lat, minimum, maximum) in controls.items():
        value = sample_global(elevation, lon, lat)
        if not minimum <= value <= maximum:
            raise ValueError(f"{name} outside expected range: {value:.0f} m")
        samples[name] = {"lon": lon, "lat": lat, "meters": round(value)}

    slope = np.fromfile(dem / "slope-deg.f32", dtype="<f4").reshape(shape)
    coast = np.fromfile(dem / "coast-pixels.f32", dtype="<f4").reshape(shape)
    scale = (4320, 2160)
    with Image.open(inputs["blue-marble.jpg"]) as source:
        color = np.array(source.convert("RGB").resize(scale, Image.Resampling.LANCZOS), dtype=np.float32)
    # The NASA base image masks ocean in black. Dark inland water is looked up using relief context.
    shade = np.asarray(Image.fromarray(elevation).resize(scale, Image.Resampling.BILINEAR))
    dist = np.asarray(Image.fromarray(coast).resize(scale, Image.Resampling.BILINEAR))
    ocean_in_photo = color.max(axis=2) < 24
    water = (ocean_in_photo & (shade < 170)) | (shade < -800)
    depth = np.clip(-shade / 5300.0, 0, 1)
    shore = np.exp(-np.maximum(-dist, 0) * 0.33) * (1 - depth)
    deep = np.array([20, 83, 127])
    shelf = np.array([50, 167, 166])
    sea = mix(deep, shelf, shore * .75 + (1 - depth) * .25)
    forest_clusters = world_forest(work, color, shade, water)
    # Keep geographic color variation while shifting from satellite exposure to matte model pigments.
    pigment = np.power(color / 255, .82) * 232
    warm = np.array([18, 13, 6])
    color = pigment * .94 + warm
    rock = np.clip((shade - 1000) / 6500, 0, .47)
    color = mix(color, np.array([155, 135, 106]), rock)
    color[water] = sea[water]
    Image.fromarray(np.uint8(np.clip(color, 0, 255))).save(
        work / "world-color.jpg", quality=93, subsampling=0, optimize=True
    )
    elevation.round().astype("<i2").tofile(work / "world-height.i16")
    # Ocean coverage, approximate coastal distance and terrain slope.
    ocean = Image.fromarray(water.astype("u1") * 255).resize((GLOBAL_WIDTH, GLOBAL_HEIGHT), Image.Resampling.BOX)
    channels = np.stack([np.asarray(ocean), np.clip(np.abs(coast) * 27, 0, 255).astype("u1"),
                         np.clip(slope * 4, 0, 255).astype("u1")], axis=-1)
    Image.fromarray(channels).save(work / "world-surface.png", optimize=True)
    return {"width": GLOBAL_WIDTH, "height": GLOBAL_HEIGHT, "controls": samples,
            "forestClusters": forest_clusters, "forestPlacement": "inferred from NASA color and DEM",
            "cumulus": [bake_cloud(work, variant) for variant in range(3)],
            "rasterMeters": "little-endian signed int16; EPSG:4326 pixel centers"}


def bake_alps(work, inputs):
    width, height = ALPS_WIDTH, ALPS_HEIGHT
    transform = from_bounds(*ALPS_BOUNDS, width, height)
    raw = np.full((height, width), np.nan, dtype="float32")
    for name, path in inputs.items():
        if not name.startswith("copdem-"):
            continue
        part = np.full_like(raw, np.nan)
        with rasterio.open(path) as dataset:
            reproject(rasterio.band(dataset, 1), part, dst_transform=transform,
                      dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.bilinear)
        valid = np.isfinite(part)
        raw[valid] = part[valid]
    if raw.shape != (height, width) or raw.min() < 0 or not 4200 < raw.max() < 5000:
        raise ValueError("Alps mosaic is incomplete or out of range")

    cover = np.zeros(raw.shape, dtype="u1")
    with rasterio.open(inputs["worldcover-alps.tif"]) as dataset:
        reproject(rasterio.band(dataset, 1), cover, src_nodata=0,
                  dst_transform=transform, dst_crs="EPSG:4326", resampling=Resampling.mode)
    if np.any(cover == 0) or np.count_nonzero(cover == 10) < 100000:
        raise ValueError("WorldCover does not cover the local DEM")
    surface, water_pixels, lake_count = alpine_materials(work, raw, cover, ALPS_BOUNDS)
    if lake_count < 2 or water_pixels < 1000:
        raise ValueError("Expected visible lake bodies from real land-cover data")
    planes = np.stack([raw.round().astype("<i2"), surface.round().astype("<i2")])
    planes.tofile(work / "alps-height.i16")
    return {
        "width": width, "height": height, "bounds": list(ALPS_BOUNDS),
        "rasterMeters": "little-endian int16; original and visual surface planes; EPSG:4326 pixel centers",
        "minMeters": int(raw.min()), "maxMeters": int(raw.max()),
        "elevationSource": "Copernicus DEM GLO-30", "landCoverSource": "ESA WorldCover 2021 v200",
        "forestPixels": int(np.count_nonzero(cover == 10)), "lakePixels": water_pixels, "lakesInCrop": lake_count
    }


def build_assets():
    inputs = {name: check_source(name) for name in SOURCES}
    target = ROOT / "assets/geography"
    target.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target) as folder:
        work = Path(folder)
        world = bake_world(work, inputs)
        alps = bake_alps(work, inputs)
        files = {path.name: {"sha256": sha256(path), "bytes": path.stat().st_size}
                 for path in sorted(work.iterdir()) if path.is_file()}
        contract = {"schemaVersion": 1, "world": world, "alps": alps, "sources": SOURCES, "files": files}
        for filename in files:
            (work / filename).replace(target / filename)
        metadata = work / "geography.json"
        metadata.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
        metadata.replace(target / metadata.name)
    print(json.dumps({"world": world, "alps": alps, "files": files}, indent=2))


if __name__ == "__main__":
    build_assets()
