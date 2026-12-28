import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app import routes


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
            out = asyncio.run(routes.list_people.__wrapped__(None, None, None))
        self.assertEqual(len(out), routes.PEOPLE_CAP)
        cursor.to_list.assert_awaited_once_with(length=routes.PEOPLE_CAP + 1)


if __name__ == "__main__":
    unittest.main()
