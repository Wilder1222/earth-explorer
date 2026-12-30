"""Pack the Brush pilot's degree-0 Gaussian PLY into a versioned SPZ v2 asset."""

import argparse
import gzip
from hashlib import sha256
import json
from math import cos, radians
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial.transform import Rotation
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ("x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity",
            "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3")
SH_C0 = .28209479177387814


def vertices(path):
    with path.open("rb") as stream:
        if stream.readline().strip() != b"ply" or stream.readline().strip() != b"format binary_little_endian 1.0":
            raise ValueError("Expected little-endian binary PLY")
        count, fields, element = 0, [], None
        for line in stream:
            tokens = line.decode("ascii").strip().split()
            if tokens[:1] == ["end_header"]:
                break
            if tokens[:1] == ["element"]:
                element = tokens[1]
                if element == "vertex":
                    count = int(tokens[2])
            if tokens[:1] == ["property"] and element == "vertex":
                if tokens[1] not in ("float", "float32"):
                    raise ValueError("Expected scalar floats in Gaussian PLY")
                fields.append(tokens[2])
        if not count or not set(REQUIRED).issubset(fields):
            raise ValueError("PLY vertex properties do not describe degree-0 Gaussians")
        records = np.fromfile(stream, np.dtype([(key, "<f4") for key in fields]), count)
    if len(records) != count:
        raise ValueError("Incomplete PLY vertex data")
    return np.stack([records[key] for key in REQUIRED], axis=1).astype(np.float64)


def pack_spz(data, site, terrain):
    # Exchange the Blender/Brush Z-up world axes for the existing Three.js Y-up scene.
    scale = float(site["unitsPerSceneUnit"])
    center = data[:, [0, 2, 1]] / scale
    center[:, 2] *= -1
    logs = data[:, 7:10] - np.log(scale)
    alpha = expit(data[:, 6])
    bounds = terrain["bounds"]
    west, south, east, north = bounds
    base_lon, base_lat = site["anchor"]
    lon = base_lon + center[:, 0]/3.75*(east-west)
    lat = base_lat - center[:, 2]/3.75*(east-west)*cos(radians((north+south)*.5))
    w, s, e, n = site["region"]
    # Gradually blend the outer boundary into the terrain and reject points beyond the survey window.
    edge = np.minimum.reduce([(lon-w)/(e-w), (e-lon)/(e-w), (lat-s)/(n-s), (n-lat)/(n-s)])
    fade = np.clip(edge / .12, 0, 1)
    alpha *= fade**2*(3-2*fade)
    usable = (np.isfinite(data).all(axis=1) & (alpha > .034) &
              (np.linalg.norm(data[:, 10:14], axis=1) > .001) & (logs.max(axis=1) < np.log(.027)))
    center, logs, alpha, data = center[usable], logs[usable], alpha[usable], data[usable]
    if len(data) < 1000:
        raise ValueError("Too few finite Gaussians inside the pilot region")
    # The captured colours are display-sRGB. The runtime bypasses tone mapping for this asset.
    srgb = np.clip(.5 + data[:, 3:6]*SH_C0, 0, 1)
    display = np.where(srgb < .04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)
    colors = np.clip((display-.5) * (255*.15/SH_C0) + 127.5, 0, 255).round().astype("u1")
    quaternion = Rotation.from_euler("x", -90, degrees=True) * Rotation.from_quat(data[:, [11, 12, 13, 10]])
    q = quaternion.as_quat(canonical=True)
    rotations = np.clip(q[:, :3]*127.5 + 127.5, 0, 255).round().astype("u1")
    fixed = np.rint(center*(1 << 18)).astype("<i4")
    position = fixed.view("u1").reshape(-1, 4)[:, :3].copy()
    scales = np.clip((logs + 10)*16, 0, 255).round().astype("u1")
    payload = (struct.pack("<III4B", 0x5053474e, 2, len(data), 0, 18, 0, 0) +
               position.tobytes() + (alpha*255).round().astype("u1").tobytes() +
               colors.tobytes() + scales.tobytes() + rotations.tobytes())
    return gzip.compress(payload, compresslevel=9, mtime=0), center


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ply", type=Path)
    parser.add_argument("site", type=Path)
    parser.add_argument("--steps", type=int, required=True)
    args = parser.parse_args()
    site = json.loads(args.site.read_text(encoding="utf-8"))
    terrain = json.loads((ROOT/"assets/geography/geography.json").read_text(encoding="utf-8"))["alps"]
    data = vertices(args.ply)
    payload, centers = pack_spz(data, site, terrain)
    output = ROOT/"assets/splats"
    output.mkdir(parents=True, exist_ok=True)
    name = "aiguille-ridge.spz"
    info = {
        "schemaVersion": 1, "format": "SPZ v2", "training": "Blender multi-view RGB-alpha, Brush 0.3.0",
        "steps": args.steps, "anchor": site["anchor"], "region": site["region"], "file": name,
        "count": len(centers), "sourceCount": len(data), "bytes": len(payload),
        "sha256": sha256(payload).hexdigest(), "sourcePlySha256": sha256(args.ply.read_bytes()).hexdigest(),
        "axes": "scene x east, y up, z south; scene units, local to landmark",
        "bounds": [centers.min(axis=0).tolist(), centers.max(axis=0).tolist()],
        "sources": ["Copernicus DEM GLO-30", "ESA WorldCover", "Poly Haven Rock Face 03"],
    }
    with TemporaryDirectory(dir=output) as folder:
        stage = Path(folder)
        (stage/name).write_bytes(payload)
        (stage/"aiguille-splat.json").write_text(json.dumps(info, indent=2)+"\n", encoding="utf-8")
        (stage/name).replace(output/name)
        (stage/"aiguille-splat.json").replace(output/"aiguille-splat.json")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
