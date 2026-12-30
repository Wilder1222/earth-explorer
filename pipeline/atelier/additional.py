"""Only accept free lead images on matching article titles near a missing target."""

from sources import cache, request
from commons import meta, photos, read, norm
from pathlib import Path
import math, time, json

sites = read(Path("data/raw/batch/sites.json"))
previous = read(cache / "matches.json")
rows = {}
for s in sites:
    if str(s["uid"]) in previous:
        continue
    title = s["en"]
    rows[title] = s
    if " and " in title:
        rows[title.split(" and ")[0]] = s
    if " – " in title:
        rows[title.split(" – ")[0]] = s
    if "(" in title:
        rows[title.split("(")[0].strip()] = s
found = {}
for i in range(0, len(rows), 28):
    batch = list(rows)[i : i + 28]
    time.sleep(1.1)
    data = request(
        "missing-" + str(i),
        "https://en.wikipedia.org/w/api.php",
        {
            "format": "json",
            "action": "query",
            "titles": "|".join(batch),
            "prop": "pageimages|coordinates|pageprops",
            "piprop": "name",
            "pilicense": "free",
            "pilimit": 50,
            "ppprop": "wikibase_item",
            "colimit": 50,
            "redirects": 1,
        },
    )["query"]
    aliases = {x["from"]: x["to"] for x in data.get("normalized", []) + data.get("redirects", [])}
    for name in batch:
        s = rows[name]
        t = aliases.get(name, name)
        t = aliases.get(t, t)
        a = next((p for p in data["pages"].values() if p["title"] == t), None)
        if not a or "pageimage" not in a or not a.get("coordinates"):
            continue
        pt = a["coordinates"][0]
        y = pt["lat"]
        x = pt["lon"]
        dist = math.hypot((x - s["lon"]) * math.cos(y * math.pi / 180), y - s["lat"]) * 111.195
        key = str(s["uid"])
        if dist < (26 if s["cat"] == "C" else 100) and (key not in found or dist < found[key]["km"]):
            found[key] = dict(
                id=key,
                title=norm(a["pageimage"]),
                entity=a.get("pageprops", {}).get("wikibase_item", ""),
                km=round(dist, 3),
            )
print("matches", len(found), flush=True)
found = meta(found)
(cache / "additional.json").write_text(json.dumps(found, ensure_ascii=False), encoding="utf8")
print("metadata", len(found), flush=True)
photos(found)
