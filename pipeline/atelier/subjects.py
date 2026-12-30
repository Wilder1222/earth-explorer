"""Map named subjects to freely licensed Commons photographs."""

from sources import request, cache
from commons import meta, photos, norm
import json, sys
from pathlib import Path

titles = {
    p[1]: p[3] for p in json.loads(Path("src/engine/pieces.json").read_text(encoding="utf-8-sig"))[:27]
}
titles.update(
    corcovado="Christ the Redeemer (statue)",
    tulou="Chuxi Tulou cluster",
    arc="Arc de Triomphe",
    shard="The Shard",
    petronas="Petronas Towers",
    taipei="Taipei 101",
)
titles.update(
    parthenon="Parthenon",
    kukulkan="El Castillo, Chichen Itza",
    pearl="Oriental Pearl Tower",
    heaven="Hall of Prayer for Good Harvests",
    crane="Yellow Crane Tower",
    taj="Taj Mahal",
    sydney="Sydney Opera House",
    dubai="Burj Khalifa",
    giza="Giza pyramid complex",
    bigben="Big Ben",
    toronto="CN Tower",
    tokyo="Tokyo Tower",
    badaling="Badaling",
    eiffel="Eiffel Tower",
    rome="Colosseum",
)
titles.update(
    empire="Empire State Building",
    chrysler="Chrysler Building",
    oneworld="One World Trade Center",
    willis="Willis Tower",
    marina="Marina Bay Sands",
    boc="Bank of China Tower (Hong Kong)",
    golden="Golden Gate Bridge",
    bridge="Tower Bridge",
    brooklyn="Brooklyn Bridge",
    belem="Belém Tower",
    milan="Milan Cathedral",
    hagia="Hagia Sophia",
    rock="Dome of the Rock",
    lotus="Lotus Temple",
    gateway="Gateway of India",
    indiagate="India Gate",
    basil="Saint Basil's Cathedral",
    castle="Neuschwanstein Castle",
    whitehouse="White House",
    sagrada="Sagrada Família",
    arab="Burj Al Arab",
    peter="St. Peter's Basilica",
    louvre="Louvre Pyramid",
    sun="Pyramid of the Sun",
    kinkaku="Kinkaku-ji",
    inari="Fushimi Inari-taisha",
    gherkin="30 St Mary Axe",
    flatiron="Flatiron Building",
    pantheon="Pantheon, Rome",
    skyau="Sydney Tower",
    mosque="Sheikh Zayed Grand Mosque",
    azadi="Azadi Tower",
    hassan="Hassan II Mosque",
    moscow="Ostankino Tower",
    vancouver="Harbour Centre",
    pisa2="Pisa Cathedral",
    europe="Atomium",
    monas="National Monument (Indonesia)",
    brazil="Cathedral of Brasília",
    torii="Itsukushima Shrine",
    blue="Blue Mosque, Istanbul",
    malaya="Merdeka 118",
    arcus="Gateway Arch",
    dome="United States Capitol",
    calgary="Calgary Tower",
    temple="Temple of the Emerald Buddha",
    taihe="Forbidden City",
    sphinx="Great Sphinx of Giza",
    hoc="Ho Chi Minh Mausoleum",
    cnwall="Mutianyu",
    tree="Supertree Grove",
    pagoda="Shwedagon Pagoda",
    merlion="Merlion",
    pyramid="Pyramid of the Moon",
    osaka="Osaka Castle",
    castle2="Matsumoto Castle",
    cn2="Canton Tower",
    palace2="Palace of Westminster",
    barcelona="Torre Glòries",
    temple2="Tikal Temple I",
)
if __name__ == "__main__":
    rows = {}
    for i in range(0, len(titles), 30):
        batch = list(titles.items())[i : i + 30]
        data = request(
            "subjects-" + str(i),
            "https://en.wikipedia.org/w/api.php",
            {
                "format": "json",
                "action": "query",
                "titles": "|".join(t for k, t in batch),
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
        for key, t in batch:
            t = aliases.get(t, t)
            t = aliases.get(t, t)
            a = next((p for p in data["pages"].values() if p["title"] == t), None)
            if a and "pageimage" in a:
                point = a.get("coordinates", [{}])[0]
                rows[key] = dict(
                    id=key,
                    label=t,
                    entity=a.get("pageprops", {}).get("wikibase_item", ""),
                    title=norm(a["pageimage"]),
                    lon=point.get("lon"),
                    lat=point.get("lat"),
                )
    print(len(rows), flush=True)
    (cache / "subject-index.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
    found = meta(rows)
    (cache / "subjects.json").write_text(json.dumps(found, ensure_ascii=False), encoding="utf8")
    print(len(found), flush=True)
    if "--images" in sys.argv:
        photos(found)
