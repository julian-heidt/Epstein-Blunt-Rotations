import asyncio
import unittest

from fastapi import APIRouter, FastAPI

from app.main import app
from app.query_params import StrictQueryRoute


def _call(asgi_app, path: str, query: str = ""):
    """Send one GET through an ASGI app and return (status, body bytes)."""
    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": query.encode(),
        "headers": [],
        "client": ("203.0.113.9", 1234),
        "server": ("test", 80),
        "scheme": "http",
        "http_version": "1.1",
    }
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(asgi_app(scope, receive, send))
    status = sent[0]["status"]
    body = b"".join(m.get("body", b"") for m in sent[1:])
    return status, body


def _strict_app():
    """A tiny app with one strict route that declares limit and page."""
    router = APIRouter(prefix="/api", route_class=StrictQueryRoute)

    @router.get("/items")
    async def items(limit: int = 1, page: int = 1):
        return {"limit": limit, "page": page}

    api = FastAPI()
    api.include_router(router)
    return api


class UndeclaredQueryTest(unittest.TestCase):
    def test_undeclared_param_rejected(self):
        """A parameter the route does not declare is a 422 with its name."""
        status, body = _call(_strict_app(), "/api/items", "limit=2&nope=1")
        self.assertEqual(status, 422)
        self.assertIn(b'"loc":["query","nope"]', body)

    def test_declared_params_pass(self):
        """Declared parameters reach the route handler."""
        status, body = _call(_strict_app(), "/api/items", "limit=2&page=3")
        self.assertEqual(status, 200)
        self.assertEqual(body, b'{"limit":2,"page":3}')

    def test_people_negative_limit_rejected(self):
        """?limit=-1 on the real people list is a 422, not the full list."""
        status, body = _call(app, "/api/people", "limit=-1")
        self.assertEqual(status, 422)
        self.assertIn(b'"loc":["query","limit"]', body)

    def test_random_bad_name_rejected(self):
        """?n=abc on the real random route is a 422, because the param is count."""
        status, body = _call(app, "/api/people/random", "n=abc")
        self.assertEqual(status, 422)
        self.assertIn(b'"loc":["query","n"]', body)

    def test_leaderboard_unknown_param_422(self):
        """?nope=1 on the real leaderboard route is a 422 naming nope."""
        status, body = _call(app, "/api/leaderboard", "nope=1")
        self.assertEqual(status, 422)
        self.assertIn(b'"loc":["query","nope"]', body)

    def test_rotation_unknown_param_422(self):
        """?x=1 on the real rotation detail route is a 422 naming x."""
        status, body = _call(app, "/api/rotations/abc123", "x=1")
        self.assertEqual(status, 422)
        self.assertIn(b'"loc":["query","x"]', body)


if __name__ == "__main__":
    unittest.main()
