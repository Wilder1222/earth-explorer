"""Read photographs for robust colour and repetition clues without exporting any pixels."""

from pathlib import Path
from commons import cache, read, out, digest
from PIL import Image, ImageOps
import numpy as np
from scipy.ndimage import sobel, gaussian_filter1d
from scipy.signal import find_peaks
import json, sys, re
from concurrent.futures import ThreadPoolExecutor


def rhythm(line):
    a = gaussian_filter1d(line, 1) - gaussian_filter1d(line, 6)
    c = np.correlate(a, a, mode="full")[len(a) - 1 :]
    c = c / max(c[0], 1e-7)
    peaks = find_peaks(c[6 : min(len(a) // 4, 52)], height=0.16, prominence=0.125)[0] + 6
    if not len(peaks):
        return [0, 0]
    j = max(peaks, key=lambda i: c[i])
    return [round(len(line) / j, 1), round(float(c[j]), 3)]


def measure(row):
    key = row["id"]
    f = out / (digest(row["thumb"]) + ".jpg")
    if not f.exists():
        return None
    name = row["title"].lower()
    if any(
        x in name
        for x in (
            "logo",
            "diagram",
            "flag of",
            "relief map",
            "inscription map",
            ".svg",
            "satellite",
            "map of",
            "route map",
            "astronaut",
            "illustration",
            "drawing",
            "floor plan",
            "rendering",
        )
    ):
        return None
    with Image.open(f) as img:
        img = ImageOps.exif_transpose(img)
        img.thumbnail((420, 420))
        pixels = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w = pixels.shape[:2]
    if min(w, h) < 83 or max(w, h) > 3.8 * min(w, h):
        return None
    crop = pixels[int(h * 0.12) : int(h * 0.86), int(w * 0.09) : int(w * 0.91)]
    red, green, blue = crop.transpose(2, 0, 1)
    y = 0.26 * red + 0.64 * green + 0.1 * blue
    sky = (blue > red * 1.11) & (blue > green * 1.022)
    leaf = (green > red * 1.06) & (green > blue * 1.075)
    stone = ~sky & ~leaf & (y > 57) & (y < 232) & ((red - blue) < 116)
    if np.median(y) < 53 or np.mean(y > 249) > 0.52:
        return None

    def swatch(m):
        if m.mean() < 0.022:
            return None
        v = np.median(crop[m], axis=0)
        return [int(round(x)) for x in v]

    xgrad = abs(sobel(y, 1)) / 8
    ygrad = abs(sobel(y, 0)) / 8
    wall = swatch(stone & (y > 96))
    roof = swatch(stone & (red > blue * 1.30) & (red > green * 1.14) & (y > 74))
    foliage = swatch(leaf & (y > 60))
    rock = swatch((~sky) & (y > 60) & (y < 223))
    if not (wall or foliage or rock):
        return None
    edge = round(float(np.mean((xgrad + ygrad) > 19)), 3)
    # The apparent module count is only a bounded style hint. Never infer real width.
    bands = rhythm((ygrad * stone).mean(axis=1))
    bays = rhythm((xgrad * stone).mean(axis=0))
    score = np.mean(stone) > 0.26 and edge > 0.07 and xgrad.mean() > 3 and row.get("km", 0) < 3.5
    meta = dict(
        wall=wall,
        roof=roof,
        leaf=foliage,
        stone=rock,
        bays=bays,
        bands=bands,
        edge=edge,
        pattern=bool(score and (bays[1] > 0.22 or bands[1] > 0.22)),
        size=[w, h],
    )
    return {
        **{
            k: row[k]
            for k in ("id", "title", "entity", "url", "license", "terms", "author", "km")
            if k in row
        },
        **meta,
    }


if __name__ == "__main__":
    rows = {**read(cache / "matches.json"), **read(cache / "subjects.json")}
    if (cache / "extra.json").exists():
        rows.update(read(cache / "extra.json"))
    if (cache / "additional.json").exists():
        rows.update(read(cache / "additional.json"))
    with ThreadPoolExecutor(max_workers=4) as ex:
        vals = list(ex.map(measure, rows.values()))
    data = {r["id"]: r for r in vals if r}
    print(
        len(data),
        "accepted",
        sum(k.isdigit() for k in data),
        "heritage",
        sum(v["pattern"] for v in data.values()),
        "rhythms",
    )
    (cache / "measured.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
