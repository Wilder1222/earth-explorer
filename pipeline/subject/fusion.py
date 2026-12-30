"""Calibrate relative monocular inverse-depth against tracks, then cross-check each 3-D sample from a second camera."""

from views import *
import numpy as np, pycolmap as pc
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from estimate import depth


def fuse(uid, path, entry):
    rec = pc.Reconstruction(path / str(entry["model"]))
    points = np.array([p.xyz for p in rec.points3D.values() if p.error < 1.8 and p.track.length() >= 3])
    ctr = np.median(points, axis=0)
    scale = np.median(np.linalg.norm(points - ctr, axis=1))
    views = []
    for im in rec.images.values():
        camera = rec.camera(im.camera_id)
        a = im.cam_from_world().matrix()
        r, t = a[:, :3], a[:, 3]
        c = -(r.T @ t)
        pixel = np.array(
            [p.xy for p in im.points2D if p.has_point3D() and rec.point3D(p.point3D_id).track.length() >= 3]
        )
        coords = np.array(
            [
                rec.point3D(p.point3D_id).xyz
                for p in im.points2D
                if p.has_point3D() and rec.point3D(p.point3D_id).track.length() >= 3
            ]
        )
        if len(coords) < 20:
            continue
        z = coords @ r[2] + t[2]
        f = path / (im.name + ".npy")
        if not f.is_file():
            np.save(f, depth(root / "photos" / str(uid) / im.name, 476))
        q = np.load(f)
        dims = np.array([camera.width, camera.height])
        factor = np.array(q.shape[::-1]) / dims
        pred = map_coordinates(q, (pixel * factor).T[::-1], order=1, mode="nearest")
        inv = 1 / np.maximum(0.001, z)
        model = least_squares(
            lambda p: p[0] * pred + p[1] - inv,
            [0.2 * inv.mean(), 0.8 * inv.mean()],
            loss="soft_l1",
            f_scale=0.018 * inv.mean(),
        ).x
        mad = float(np.median(abs((model[0] * pred + model[1]) / inv - 1)))
        if model[0] <= 0 or mad > 0.105:
            continue
        d = 1 / np.maximum(0.01, model[0] * q + model[1])
        views.append((im.name, r, t, c, camera, factor, d, mad))
    samples = []
    for name, r, t, c, k, fac, d, mad in views:
        xx, yy = np.meshgrid(np.arange(2, d.shape[1], 3), np.arange(2, d.shape[0], 3))
        xy = np.c_[xx.ravel(), yy.ravel()] / fac
        dirs = k.cam_from_img(xy)
        z = d[yy, xx].ravel()
        world = np.c_[dirs * z[:, None], z] @ r + c
        world = world[np.linalg.norm(world - ctr, axis=1) < scale * 2.7]
        matched = np.zeros(len(world), int)
        for other, r2, t2, c2, k2, f2, d2, _ in views:
            if name == other:
                continue
            target = world @ r2.T + t2
            xy2 = k2.img_from_cam(target) * f2
            z2 = map_coordinates(d2, xy2.T[::-1], order=1, mode="constant", cval=0)
            # A camera baseline is needed. Near-duplicate crops cannot vote twice.
            a, b = world - c, world - c2
            cosine = np.sum(a * b, 1) / np.maximum(
                1e-7, np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)
            )
            reliable = (
                (cosine < 0.9986)
                & (cosine > 0.15)
                & (target[:, 2] > 0)
                & (abs(z2 - target[:, 2]) < 0.036 * target[:, 2])
            )
            matched += reliable
        samples.append(world[matched >= 1])
    if not samples:
        return None
    pts = np.concatenate(samples)
    if not len(pts):
        return None
    dist = cKDTree(points).query(pts)[0]
    pts = (pts[dist < scale * 0.24] - ctr) / scale
    if len(pts) < 150:
        return None
    pts = pts[np.unique(np.rint(pts * 180), axis=0, return_index=True)[1]]
    np.savez_compressed(
        path / "fusion.npz", depth=pts.astype("f4"), tracks=((points - ctr) / scale).astype("f4")
    )
    with (path / "cloud.ply").open("w") as f:
        f.write(
            f"ply\nformat ascii 1.0\ncomment Relative only. No georeferencing.\nelement vertex {len(pts)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
        )
        np.savetxt(f, pts, fmt="%.6f")
    summary = dict(
        id=uid,
        count=len(pts),
        images=[int(Path(v[0]).stem) for v in views],
        relativeErrors=[round(v[-1], 5) for v in views],
        sfm=entry,
    )
    save(path / "fusion.json", summary)
    return summary


if __name__ == "__main__":
    for uid in map(int, sys.argv[1:]):
        f = (
            root
            / "align"
            / str(uid)
            / str(len(list((root / "photos" / str(uid)).glob("*.jpg"))))
            / "result.json"
        )
        if not f.exists():
            continue
        for row in sorted(load(f), key=lambda r: -r["stable"]):
            # This small apparent baseline passed the algebraic filter but failed visual inspection.
            if uid == 1569 and f.parent.name == "40" and row["model"] == 2:
                continue
            if row["accepted"]:
                result = fuse(uid, f.parent, row)
                if result:
                    print(result, flush=True)
                    break
