"""
Scrape the Wikipedia page for people named in the Epstein files.
Extracts: name, photo URL, description, Wikipedia article URL, section letter.
"""

import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from scraper.photos import (
    HEADERS,
    add_credits,
    add_missing_photos,
    fold,
    title_from_url,
)

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_people_named_in_the_Epstein_files"
WIKIMEDIA_UPLOAD = "https://upload.wikimedia.org/"


def _fix_image_url(src: str) -> str | None:
    """Convert a Wikipedia thumbnail src to a usable HTTPS URL."""
    if not src:
        return None
    if src.startswith("//"):
        src = "https:" + src
    elif src.startswith("/"):
        src = "https://en.wikipedia.org" + src
    # Upscale thumbnail. Wikimedia only serves its standard widths.
    src = re.sub(r"/(\d+)px-", "/330px-", src)
    return src


def _is_wide(width) -> bool:
    """True when the HTML width attribute is a number above 50 px.

    A missing or non-numeric width is not wide: the image is skipped, the
    person and their text are kept.
    """
    try:
        return int(width) > 50
    except (TypeError, ValueError):
        return False


def _image_url(src: str) -> str | None:
    """The HTTPS image URL, or None unless it is on Wikimedia's upload host."""
    url = _fix_image_url(src)
    return url if url and url.startswith(WIKIMEDIA_UPLOAD) else None


def _clean_text(text: str) -> str:
    """Clean up extracted text: collapse whitespace, strip citation numbers."""
    text = re.sub(r"\[\d+\]", "", text)  # remove [1], [23], etc.
    text = re.sub(r"\[citation needed\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _article_url(element, name: str) -> str | None:
    """The link in element whose text or target is the person's own name."""
    for link in element.find_all("a", href=True):
        url = urljoin(WIKI_URL, link["href"]).split("#")[0]
        prefix = "https://en.wikipedia.org/wiki/"
        if not url.startswith(prefix) or url.startswith(prefix + "File:"):
            continue
        if fold(name) in (fold(link.get_text()), fold(title_from_url(url))):
            return url
    return None


def scrape_wikipedia() -> list[dict]:
    """
    Scrape the Wikipedia Epstein files list page.
    Returns a list of person dicts with keys:
        name, photo_url, description, wikipedia_url, section_letter, has_photo
    """
    print("[wiki] Fetching Wikipedia page...", flush=True)
    resp = requests.get(WIKI_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    print(
        f"[wiki] HTTP {resp.status_code}, response length: {len(resp.text)} chars",
        flush=True,
    )

    soup = BeautifulSoup(resp.text, "lxml")
    people = []

    # Find the main content area — there may be multiple mw-parser-output divs;
    # the first one is often a small protection badge. Find the largest one.
    candidates = soup.find_all("div", {"class": "mw-parser-output"})
    if not candidates:
        print("[wiki] ERROR: Could not find any mw-parser-output div", flush=True)
        return []

    content = max(candidates, key=lambda d: len(d.encode_contents()))
    print(
        f"[wiki] Selected content div ({len(content.encode_contents())} bytes)",
        flush=True,
    )

    current_letter = None

    def _get_heading_text(h) -> str:
        """Extract heading text, handling both old and new Wikipedia HTML."""
        # Old format: <h2><span class="mw-headline">Text</span></h2>
        span = h.find("span", {"class": "mw-headline"})
        if span:
            return span.get_text(strip=True)
        # New format (2024+): heading text directly in h2/h3
        # But we need to exclude any edit-section text
        # Remove mw-editsection spans before getting text
        for edit_span in h.find_all("span", {"class": "mw-editsection"}):
            edit_span.decompose()
        return h.get_text(strip=True)

    def _get_container(h):
        """Get the element whose siblings contain the section content.
        New Wikipedia wraps headings in <div class='mw-heading'> divs,
        so the actual content paragraphs are siblings of the wrapper div,
        not siblings of the h2/h3 itself."""
        parent = h.parent
        if (
            parent
            and parent.name == "div"
            and "mw-heading" in (parent.get("class") or [])
        ):
            return parent
        return h

    def _is_heading_boundary(el) -> bool:
        """Check if an element is a heading or a heading wrapper div."""
        if el.name in ("h2", "h3"):
            return True
        return el.name == "div" and "mw-heading" in (el.get("class") or [])

    # Walk through all headings in order
    for heading in content.find_all(["h2", "h3"]):
        # h2 = letter sections (A, B, C, ...)
        if heading.name == "h2":
            letter = _get_heading_text(heading)
            if len(letter) == 1 and letter.isalpha():
                current_letter = letter
            continue

        # h3 = person entries
        if heading.name == "h3":
            if not current_letter:
                continue

            name = _clean_text(_get_heading_text(heading))
            if not name or name.lower() in (
                "references",
                "notes",
                "further reading",
                "external links",
                "see also",
            ):
                continue

            # Headings carry no links. The entry's first paragraphs link the
            # person's own article when there is one.
            wikipedia_url = None

            try:
                # Collect content between this h3 and the next heading
                # Use the container (wrapper div or heading itself) for sibling traversal
                container = _get_container(heading)
                photo_url = None
                description_parts = []

                sibling = container.find_next_sibling()
                while sibling and not _is_heading_boundary(sibling):
                    # Look for images
                    if not photo_url:
                        img = sibling.find("img") if hasattr(sibling, "find") else None
                        if img:
                            src = img.get("src", "")
                            # Skip tiny icons and logos
                            if "wiki" in src.lower() or "upload" in src.lower():
                                if _is_wide(img.get("width")):
                                    photo_url = _image_url(src)
                            elif not src.startswith("data:"):
                                photo_url = _image_url(src)

                    # Collect paragraph text
                    if sibling.name == "p":
                        wikipedia_url = wikipedia_url or _article_url(sibling, name)
                        text = _clean_text(sibling.get_text())
                        if text:
                            description_parts.append(text)

                    sibling = sibling.find_next_sibling()
            except (ValueError, TypeError, KeyError, AttributeError) as e:
                # One malformed entry is skipped; the rest of the list still loads.
                print(f"[wiki] Skipping entry '{name}': {e}", flush=True)
                continue

            description = " ".join(description_parts)

            # Skip entries with no meaningful description
            if len(description) < 20:
                continue

            people.append(
                {
                    "name": name,
                    "photo_url": photo_url,
                    "description": description,
                    "wikipedia_url": wikipedia_url,
                    "section_letter": current_letter,
                    "has_photo": photo_url is not None,
                }
            )

    print(f"[wiki] Scraped {len(people)} people from Wikipedia", flush=True)
    try:
        add_missing_photos(people)
    except (requests.RequestException, RuntimeError, ValueError, KeyError) as e:
        print(f"[photos] Lookup failed, keeping placeholders: {e}", flush=True)
    try:
        add_credits(people)
    except (requests.RequestException, RuntimeError, ValueError, KeyError) as e:
        print(f"[photos] Credit lookup failed: {e}", flush=True)
    without = [p["name"] for p in people if not p["has_photo"]]
    print(f"[photos] {len(without)} without a photo: {', '.join(without)}", flush=True)
    return people


if __name__ == "__main__":
    results = scrape_wikipedia()
    for p in results[:5]:
        print(
            f"  {p['name']} | photo={'yes' if p['has_photo'] else 'no'} | {p['description'][:80]}..."
        )
    print(f"\nTotal: {len(results)} people")
    print(f"With photos: {sum(1 for p in results if p['has_photo'])}")
