"""Map overlapping views with distinct camera intrinsics. Keep only evidence backed by testable matches."""

from views import *
import pycolmap as pc
import numpy as np
import hashlib


def align(uid):
    images = root / "photos" / str(uid)
    names = sorted(p.name for p in images.glob("*.jpg"))
    if len(names) < 3:
        return
    out = root / "align" / str(uid) / str(len(names))
    out.mkdir(parents=True, exist_ok=True)
    if (out / "result.json").exists():
        print(load(out / "result.json"))
        return
    pc.logging.minloglevel = pc.logging.ERROR
    db = out / "features.db"
    ex = pc.FeatureExtractionOptions()
    ex.max_image_size = 1240
    ex.num_threads = 4
    ex.sift.max_num_features = 4400
    pc.extract_features(
        db,
        images,
        image_names=names,
        camera_mode=pc.CameraMode.PER_IMAGE,
        extraction_options=ex,
        device=pc.Device.cpu,
    )
    opts = pc.FeatureMatchingOptions()
    opts.num_threads = 4
    opts.use_gpu = False
    pc.match_exhaustive(db, matching_options=opts, device=pc.Device.cpu)
    opts = pc.IncrementalPipelineOptions()
    opts.min_model_size = 3
    opts.num_threads = 4
    opts.random_seed = 83
    opts.mapper.init_min_tri_angle = 7.5
    opts.mapper.init_min_num_inliers = 64
    opts.mapper.abs_pose_min_num_inliers = 38
    opts.max_num_models = 4
    opts.structure_less_registration_fallback = False
    recs = pc.incremental_mapping(db, images, out, options=opts)
    result = []
    for k, r in recs.items():
        r.update_point_3d_errors()
        xyz = [p.xyz for p in r.points3D.values() if p.track.length() >= 3 and p.error <= 1.8]
        if len(xyz) < 4:
            continue
        x = np.array(xyz)
        ctr = np.median(x, axis=0)
        projected = []
        for im in r.images.values():
            v = im.projection_center() - ctr
            projected.append(v / np.linalg.norm(v))
        v = np.array(projected)
        angle = math.degrees(math.acos(np.clip((v @ v.T).min(), -1.0, 1.0)))
        rmse = np.sqrt(np.mean([p.error**2 for p in r.points3D.values()]))
        approved = bool(len(r.images) >= 3 and len(xyz) >= 100 and rmse < 1.9 and angle > 10.0)
        result.append(
            dict(
                model=k,
                photos=[int(Path(im.name).stem) for im in r.images.values()],
                points=len(r.points3D),
                stable=len(xyz),
                reprojectionRms=round(float(rmse), 3),
                span=round(angle, 2),
                accepted=approved,
            )
        )
        r.export_PLY(str(out / f"working-{k}.ply"))
    print(uid, len(names), result, flush=True)
    save(out / "result.json", result)


if __name__ == "__main__":
    for uid in map(int, sys.argv[1:]):
        align(uid)
