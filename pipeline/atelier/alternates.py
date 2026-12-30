"""Additional freely licensed images from the subject entity, with explicit visual review."""

from sources import cache, request
from commons import read, meta, photos, norm
from measure import measure
import json

subjects = read(cache / "subject-index.json")
ids = {
    k: subjects[k]["entity"] for k in ["pisa", "taipei", "petronas", "corcovado", "treasury", "cordouan"]
}
data = request(
    "entities.json",
    "https://www.wikidata.org/w/api.php",
    {"action": "wbgetentities", "props": "claims", "ids": "|".join(ids.values()), "format": "json"},
)["entities"]
candidate = {}
for key, q in ids.items():
    for i, claim in enumerate(data[q]["claims"].get("P18", [])):
        if claim["rank"] == "deprecated":
            continue
        title = norm(claim["mainsnak"]["datavalue"]["value"])
        candidate[key + "-" + str(i)] = dict(id=key, title=title, entity=q)
rows = meta(candidate)
photos(rows)
result = {}
for r in rows.values():
    if measure(r):
        result.setdefault(r["id"], r)
print({k: v["title"] for k, v in result.items()})
(cache / "extra.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf8")
