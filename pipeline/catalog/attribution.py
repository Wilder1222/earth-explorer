"""Independent transformed building database. No UNESCO names or descriptions."""

from pathlib import Path
import json, gzip

src = Path("data/raw/batch/ready")
b = {
    "license": "ODbL-1.0",
    "source": "Overture Maps Buildings 2026-12-16.0 · see LICENSE-NOTES.txt",
    "columns": [
        "x",
        "south",
        "height",
        "minHeight",
        "floors",
        "roofShape",
        "roofHeight",
        "kind",
        "roof",
        "facade",
        "name",
        "id",
        "source",
    ],
    "coordinates": "metres east/south of [longitude,latitude] at 111195 m per degree of latitude",
    "tiles": [],
}
for f in sorted(src.glob("*.json")):
    s = json.loads(f.read_text(encoding="utf8"))
    if s["buildings"]:
        b["tiles"].append([s["uid"], s["lon"], s["lat"], s["buildings"]])
Path("assets/editions/buildings.json.gz").write_bytes(
    gzip.compress(
        json.dumps(b, ensure_ascii=False, separators=(",", ":")).encode(), compresslevel=6, mtime=0
    )
)
print(len(b["tiles"]))
