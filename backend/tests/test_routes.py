import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app import routes
from fastapi import Response


class PeopleCapTest(unittest.TestCase):
    def test_people_cap_logs_warning(self):
        """A list over PEOPLE_CAP is cut to the cap and a warning is logged."""
        db = MagicMock()
        rows = [{"name": str(i)} for i in range(routes.PEOPLE_CAP + 1)]
        cursor = db.people.find.return_value.sort.return_value
        cursor.to_list = AsyncMock(return_value=rows)
        with (
            patch.object(routes, "get_db", return_value=db),
            self.assertLogs("app.routes", level="WARNING"),
        ):
            out = asyncio.run(
                routes.list_people.__wrapped__(None, Response(), None, None)
            )
        self.assertEqual(len(out), routes.PEOPLE_CAP)
        cursor.to_list.assert_awaited_once_with(length=routes.PEOPLE_CAP + 1)


class CacheControlTest(unittest.TestCase):
    def _db(self):
        db = MagicMock()
        db.people.find.return_value.sort.return_value.to_list = AsyncMock(
            return_value=[]
        )
        db.people.aggregate.return_value.to_list = AsyncMock(return_value=[])
        db.people.count_documents = AsyncMock(return_value=0)
        return db

    def test_people_list_is_cacheable(self):
        """GET /api/people is public for five minutes."""
        response = Response()
        with patch.object(routes, "get_db", return_value=self._db()):
            asyncio.run(routes.list_people.__wrapped__(None, response, None, None))
        self.assertEqual(response.headers["cache-control"], "public, max-age=300")

    def test_random_people_not_stored(self):
        """GET /api/people/random is never stored by a cache."""
        response = Response()
        with patch.object(routes, "get_db", return_value=self._db()):
            asyncio.run(routes.random_people.__wrapped__(None, response, 5))
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_health_not_cached(self):
        """GET /api/health is never cached, so a monitor sees live state."""
        response = Response()
        with patch.object(routes, "get_db", return_value=self._db()):
            asyncio.run(routes.health_check(response))
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_person_detail_cacheable(self):
        """GET /api/people/{slug} is public for five minutes."""
        response = Response()
        db = MagicMock()
        db.people.find_one = AsyncMock(return_value={"slug": "a", "name": "A"})
        with patch.object(routes, "get_db", return_value=db):
            asyncio.run(routes.get_person.__wrapped__(None, response, "a"))
        self.assertEqual(response.headers["cache-control"], "public, max-age=300")


if __name__ == "__main__":
    unittest.main()
