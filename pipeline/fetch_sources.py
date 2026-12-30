"""Fetch the release inputs and reject any change to the approved bytes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
SOURCES = json.loads((ROOT / "pipeline/config/sources.json").read_text(encoding="utf-8"))["sources"]


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_source(name):
    path = RAW / name
    if not path.is_file() or sha256(path) != SOURCES[name]["sha256"]:
        raise ValueError(f"Missing or changed source: {path}. Run npm run assets:fetch.")
    return path


def fetch_sources():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, source in SOURCES.items():
        target = RAW / name
        if target.is_file() and sha256(target) == source["sha256"]:
            print(f"Verified {name}", flush=True)
            continue
        with NamedTemporaryFile(dir=RAW, suffix=".part", delete=False) as stream:
            temporary = Path(stream.name)
        try:
            subprocess.run([
                shutil.which("curl") or "curl", "--fail", "--silent", "--show-error", "--location",
                "--retry", "3", "--connect-timeout", "20", "--max-time", "1200", "--output",
                str(temporary), source["url"]
            ], check=True)
            if sha256(temporary) != source["sha256"]:
                raise ValueError(f"Download SHA-256 mismatch: {name}")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Downloaded and verified {name}", flush=True)


if __name__ == "__main__":
    fetch_sources()
