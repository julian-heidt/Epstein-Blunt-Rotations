"""MongoDB connection via Motor (async driver)."""

from motor.motor_asyncio import AsyncIOMotorClient

from app.mongo_uri import build_mongo_uri as _build_mongo_uri
from app.mongo_uri import db_name as _db_name

MONGO_URI = _build_mongo_uri()

_client = None
_db = None


def get_db():
    global _client, _db
    if _db is None:
        _client = AsyncIOMotorClient(MONGO_URI)
        _db = _client[_db_name(MONGO_URI)]
    return _db


async def close_db():
    global _client, _db
    if _client:
        _client.close()
        _client = None
        _db = None
