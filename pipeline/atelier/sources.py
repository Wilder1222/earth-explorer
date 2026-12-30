"""Refresh small catalogue metadata sets. No photographs are copied into the application."""

from pathlib import Path
import requests, json, time, os

cache = Path("data/raw/atelier")
cache.mkdir(exist_ok=True, parents=True)
headers = {
    "User-Agent": os.getenv(
        "EARTH_USER_AGENT",
        "EarthExplorerModel/0.10 (https://github.com/earth-explorer; local heritage research) python-requests",
    )
}


def request(name, url, params):
    f = cache / name
    if f.exists():
        return json.loads(f.read_bytes())
    r = requests.get(url, headers=headers, params=params, timeout=90)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise ValueError(data["error"])
    f.write_bytes(r.content)
    return data


if __name__ == "__main__":
    query = 'SELECT ?item ?id ?img ?pos ?label WHERE { ?item wdt:P757 ?id ; wdt:P18 ?img . OPTIONAL { ?item wdt:P625 ?pos } OPTIONAL { ?item rdfs:label ?label . FILTER (lang(?label)="en") } }'
    print(
        len(
            request("places", "https://query.wikidata.org/sparql", {"format": "json", "query": query})[
                "results"
            ]["bindings"]
        ),
        flush=True,
    )
    d = request(
        "records",
        "https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/exports/json",
        {
            "select": "id_no,short_description_en,short_description_zh,main_image_url,main_image_copyright,main_image_caption_en"
        },
    )
    print(len(d))
