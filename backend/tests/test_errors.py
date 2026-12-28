import asyncio
import json
import unittest

from app.errors import validation_error_handler
from fastapi.exceptions import RequestValidationError


class ValidationErrorTest(unittest.TestCase):
    def test_rejected_input_not_echoed(self):
        """A 422 keeps the error location and message but drops the raw input."""
        exc = RequestValidationError(
            [
                {
                    "type": "string_pattern_mismatch",
                    "loc": ("path", "slug"),
                    "msg": "String should match pattern",
                    "input": "SECRET-INPUT-VALUE",
                    "ctx": {"pattern": "^[a-z0-9\\-]+$"},
                }
            ]
        )
        resp = asyncio.run(validation_error_handler(None, exc))
        text = resp.body.decode()
        self.assertEqual(resp.status_code, 422)
        self.assertNotIn("SECRET-INPUT-VALUE", text)
        detail = json.loads(text)["detail"]
        self.assertEqual(detail[0]["loc"], ["path", "slug"])
        self.assertEqual(detail[0]["msg"], "String should match pattern")


if __name__ == "__main__":
    unittest.main()
