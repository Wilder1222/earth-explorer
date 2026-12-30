"""Match P757, P18 and entity coordinates, then resolve licences through Commons."""

from sources import cache, request, headers
from pathlib import Path
import re, json, math, html, sys, requests, time, urllib.parse, hashlib
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from io import BytesIO

out = cache / "commons"
out.mkdir(exist_ok=True)


def read(f):
    return json.loads(f.read_text(encoding="utf-8-sig"))


def norm(title):
    return title.replace("_", " ").strip()


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def tidy(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())[:250]


def select():
    sites = {s["uid"]: s for s in read(Path("data/raw/batch/sites.json"))}
    options = {}
    for item in read(cache / "places")["results"]["bindings"]:
        data = {k: v["value"] for k, v in item.items()}
        key = re.fullmatch(r"0*(\d+)(?:bis|ter|quater|quinquies|sexies|-[0-9]+)?", data["id"], re.I)
        if not key:
            continue
        uid = int(key[1])
        if uid not in sites:
            continue
        s = sites[uid]
        title = norm(urllib.parse.unquote(data["img"].split("/Special:FilePath/")[-1]))
        if not re.search(r"\.(?:jpe?g|png|webp)$", title, re.I):
            continue
        if re.search(
            r"\b(?:map|maps|sketch|logo|satellite image|aerial map|orientation|locator|flag|drawing|stamp|postcard|nasa|diagram|engraving|reconstruction|plan)\b|Giant Wild Goose Pagoda",
            title,
            re.I,
        ):
            continue
        coords = re.search(r"Point\(([-.\d]+) ([-.\d]+)\)", data.get("pos", ""))
        if not coords:
            continue
        x, y = map(float, coords.groups())
        dist = math.hypot((x - s["lon"]) * math.cos(y * math.pi / 180), y - s["lat"]) * 111.195
        if uid == 439 and "Forbidden city" in title:
            dist = 1.8
        if dist > (44 if s["cat"] == "C" else 135):
            continue
        score = dist + (1.8 if "-" in data["id"] else 0)
        row = {
            "id": str(uid),
            "title": title,
            "entity": data["item"].split("/")[-1],
            "label": data.get("label", ""),
            "km": round(dist, 3),
            "ref": data["id"],
        }
        options.setdefault(str(uid), []).append((score, row))
    return {i: min(opt, key=lambda e: (e[0], e[1]["title"]))[1] for i, opt in options.items()}


def meta(rows):
    src = list({p["title"] for p in rows.values()})
    src.sort()
    found = {}
    for j in range(0, len(src), 28):
        batch = src[j : j + 28]
        name = "commons/meta-" + digest(json.dumps(batch)) + ".json"
        params = {
            "action": "query",
            "titles": "|".join("File:" + t for t in batch),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|size",
            "iiurlwidth": 500,
            "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl|Attribution|Credit|UsageTerms",
            "format": "json",
            "redirects": 1,
        }
        try:
            if not (cache / name).is_file():
                time.sleep(1.15)
            res = request(name, "https://commons.wikimedia.org/w/api.php", params)["query"]
            for p in res["pages"].values():
                if "imageinfo" not in p:
                    continue
                t = norm(p["title"][5:])
                a = p["imageinfo"][0]
                md = a["extmetadata"]
                licence = tidy(md.get("LicenseShortName", {}).get("value"))
                if not re.fullmatch(
                    r"CC BY(?:-SA)? [1234]\.0|CC BY(?:-SA)? 2.5|CC0|Public domain", licence, re.I
                ):
                    continue
                author = tidy(md.get("Artist", {}).get("value")) or tidy(
                    md.get("Attribution", {}).get("value")
                )
                if not author and licence.startswith("CC BY"):
                    continue
                if "thumburl" not in a or not a["thumburl"].startswith(
                    ("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")
                ):
                    continue
                found[t] = dict(
                    license=licence,
                    author=author,
                    terms=md.get("LicenseUrl", {}).get("value", ""),
                    url=a["descriptionurl"],
                    thumb=a["thumburl"],
                )
            for k in ["redirects", "normalized"]:
                for z in res.get(k, []):
                    a, b = norm(z["from"][5:]), norm(z["to"][5:])
                    if b in found:
                        found[a] = found[b]
        except Exception as e:
            print("metadata", j, str(e)[:90], flush=True)
            if "429" in str(e):
                time.sleep(60)
        if j % 140 == 0:
            print(j, len(found), flush=True)
    return {k: {**r, **found[r["title"]]} for k, r in rows.items() if r["title"] in found}


def photograph(row):
    k = row["id"]
    f = out / (digest(row["thumb"]) + ".jpg")
    if f.is_file():
        return 1
    try:
        r = requests.get(row["thumb"], headers=headers, timeout=16)
        if r.status_code == 429:
            time.sleep(max(60, int(r.headers.get("Retry-After", "60"))))
            return 0
        r.raise_for_status()
        raw = r.content
        if len(raw) > 4000000:
            return 0
        with Image.open(BytesIO(raw)) as img:
            if min(img.size) < 88 or max(img.size) > 3500:
                return 0
            img.verify()
        f.write_bytes(raw)
        return 1
    except Exception as e:
        print(k, str(e)[:45], flush=True)
        return 0


def photos(rows):
    def jobs():
        for row in rows.values():
            if not (out / (digest(row["thumb"]) + ".jpg")).exists():
                time.sleep(0.43)
            yield row

    with ThreadPoolExecutor(max_workers=3) as ex:
        import collections

        pending = collections.deque()
        count = 0
        for j, row in enumerate(jobs()):
            pending.append(ex.submit(photograph, row))
            if len(pending) == 3:
                count += pending.popleft().result()
            if j % 60 == 0:
                print("photos", j, count, flush=True)
        print("complete", count + sum(a.result() for a in pending), flush=True)


if __name__ == "__main__":
    result = cache / "matches.json"
    if "resume" in sys.argv:
        rows = read(result)
    else:
        rows = select()
        print(len(rows), "candidates", flush=True)
        rows = meta(rows)
        print(len(rows), "metadata", flush=True)
        result.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
    photos(rows)
