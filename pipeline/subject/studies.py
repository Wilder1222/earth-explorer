"""Triangulate jointly observed patches in a registered view, without extrapolating the missing side."""

from views import *
import pycolmap as pc
import numpy as np
from scipy.spatial import Delaunay


def make(path):
    info = load(path / "fusion.json")
    rec = pc.Reconstruction(path / str(info["sfm"]["model"]))
    points = np.array([p.xyz for p in rec.points3D.values() if p.error < 1.8 and p.track.length() >= 3])
    ctr = np.median(points, axis=0)
    scale = np.median(np.linalg.norm(points - ctr, axis=1))
    fused = np.load(path / "fusion.npz")
    cloud = fused["depth"].astype(float)
    best = None
    for im in rec.images.values():
        if int(Path(im.name).stem) not in info["images"]:
            continue
        camera = rec.camera(im.camera_id)
        a = im.cam_from_world().matrix()
        xyz = (cloud * scale + ctr) @ a[:, :3].T + a[:, 3]
        uv = camera.img_from_cam(xyz)
        w, h = camera.width, camera.height
        active = np.flatnonzero(
            (xyz[:, 2] > 0.01) & (uv[:, 0] >= 0) & (uv[:, 0] < w) & (uv[:, 1] >= 0) & (uv[:, 1] < h)
        )
        # Z-buffer: unite nearby samples from overlapping images, never join a foreground edge to a background plane.
        active = active[np.argsort(xyz[active, 2])]
        cell = uv[active] * 340 / max(h, w)
        ids = active[np.unique(np.floor(cell), axis=0, return_index=True)[1]]
        if len(ids) < 40:
            continue
        tri = Delaunay(uv[ids]).simplices
        pts = cloud[ids[tri]]
        edges = np.linalg.norm(pts - np.roll(pts, 1, 1), axis=2)
        screen = uv[ids[tri]]
        widths = np.linalg.norm(screen - np.roll(screen, 1, 1), axis=2)
        keep = (edges.max(1) < 0.12) & (widths.max(1) < max(h, w) * 0.033) & (edges.min(1) > 0.001)
        f = ids[tri[keep]]
        if best is None or len(f) > len(best[0]):
            best = f, im.name, a[:, :3]
    if not best:
        return
    tri, name, r = best

    def view(x):
        q = x @ r.T
        return np.stack((q[:, 0], q[:, 2], -q[:, 1]), axis=1)

    np.savez_compressed(
        path / "patch.npz", vertices=view(cloud), faces=tri[:, ::-1], tracks=view(fused["tracks"])
    )
    info.update(view=name, faces=len(tri), units="relative", georeferenced=False)
    originals = load(root / "photos" / f"{info['id']}.json")
    info.update(
        sources=[
            {k: p[k] for k in ["id", "title", "author", "license", "url", "terms"]}
            for p in originals
            if p["id"] in info["sfm"]["photos"]
        ]
    )
    print(info["id"], len(cloud), len(tri), name)
    return info


if __name__ == "__main__":
    works = {}
    for file in sorted((root / "align").glob("*/*/fusion.json")):
        if int(file.parent.name) != len(list((root / "photos" / file.parent.parent.name).glob("*.jpg"))):
            continue
        result = make(file.parent)
        if result:
            result["local"] = file.parent.as_posix()
            works[str(result["id"])] = result
    Path("reports/subject").mkdir(parents=True, exist_ok=True)
    save("reports/subject/multiview.json", works)
