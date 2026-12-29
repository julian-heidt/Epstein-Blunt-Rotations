import unittest
from unittest.mock import MagicMock, patch

from scraper import run


class ReplacePeopleTest(unittest.TestCase):
    def test_duplicate_slugs_refused(self):
        """Duplicate slugs raise before the live collection is touched."""
        db = MagicMock()
        docs = [{"slug": "jane-doe"}, {"slug": "jane-doe"}]
        with self.assertRaises(ValueError):
            run.replace_people(db, docs)
        db.__getitem__.assert_not_called()
        db.people.drop.assert_not_called()

    def test_empty_input_refused(self):
        """An empty seed raises and leaves the live collection alone."""
        db = MagicMock()
        with self.assertRaises(ValueError):
            run.replace_people(db, [])
        db.__getitem__.assert_not_called()

    def test_renames_temp_over_live(self):
        """The live collection is replaced by a rename, never a drop."""
        db = MagicMock()
        tmp = db.__getitem__.return_value
        docs = [{"slug": "a"}, {"slug": "b"}]
        run.replace_people(db, docs)
        db.__getitem__.assert_any_call(run.PEOPLE_TMP)
        tmp.insert_many.assert_called_once_with(docs)
        tmp.rename.assert_called_once_with("people", dropTarget=True)
        db.people.drop.assert_not_called()


class SeedExitCodeTest(unittest.TestCase):
    def test_empty_scrape_exits_code_3(self):
        """An empty Wikipedia scrape on an empty database exits with code 3."""
        with (
            patch.object(run, "MongoClient") as client_cls,
            patch.object(run, "scrape_wikipedia", return_value=[]),
        ):
            people = client_cls.return_value.__getitem__.return_value.__getitem__
            people.return_value.count_documents.return_value = 0
            with self.assertRaises(SystemExit) as ctx:
                run.seed_database()
        self.assertEqual(ctx.exception.code, 3)
        self.assertEqual(ctx.exception.code, run.SCRAPE_FAILED_EXIT)


if __name__ == "__main__":
    unittest.main()
