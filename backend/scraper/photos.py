"""
Find free photos for people the list page shows without one.

Only Wikimedia Commons files are used, so licensing matches the list page's own
photos. A person is only looked up through the article the list page links for
them, never by searching for their name: a namesake's face on this site would be
worse than a placeholder.
"""

import re
import unicodedata
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "EvilBlunts/1.0 (https://github.com/julian-heidt/Epstein-Blunt-Rotations)"
}
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
THUMB_WIDTH = 330  # a width Wikimedia serves, see https://w.wiki/GHai
HUMAN = "Q5"
BATCH = 50
# Free files that still must not be used, checked by eye.
UNUSABLE = {
    # A residency card scan. The owner decided not to show it.
    "Karyna Shuliak as she appears on her United States Permanent Resident Card.png",
    # Maria Drokova's P18: a group shot, the middle of which is Vladimir Putin.
    "Vladimir Putin with cadets, Nashi and Rumol - 2006-11-04 03.jpg",
    # Daniel Siad's photo. Its Commons file page no longer exists, so no
    # credit can be found for it and it is not shown.
    "Daniel Siad prior to his death on July 2026.png",
}


def fold(name: str) -> str:
    """Lowercase a name and drop accents, punctuation and a "(...)" suffix."""
    name = re.sub(r"\s*\([^)]*\)$", "", name).replace("ø", "o").replace("Ø", "O")
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.lower()).split())


def title_from_url(url: str) -> str:
    return unquote(url.split("/wiki/", 1)[1].split("#")[0]).replace("_", " ")


def _get(api: str, **params) -> dict:
    params.update(format="json", formatversion="2")
    resp = requests.get(api, params=params, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"{api}: {data['error'].get('info')}")
    return data


def _batches(items: list):
    for i in range(0, len(items), BATCH):
        yield items[i : i + BATCH]


def _articles(titles: list[str]) -> dict[str, tuple[str, str, str | None]]:
    """Map each title to (resolved title, Wikidata id, free lead image)."""
    found = {}
    for batch in _batches(titles):
        query = _get(
            WIKIPEDIA_API,
            action="query",
            titles="|".join(batch),
            prop="pageprops|pageimages",
            ppprop="wikibase_item",
            piprop="name",
            pilicense="free",
            pilimit=str(BATCH),
            redirects="1",
        )["query"]
        normalized = {m["from"]: m["to"] for m in query.get("normalized", [])}
        redirects = {m["from"]: m["to"] for m in query.get("redirects", [])}
        pages = {p["title"]: p for p in query["pages"]}
        for title in batch:
            resolved = normalized.get(title, title)
            resolved = redirects.get(resolved, resolved)
            page = pages.get(resolved, {})
            qid = page.get("pageprops", {}).get("wikibase_item")
            if qid:
                found[title] = (resolved, qid, page.get("pageimage"))
    return found


def _entities(ids: list[str]) -> dict[str, dict]:
    entities = {}
    for batch in _batches(ids):
        entities.update(
            _get(
                WIKIDATA_API,
                action="wbgetentities",
                ids="|".join(batch),
                props="claims|labels|aliases",
                languages="en",
            )["entities"]
        )
    return entities


def _values(entity: dict, prop: str) -> list:
    claims = entity.get("claims", {}).get(prop, [])
    claims = sorted(claims, key=lambda c: c.get("rank") != "preferred")
    return [
        c["mainsnak"]["datavalue"]["value"]
        for c in claims
        if c.get("rank") != "deprecated" and "datavalue" in c["mainsnak"]
    ]


def image_file(
    name: str, resolved_title: str, entity: dict, lead_image: str | None = None
) -> str | None:
    """The person's P18 file, else the article's free lead image.

    None unless the entity is a human who goes by this name.
    """
    if not any(v.get("id") == HUMAN for v in _values(entity, "P31")):
        return None
    known = [resolved_title, entity.get("labels", {}).get("en", {}).get("value", "")]
    known += [a["value"] for a in entity.get("aliases", {}).get("en", [])]
    # A link can redirect to somebody else, such as a spouse or a parent.
    if fold(name) not in {fold(k) for k in known}:
        return None
    files = _values(entity, "P18")
    file = files[0] if files else lead_image
    return file.replace("_", " ") if file else None


def file_from_url(url: str) -> str | None:
    """The file name in a Commons photo or thumbnail URL."""
    path = url.split("?")[0].split("/wikipedia/commons/")
    if len(path) != 2:
        return None
    parts = path[1].split("/")
    if parts[0] == "thumb":
        parts = parts[1:]
    return unquote(parts[2]).replace("_", " ") if len(parts) > 2 else None


def _plain_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for hidden in soup.find_all(style=re.compile(r"display:\s*none")):
        hidden.decompose()
    text = " ".join(soup.get_text().split())
    # US agency files put a whole licensing notice where the author goes.
    agency = re.search(r"released by the (.+?) with the ID", text)
    return agency.group(1) if agency else text


def add_credits(people: list[dict]) -> None:
    """Set photo_credit on everyone with a Commons photo, from Commons metadata.

    A photo held back in UNUSABLE is removed, wherever it came from.
    """
    files = {}
    for person in people:
        file = file_from_url(person.get("photo_url") or "")
        if file in UNUSABLE:
            person.update(photo_url=None, has_photo=False)
        elif file:
            files.setdefault(file, []).append(person)

    for batch in _batches(sorted(files)):
        query = _get(
            COMMONS_API,
            action="query",
            titles="|".join(f"File:{f}" for f in batch),
            prop="imageinfo",
            iiprop="url|extmetadata",
            iiextmetadatafilter="Artist|LicenseShortName",
        )["query"]
        normalized = {m["to"]: m["from"] for m in query.get("normalized", [])}
        for page in query["pages"]:
            info = page.get("imageinfo")
            if not info:
                continue
            meta = info[0].get("extmetadata", {})
            credit = {
                "author": _plain_text(meta.get("Artist", {}).get("value", ""))
                or "Unknown author",
                "license": _plain_text(
                    meta.get("LicenseShortName", {}).get("value", "")
                )
                or "License on file page",
                "url": info[0]["descriptionurl"],
            }
            title = normalized.get(page["title"], page["title"])
            for person in files.get(title.removeprefix("File:"), []):
                person["photo_credit"] = credit


def commons_thumbs(files: list[str]) -> dict[str, str]:
    """Map file names to thumbnail URLs, for usable files on Commons.

    A file with an open deletion request has a disputed license, so skip it.
    """
    urls = {}
    for batch in _batches([f for f in files if f not in UNUSABLE]):
        query = _get(
            COMMONS_API,
            action="query",
            titles="|".join(f"File:{f}" for f in batch),
            prop="imageinfo",
            iiprop="url|extmetadata",
            iiextmetadatafilter="Categories",
            iiurlwidth=str(THUMB_WIDTH),
        )["query"]
        normalized = {m["to"]: m["from"] for m in query.get("normalized", [])}
        for page in query["pages"]:
            info = page.get("imageinfo")
            if not info:
                continue
            categories = info[0].get("extmetadata", {}).get("Categories", {})
            if "Deletion requests" in categories.get("value", ""):
                continue
            url = info[0].get("thumburl") or info[0]["url"]
            title = normalized.get(page["title"], page["title"])
            if "/wikipedia/commons/" in url:
                urls[title.removeprefix("File:")] = url
    return urls


def add_missing_photos(people: list[dict]) -> None:
    """Fill photo_url and has_photo in place for people who have a free image."""
    wanted = [p for p in people if not p["has_photo"] and p["wikipedia_url"]]
    if not wanted:
        return
    articles = _articles([title_from_url(p["wikipedia_url"]) for p in wanted])
    entities = _entities(sorted({a[1] for a in articles.values()}))

    files = {}
    for person in wanted:
        match = articles.get(title_from_url(person["wikipedia_url"]))
        if match:
            resolved, qid, lead = match
            try:
                file = image_file(person["name"], resolved, entities.get(qid, {}), lead)
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                # A malformed entity loses its photo; the others still get theirs.
                print(f"[photos] Skipping {person['name']}: {e}", flush=True)
                continue
            if file:
                files[person["name"]] = file

    thumbs = commons_thumbs(sorted(set(files.values())))
    for person in wanted:
        url = thumbs.get(files.get(person["name"]))
        if url:
            person["photo_url"] = url
            person["has_photo"] = True
    print(
        f"[photos] Added {sum(p['has_photo'] for p in wanted)} of {len(wanted)} "
        "missing photos from Wikimedia Commons",
        flush=True,
    )
