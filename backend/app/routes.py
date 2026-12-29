"""API routes for the Evil Blunts backend."""

import logging

from fastapi import APIRouter, HTTPException, Path, Query, Request, Response

from app.database import get_db
from app.limiter import limiter
from app.models import HealthResponse, PersonDetail, PersonSummary
from app.query_params import StrictQueryRoute

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", route_class=StrictQueryRoute)

# Upper bound on rows returned by GET /api/people. Exceeding it logs a warning.
PEOPLE_CAP = 1000

# Cache-Control values. Public list data may be cached briefly; random picks never are.
PUBLIC_CACHE = "public, max-age=300"
NO_STORE = "no-store"

# Fields to exclude from list responses (keep it lean)
SUMMARY_PROJECTION = {
    "_id": 0,
    "name": 1,
    "slug": 1,
    "photo_url": 1,
    "has_photo": 1,
    "email_count": 1,
    "jmail_description": 1,
    "section_letter": 1,
}

DETAIL_PROJECTION = {
    "_id": 0,
    "name": 1,
    "slug": 1,
    "photo_url": 1,
    "has_photo": 1,
    "photo_credit": 1,
    "description": 1,
    "email_count": 1,
    "jmail_url": 1,
    "jmail_description": 1,
    "wikipedia_url": 1,
    "section_letter": 1,
}


@router.get("/health", response_model=HealthResponse)
async def health_check(response: Response):
    response.headers["Cache-Control"] = NO_STORE
    db = get_db()
    count = await db.people.count_documents({})
    return {"status": "ok", "people_count": count}


@router.get("/people", response_model=list[PersonSummary])
@limiter.limit("120/minute")
async def list_people(
    request: Request,
    response: Response,
    has_photo: bool | None = Query(
        None, description="Filter to people with photos only"
    ),
    letter: str | None = Query(
        None,
        max_length=1,
        pattern=r"^[A-Za-z]$",
        description="Filter by section letter (A-Z)",
    ),
):
    response.headers["Cache-Control"] = PUBLIC_CACHE
    db = get_db()
    query = {}
    if has_photo is not None:
        query["has_photo"] = has_photo
    if letter:
        query["section_letter"] = letter.upper()

    cursor = db.people.find(query, SUMMARY_PROJECTION).sort("name", 1)
    # Ask for one more than the cap so a full collection is detectable.
    results = await cursor.to_list(length=PEOPLE_CAP + 1)
    if len(results) > PEOPLE_CAP:
        logger.warning(
            "people list hit the %d cap; returning the first %d",
            PEOPLE_CAP,
            PEOPLE_CAP,
        )
        results = results[:PEOPLE_CAP]
    return results


@router.get("/people/random", response_model=list[PersonSummary])
@limiter.limit("120/minute")
async def random_people(
    request: Request,
    response: Response,
    count: int = Query(5, ge=1, le=20, description="Number of random people to return"),
):
    response.headers["Cache-Control"] = NO_STORE
    db = get_db()
    pipeline = [
        {"$sample": {"size": count}},
        {"$project": SUMMARY_PROJECTION},
    ]
    results = await db.people.aggregate(pipeline).to_list(length=count)
    return results


@router.get("/people/{slug}", response_model=PersonDetail)
@limiter.limit("120/minute")
async def get_person(
    request: Request,
    response: Response,
    slug: str = Path(..., max_length=80, pattern=r"^[a-z0-9\-]+$"),
):
    response.headers["Cache-Control"] = PUBLIC_CACHE
    db = get_db()
    person = await db.people.find_one({"slug": slug}, DETAIL_PROJECTION)
    if not person:
        raise HTTPException(status_code=404, detail=f"Person '{slug}' not found")
    return person
