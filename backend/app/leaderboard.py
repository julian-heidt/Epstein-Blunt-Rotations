"""Leaderboard API routes — save rotations, vote, browse."""

import hashlib
import logging
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from pymongo.errors import DuplicateKeyError

from app.database import get_db
from app.limiter import limiter
from app.models import (
    LeaderboardResponse,
    RotationCreate,
    RotationDetail,
    RotationSummary,
    VoteRequest,
)
from app.query_params import StrictQueryRoute

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", route_class=StrictQueryRoute)

ROTATION_PROJECTION = {
    "_id": 0,
    "table_hash": 1,
    "people": 1,
    "seat_count": 1,
    "upvotes": 1,
    "downvotes": 1,
    "score": 1,
}


def _make_table_hash(slugs: list[str]) -> str:
    """Deterministic hash from sorted slugs — identical people sets = same hash."""
    canonical = "|".join(sorted(slugs))
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


async def _saved_row(db, table_hash: str, slugs: list[str]) -> dict | None:
    """The saved row for this table, or None.

    The hash is short, so a row can belong to a different set of people.
    Its stored slugs are compared, and a mismatch is an error, not a reuse.
    Rows saved before slugs were stored have no slugs and are reused as before.
    """
    row = await db.rotations.find_one(
        {"table_hash": table_hash}, {**ROTATION_PROJECTION, "slugs": 1}
    )
    if row is None:
        return None
    stored = row.pop("slugs", None)
    if stored is not None and stored != sorted(slugs):
        logger.error("table_hash collision on %s", table_hash)
        raise HTTPException(status_code=500, detail="Saved table hash collision")
    return row


@router.post("/rotations", response_model=RotationSummary)
@limiter.limit("10/minute")
async def save_rotation(request: Request, body: RotationCreate):
    """Save a rotation. If the same combination exists, return it."""
    if len(set(body.slugs)) != len(body.slugs):
        raise HTTPException(
            status_code=400, detail="Each person can only be seated once"
        )

    db = get_db()
    table_hash = _make_table_hash(body.slugs)

    # Check if already exists
    existing = await _saved_row(db, table_hash, body.slugs)
    if existing:
        return existing

    # Look up people snapshots from the people collection
    people_docs = await db.people.find(
        {"slug": {"$in": body.slugs}},
        {"_id": 0, "name": 1, "slug": 1, "photo_url": 1},
    ).to_list(length=20)

    if len(people_docs) != len(body.slugs):
        raise HTTPException(status_code=400, detail="Unknown person in rotation")

    doc = {
        "table_hash": table_hash,
        "slugs": sorted(body.slugs),
        "people": people_docs,
        "seat_count": len(body.slugs),
        "upvotes": 0,
        "downvotes": 0,
        "score": 0,
        "created_at": datetime.now(UTC),
    }

    try:
        await db.rotations.insert_one(doc)
    except DuplicateKeyError:
        # A concurrent request saved the same table first; return that row.
        existing = await _saved_row(db, table_hash, body.slugs)
        if existing:
            return existing
        raise

    return {
        "table_hash": table_hash,
        "people": people_docs,
        "seat_count": len(body.slugs),
        "upvotes": 0,
        "downvotes": 0,
        "score": 0,
    }


async def _undo_count(db, table_hash: str, inc_fields: dict) -> None:
    """Reverse a rotation count change after its vote failed to save.

    A failure here is logged, not raised, so the original error still reaches the caller.
    """
    undo = {k: -v for k, v in inc_fields.items()}
    try:
        await db.rotations.update_one({"table_hash": table_hash}, {"$inc": undo})
    except Exception:
        logger.exception("could not undo vote count on %s", table_hash)


@router.post("/rotations/{table_hash}/vote", response_model=RotationDetail)
@limiter.limit("5/minute")
async def vote_rotation(request: Request, table_hash: str, body: VoteRequest):
    """Upvote or downvote a rotation. One vote per voter_token per day."""
    if body.vote not in (1, -1):
        raise HTTPException(status_code=400, detail="vote must be 1 or -1")

    db = get_db()

    # Verify rotation exists
    rotation = await db.rotations.find_one({"table_hash": table_hash})
    if not rotation:
        raise HTTPException(status_code=404, detail="Rotation not found")

    # Check for existing vote (not yet expired)
    existing_vote = await db.votes.find_one(
        {
            "table_hash": table_hash,
            "voter_token": body.voter_token,
        }
    )

    if existing_vote:
        raise HTTPException(
            status_code=409,
            detail="You already voted on this table today. Come back tomorrow.",
        )

    # Count the vote first. If the vote insert then fails, the count is undone,
    # so a failed vote never leaves a count without a vote record.
    inc_fields = {"score": body.vote}
    if body.vote == 1:
        inc_fields["upvotes"] = 1
    else:
        inc_fields["downvotes"] = 1

    await db.rotations.update_one(
        {"table_hash": table_hash},
        {"$inc": inc_fields},
    )

    # Insert vote with 24h TTL
    vote_doc = {
        "table_hash": table_hash,
        "voter_token": body.voter_token,
        "vote": body.vote,
        "voted_at": datetime.now(UTC),
        "expires_at": datetime.now(UTC) + timedelta(hours=24),
    }
    try:
        await db.votes.insert_one(vote_doc)
    except DuplicateKeyError:
        # A concurrent request with the same voter_token got in first.
        await _undo_count(db, table_hash, inc_fields)
        raise HTTPException(
            status_code=409,
            detail="You already voted on this table today. Come back tomorrow.",
        )
    except Exception:
        await _undo_count(db, table_hash, inc_fields)
        raise

    # Return updated rotation with user's vote
    updated = await db.rotations.find_one(
        {"table_hash": table_hash}, ROTATION_PROJECTION
    )
    return {**updated, "user_vote": body.vote}


@router.get("/leaderboard", response_model=LeaderboardResponse)
@limiter.limit("120/minute")
async def get_leaderboard(
    request: Request,
    response: Response,
    sort_by: Literal["score", "upvotes", "downvotes", "newest"] = Query("score"),
    seat_count: int | None = Query(
        None, ge=3, le=7, description="Filter by seat count"
    ),
    page: int = Query(1, ge=1, le=10000),
    limit: int = Query(20, ge=1, le=100),
):
    """Paginated, filterable, sortable leaderboard."""
    # Votes change these numbers, so the list is never cached.
    response.headers["Cache-Control"] = "no-store"
    db = get_db()

    query = {}
    if seat_count is not None:
        query["seat_count"] = seat_count

    # Determine sort field
    sort_map = {
        "score": ("score", -1),
        "upvotes": ("upvotes", -1),
        "downvotes": ("downvotes", -1),
        "newest": ("created_at", -1),
    }
    sort_field, sort_dir = sort_map.get(sort_by, ("score", -1))

    total = await db.rotations.count_documents(query)
    skip = (page - 1) * limit

    cursor = (
        db.rotations.find(query, ROTATION_PROJECTION)
        .sort(sort_field, sort_dir)
        .skip(skip)
        .limit(limit)
    )
    items = await cursor.to_list(length=limit)

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
    }


@router.get("/rotations/{table_hash}", response_model=RotationDetail)
@limiter.limit("120/minute")
async def get_rotation(
    request: Request,
    response: Response,
    table_hash: str,
    x_voter_token: str | None = Header(
        None,
        alias="X-Voter-Token",
        max_length=100,
        pattern=r"^[0-9a-f\-]+$",
        description="Voter token to check vote status",
    ),
):
    """Get a single rotation with optional vote status."""
    # The vote status is per voter, so the response is never shared by a cache.
    response.headers["Cache-Control"] = "no-store"
    db = get_db()

    rotation = await db.rotations.find_one(
        {"table_hash": table_hash}, ROTATION_PROJECTION
    )
    if not rotation:
        raise HTTPException(status_code=404, detail="Rotation not found")

    user_vote = None
    if x_voter_token:
        vote_doc = await db.votes.find_one(
            {
                "table_hash": table_hash,
                "voter_token": x_voter_token,
            }
        )
        if vote_doc:
            user_vote = vote_doc["vote"]

    return {**rotation, "user_vote": user_vote}
