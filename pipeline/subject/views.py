"""Inventory public Commons image candidates by property. Coordinates are not camera poses."""

from pathlib import Path
import os, json, math, requests, sys, time, gzip, re, html
from urllib.parse import urlsplit

root = Path("data/raw/subject")
cache = root / "geotags"
cache.mkdir(parents=True, exist_ok=True)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, rows):
    Path(path).write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


legacy = {
    483,
    404,
    438,
    668,
    881,
    166,
    86,
    252,
    715,
    439,
    426,
    1625,
    1100,
    1334,
    1312,
    1113,
    880,
    707,
    233,
    661,
    592,
    524,
    395,
    373,
    326,
    307,
}
records = {r["id"]: r for r in load("assets/editions/index.json")["records"] if r["id"] not in legacy}
names = {p[0]: p[1] for p in load("assets/heritage.json")["rows"]}
http = requests.Session()
http.headers["User-Agent"] = os.getenv(
    "EARTH_USER_AGENT",
    "EarthExplorer/0.11 (local educational globe; Wikimedia Commons attribution research) python-requests",
)


def file(uid):
    return cache / f"{uid}.json.gz"


def inventory(uid):
    r = records[uid]
    params = dict(
        action="query",
        format="json",
        generator="geosearch",
        ggsnamespace=6,
        ggslimit=45,
        ggsradius=550 if r["structures"] else 4500,
        ggscoord=f"{r['y']:.6f}|{r['x']:.6f}",
        prop="coordinates|imageinfo",
        colimit=50,
        iiprop="url|size|extmetadata",
        iiurlwidth=960,
        iiextmetadatafilter="Artist|LicenseShortName|LicenseUrl|GPSImgDirection|ObjectName|DateTimeOriginal",
        maxlag=5,
    )
    resp = http.get("https://commons.wikimedia.org/w/api.php", params=params, timeout=24)
    if resp.status_code == 429:
        print("Retry-After", resp.headers.get("Retry-After", "unspecified"), flush=True)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise ValueError(data["error"])
    file(uid).write_bytes(gzip.compress(resp.content, mtime=0))


def clean(v):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", v)).split())[:300]


def candidates(uid):
    r = records[uid]
    if not file(uid).exists():
        return []
    pages = json.loads(gzip.decompress(file(uid).read_bytes())).get("query", {}).get("pages", {})
    out = []
    for page in pages.values():
        if not page.get("imageinfo") or not page.get("coordinates"):
            continue
        a = page["imageinfo"][0]
        m = a.get("extmetadata", {})
        val = lambda k: clean(m.get(k, {}).get("value", ""))
        terms = val("LicenseShortName")
        author = val("Artist")
        if (
            not re.fullmatch("CC BY(?:-SA)? (?:[1234]\\.0|2\\.5)|CC0|Public domain", terms, re.I)
            or terms.startswith("CC BY")
            and not author
        ):
            continue
        if min(a["width"], a["height"]) < 350 or max(a["width"], a["height"]) > 3.3 * min(
            a["width"], a["height"]
        ):
            continue
        title = page["title"][5:]
        if not title.lower().endswith((".jpg", ".jpeg")) or re.search(
            r"\b(map|logo|model|postcard|museum object|locator|plan|selfie|portrait|infotafel|plaque|aquarelle|interior|interieur|sign|stamp|panorama 360|sculpture|drawing|diagram|painting|document|manuscript|statue of|people)\b",
            title,
            re.I,
        ):
            continue
        link = a.get("thumburl", "")
        u = urlsplit(link)
        if (
            u.scheme != "https"
            or u.hostname not in ["thumb.wikimedia.org", "upload.wikimedia.org"]
            or not a["descriptionurl"].startswith("https://commons.wikimedia.org/wiki/File:")
        ):
            continue
        c = page["coordinates"][0]
        x = (c["lon"] - r["x"]) * 111195 * math.cos(math.radians(r["y"]))
        y = (c["lat"] - r["y"]) * 111195
        out.append(
            dict(
                id=page["pageid"],
                title=title,
                license=terms,
                terms=val("LicenseUrl"),
                author=author,
                thumb=link,
                url=a["descriptionurl"],
                x=round(x, 1),
                y=round(y, 1),
                metres=round(math.hypot(x, y), 1),
                heading=val("GPSImgDirection"),
            )
        )
    return sorted(out, key=lambda a: a["metres"])


priority = [
    80,
    81,
    83,
    345,
    344,
    600,
    601,
    162,
    1569,
    163,
    164,
    933,
    2520,
    1441,
    818,
    965,
    320,
    3202,
    600,
    311,
    398,
    320,
    65,
    91,
    705,
    274,
    682,
    131,
    708,
    527,
    1021,
    812,
    148,
    124,
    447,
    437,
    100,
    28,
    1421,
    1418,
    40,
    260,
    440,
    140,
    120,
    119,
    75,
    547,
    154,
]
if __name__ == "__main__":
    order = list(
        dict.fromkeys(
            [k for k in priority if k in records]
            + sorted(records, key=lambda k: (not records[k]["structures"], k))
        )
    )
    if len(sys.argv) > 1:
        order = [int(x) for x in sys.argv[1:]]
    n = 0
    count = 0
    last = 0
    for j, uid in enumerate(order):
        try:
            if not file(uid).is_file():
                time.sleep(max(0, 4.0 + last - time.monotonic()))
                last = time.monotonic()
                inventory(uid)
            a = candidates(uid)
            n += len(a)
            count += bool(a)
            if j < 8 or (j + 1) % 40 == 0:
                print(j + 1, uid, len(a), count, n, flush=True)
        except Exception as e:
            print(uid, str(e)[:155], flush=True)
            if any(t in str(e) for t in ("403", "429", "too-busy", "ratelimited")):
                sys.exit(75)
            if "maxlag" in str(e):
                time.sleep(10)
    print("Done", count, n)
