"""Pack the tested static builds without local development files."""
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]

for directory, name in (("web", "Web"),):
    source = DIST / directory
    if not (source / "index.html").is_file():
        raise SystemExit(f"Missing build: {source}")
    target = DIST / f"EarthExplorer-{name}-v{VERSION}.zip"
    temporary = target.with_suffix(".zip.tmp")
    with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(source.rglob("*")):
            if file.is_file():
                entry = ZipInfo(file.relative_to(source).as_posix())
                archive.writestr(entry, file.read_bytes(), compress_type=ZIP_DEFLATED)
    temporary.replace(target)
    print(f"{target.name} {target.stat().st_size:,} bytes")
