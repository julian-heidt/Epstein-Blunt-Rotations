"""
Orchestrator: scrape both sources, merge, and seed MongoDB.
Run as: python -m scraper.run
"""

import os
import sys
from collections import Counter
from datetime import UTC, datetime
from urllib.parse import quote_plus

from pymongo import MongoClient
from pymongo.uri_parser import parse_uri

from scraper.jmail import JMAIL_FALLBACK, scrape_jmail
from scraper.merge import _slugify, merge_data
from scraper.photos import UNUSABLE, add_credits, file_from_url
from scraper.wikipedia import scrape_wikipedia


def _build_mongo_uri() -> str:
    """Build MongoDB URI, URL-encoding credentials if provided separately."""
    uri = os.environ.get("MONGO_URI")
    if uri:
        return uri
    user = os.environ.get("MONGO_USERNAME", "")
    password = os.environ.get("MONGO_PASSWORD", "")
    host = os.environ.get("MONGO_HOST", "mongo:27017")
    db = os.environ.get("MONGO_DB", "evil_blunts")
    if user and password:
        return f"mongodb://{quote_plus(user)}:{quote_plus(password)}@{host}/{db}?authSource=admin"
    return f"mongodb://{host}/{db}"


def _db_name(uri: str) -> str:
    """Database name: MONGO_DB when set, else the database in the URI path."""
    env_name = os.environ.get("MONGO_DB")
    if env_name:
        return env_name
    return parse_uri(uri)["database"] or "evil_blunts"


MONGO_URI = _build_mongo_uri()
FORCE_RESEED = os.environ.get("FORCE_RESEED", "false").lower() == "true"


def drop_held_photos(db):
    """Remove stored photos that are in UNUSABLE, from people and saved tables.

    Needs only the database, so it works when Wikimedia is unreachable.
    """

    def held(url):
        return file_from_url(url or "") in UNUSABLE

    try:
        urls = {u for u in db.rotations.distinct("people.photo_url") if held(u)}
        for doc in db.people.find(
            {"photo_url": {"$ne": None}}, {"slug": 1, "photo_url": 1}
        ):
            if held(doc["photo_url"]):
                urls.add(doc["photo_url"])
                db.people.update_one(
                    {"slug": doc["slug"]},
                    {
                        "$set": {"photo_url": None, "has_photo": False},
                        "$unset": {"photo_credit": ""},
                    },
                )
        for url in sorted(urls):
            db.rotations.update_many(
                {"people.photo_url": url},
                {"$set": {"people.$[p].photo_url": None}},
                array_filters=[{"p.photo_url": url}],
            )
    except Exception as e:  # noqa: BLE001 - the site must start without this
        print(f"[WARN] Removing held photos failed: {e}", flush=True)


def backfill_photos(db):
    """Add photos and article links a database seeded earlier is missing.

    Never drops anything. A failure is logged and startup continues. Updates
    made before it stay, and the next start picks up the rest.
    """
    try:
        missing = {
            d["slug"]: d
            for d in db.people.find(
                {"$or": [{"has_photo": False}, {"wikipedia_url": None}]},
                {"slug": 1, "has_photo": 1, "wikipedia_url": 1},
            )
        }
        if not missing:
            return
        scraped = scrape_wikipedia()
        for person in scraped:
            slug = _slugify(person["name"])
            doc = missing.get(slug)
            if not doc:
                continue
            update = {}
            if not doc.get("wikipedia_url") and person["wikipedia_url"]:
                update["wikipedia_url"] = person["wikipedia_url"]
            if not doc.get("has_photo") and person["has_photo"]:
                update["photo_url"] = person["photo_url"]
                update["has_photo"] = True
                # Saved tables keep their own copy of each person.
                db.rotations.update_many(
                    {"people.slug": slug},
                    {"$set": {"people.$[p].photo_url": person["photo_url"]}},
                    array_filters=[{"p.slug": slug}],
                )
            if update:
                db.people.update_one({"slug": slug}, {"$set": update})
    except Exception as e:  # noqa: BLE001 - the site must start without the backfill
        print(f"[WARN] Photo backfill failed: {e}", flush=True)


def backfill_credits(db):
    """Credit the stored photos that have none, including newly backfilled ones."""
    try:
        people = list(
            db.people.find(
                {"has_photo": True, "photo_credit": None},
                {"slug": 1, "photo_url": 1},
            )
        )
        add_credits(people)
        for person in people:
            if person.get("photo_credit"):
                db.people.update_one(
                    {"slug": person["slug"]},
                    {"$set": {"photo_credit": person["photo_credit"]}},
                )
    except Exception as e:  # noqa: BLE001 - the site must start without the credits
        print(f"[WARN] Photo credit backfill failed: {e}", flush=True)


PEOPLE_TMP = "people_seed_tmp"


def replace_people(db, docs):
    """Swap docs in as the people collection without dropping it first.

    Duplicate or empty input is refused before anything changes. The new
    collection is filled and indexed under a temporary name, then renamed
    over the live one, so a failure part way leaves the live data in place.
    """
    if not docs:
        raise ValueError("No people to seed")
    slugs = Counter(d["slug"] for d in docs)
    duplicates = sorted(s for s, n in slugs.items() if n > 1)
    if duplicates:
        raise ValueError(f"Duplicate slugs: {', '.join(duplicates)}")
    tmp = db[PEOPLE_TMP]
    tmp.drop()
    tmp.insert_many(docs)
    tmp.create_index("slug", unique=True)
    tmp.create_index("has_photo")
    tmp.create_index("section_letter")
    tmp.rename("people", dropTarget=True)
    return db["people"]


def seed_database():
    """Run the full scrape + merge + insert pipeline."""
    print("=" * 60, flush=True)
    print("EVIL BLUNTS — Database Seeder", flush=True)
    print("=" * 60, flush=True)

    # Connect to MongoDB
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000)
    db = client[_db_name(MONGO_URI)]
    collection = db["people"]

    # Check if already seeded
    existing = collection.count_documents({})
    if existing > 0 and not FORCE_RESEED:
        print(f"Database already has {existing} documents. Skipping seed.")
        print("Set FORCE_RESEED=true to re-seed.")
        drop_held_photos(db)
        backfill_photos(db)
        backfill_credits(db)
        client.close()
        return

    # Step 1: Scrape Wikipedia
    print("\n--- Step 1: Scraping Wikipedia ---", flush=True)
    try:
        wiki_people = scrape_wikipedia()
    except Exception as e:  # noqa: BLE001 - any scrape failure falls back to other data
        import traceback

        print(f"[ERROR] Wikipedia scraping failed: {e}", flush=True)
        traceback.print_exc()
        wiki_people = []

    if not wiki_people:
        print("[FATAL] No Wikipedia data. Cannot proceed.", flush=True)
        client.close()
        sys.exit(1)

    # Step 2: Scrape jmail
    print("\n--- Step 2: Scraping jmail.world ---")
    try:
        jmail_contacts = scrape_jmail()
    except Exception as e:  # noqa: BLE001 - any scrape failure falls back to other data
        print(f"[WARN] jmail scraping failed: {e}")
        jmail_contacts = []

    if not jmail_contacts:
        print("[WARN] Using fallback jmail data")
        jmail_contacts = JMAIL_FALLBACK

    # Step 3: Merge
    print("\n--- Step 3: Merging data ---")
    merged = merge_data(wiki_people, jmail_contacts)
    print(f"Merged dataset: {len(merged)} people")

    # Add timestamp
    now = datetime.now(UTC)
    for doc in merged:
        doc["created_at"] = now

    # Step 4: Insert into MongoDB
    print("\n--- Step 4: Seeding MongoDB ---")
    try:
        collection = replace_people(db, merged)
    except ValueError as e:
        print(f"[FATAL] {e}. The live collection is unchanged.", flush=True)
        client.close()
        sys.exit(1)

    final_count = collection.count_documents({})
    with_photos = collection.count_documents({"has_photo": True})
    with_emails = collection.count_documents({"email_count": {"$ne": None}})

    print("\nSeed complete!")
    print(f"  Total people:     {final_count}")
    print(f"  With photos:      {with_photos}")
    print(f"  With email count: {with_emails}")
    print("=" * 60)

    client.close()


if __name__ == "__main__":
    seed_database()
