"""Collect approved photographs for rigid multiview experiments, excluding duplicate files."""

from views import *
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from io import BytesIO
from hashlib import sha256
from threading import Event

paused = Event()


def grab(record):
    if paused.is_set():
        return 0
    image = folder / (str(record["id"]) + ".jpg")
    if image.exists():
        return 1
    try:
        res = requests.get(record["thumb"], headers={"User-Agent": http.headers["User-Agent"]}, timeout=24)
        if res.status_code in (403, 429):
            paused.set()
            print("Stopped by image service", res.status_code, flush=True)
            return 0
        res.raise_for_status()
        if len(res.content) > 4500000:
            return 0
        with Image.open(BytesIO(res.content)) as img:
            if min(img.size) < 252 or max(img.size) > 3450:
                return 0
            img.verify()
        image.write_bytes(res.content)
        return 1
    except Exception as e:
        print(record["id"], str(e)[:50])
        return 0


if __name__ == "__main__":
    for uid in map(int, sys.argv[1:]):
        folder = root / "photos" / str(uid)
        folder.mkdir(parents=True, exist_ok=True)
        pics = candidates(uid)
        if not pics:
            continue

        def jobs():
            for pic in pics:
                if paused.is_set():
                    break
                if not (folder / (str(pic["id"]) + ".jpg")).exists():
                    time.sleep(0.58)
                yield pic

        with ThreadPoolExecutor(max_workers=2) as pool:
            total = sum(pool.map(grab, jobs()))
        save(
            folder.parent / f"{uid}.json", [p for p in pics if (folder / (str(p["id"]) + ".jpg")).exists()]
        )
        print(uid, len(pics), total, flush=True)
        if paused.is_set():
            sys.exit(75)
