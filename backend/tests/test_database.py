import os
import unittest
from unittest.mock import patch

from app import database
from scraper import run


class DbNameTest(unittest.TestCase):
    def _name(self, fn, uri, env=None):
        """Call fn(uri) with MONGO_DB set to env, or unset when env is None."""
        with patch.dict(os.environ):
            os.environ.pop("MONGO_DB", None)
            if env is not None:
                os.environ["MONGO_DB"] = env
            return fn(uri)

    def test_mongo_db_env_wins(self):
        """MONGO_DB, when set, is the database name."""
        for fn in (database._db_name, run._db_name):
            self.assertEqual(
                self._name(fn, "mongodb://h:27017/other", env="from_env"), "from_env"
            )

    def test_uri_path_used_without_env(self):
        """Without MONGO_DB, the database is the path of the URI."""
        for fn in (database._db_name, run._db_name):
            self.assertEqual(
                self._name(fn, "mongodb://h:27017/mydb?authSource=admin"), "mydb"
            )

    def test_no_path_falls_back_to_default(self):
        """A URI with no database path must not yield the host as the name."""
        for fn in (database._db_name, run._db_name):
            self.assertEqual(
                self._name(fn, "mongodb://user:pw@h:27017/?authSource=admin"),
                "evil_blunts",
            )
            self.assertEqual(self._name(fn, "mongodb://h:27017"), "evil_blunts")


if __name__ == "__main__":
    unittest.main()
