"""AI working depth for silhouette and scale-free shape studies. Never write photograph pixels to release assets."""

from views import *
import hashlib, numpy as np, onnxruntime as ort
from PIL import Image, ImageOps
from scipy.ndimage import sobel, gaussian_filter, gaussian_filter1d
from scipy.signal import find_peaks

d = root / "depth"
d.mkdir(exist_ok=True)
sha = "fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d"
model = root / "model_quantized.onnx"
if not model.exists():
    r = http.get(
        "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/4472b7362082ad9968fee890ca0f1e5aca36b93d/onnx/model_quantized.onnx",
        timeout=180,
    )
    r.raise_for_status()
    if hashlib.sha256(r.content).hexdigest() != sha:
        raise ValueError("Unexpected weight file")
    model.write_bytes(r.content)
assert hashlib.sha256(model.read_bytes()).hexdigest() == sha
op = ort.SessionOptions()
op.intra_op_num_threads = 4
op.inter_op_num_threads = 1
op.add_session_config_entry("session.intra_op.allow_spinning", "0")
session = ort.InferenceSession(str(model), sess_options=op, providers=["CPUExecutionProvider"])


def depth(path, limit=294):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        size = [max(126, round(i * limit / max(w, h) / 14) * 14) for i in (w, h)]
        rgb = np.asarray(im.resize(size, Image.Resampling.BICUBIC), dtype="f4") / 255
    normalized = (rgb - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    q = session.run(None, {"pixel_values": normalized.transpose(2, 0, 1)[None].astype("f4")})[0][0]
    lo, hi = np.percentile(q, [2, 98])
    if not np.isfinite(q).all() or hi - lo < 0.001:
        raise ValueError("Empty estimation")
    return np.clip((q - lo) / (hi - lo), 0, 1).astype("f4")


def metrics(z):
    h, w = z.shape
    q = gaussian_filter(z, 1.15)
    row = sobel(q, axis=0) / 8
    col = sobel(q, axis=1) / 8
    mask = (q > 0.18) & (q < 0.86)
    signal = np.mean(abs(row) * mask, axis=1)
    peaks = find_peaks(
        gaussian_filter1d(signal, 1.1),
        distance=h * 0.042,
        prominence=max(0.0009, np.percentile(signal, 75) * 0.35),
    )[0]
    contour = np.argmax(q > 0.21, axis=0)
    profile = np.interp(np.linspace(0, w - 1, 40), np.arange(w), contour / h)
    return dict(
        planes=[round(float(j / h), 3) for j in peaks],
        roughness=round(float(np.mean(abs(z - q))), 6),
        skyline=[int(a * 100) for a in profile],
        horizontal=round(float(np.mean(abs(row)) / (0.0001 + np.mean(abs(col)))), 3),
        front=round(float(mask.mean()), 3),
    )


if __name__ == "__main__":
    old = Path("data/raw/atelier")
    items = {}
    for name in ["matches", "subjects", "additional", "extra"]:
        items.update(load(old / (name + ".json")))
    selected = {
        s["id"]: s["paint"]
        for s in load("assets/atelier/index.json")["rows"]
        if s["id"] in records and s["paint"]
    }
    selected.update(
        {
            p[1]: p[1]
            for p in load("src/engine/pieces.json")
            if p[1] in items and p[1] in load(old / "measured.json")
        }
    )
    results = {}
    for uid, ref in selected.items():
        f = old / "commons" / (hashlib.sha256(items[ref]["thumb"].encode()).hexdigest() + ".jpg")
        p = d / (str(uid) + ".npy")
        if not p.exists():
            np.save(p, depth(f))
        results[str(uid)] = dict(ref=ref, **metrics(np.load(p)))
        if len(results) % 50 == 0:
            print(len(results), flush=True)
            save(root / "analysis.tmp", results)
    save(root / "analysis.json", results)
    print("Done", len(results), flush=True)
