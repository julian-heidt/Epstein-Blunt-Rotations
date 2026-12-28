import unittest
from unittest.mock import patch

from scraper import photos


class BadEntryTest(unittest.TestCase):
    def test_bad_entity_skipped_others_kept(self):
        """A malformed entity loses only its own photo; the rest still resolve."""
        people = [
            {
                "name": "Bad Entry",
                "wikipedia_url": "https://en.wikipedia.org/wiki/Bad_Entry",
                "has_photo": False,
            },
            {
                "name": "Good Entry",
                "wikipedia_url": "https://en.wikipedia.org/wiki/Good_Entry",
                "has_photo": False,
            },
        ]
        articles = {
            "Bad Entry": ("Bad Entry", "Q1", None),
            "Good Entry": ("Good Entry", "Q2", None),
        }
        good = {
            "claims": {
                "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q5"}}}}],
                "P18": [{"mainsnak": {"datavalue": {"value": "Good.jpg"}}}],
            },
            "labels": {"en": {"value": "Good Entry"}},
        }
        bad = {"claims": {"P31": [{"mainsnak": {"datavalue": {}}}]}}
        entities = {"Q1": bad, "Q2": good}
        with (
            patch.object(photos, "_articles", return_value=articles),
            patch.object(photos, "_entities", return_value=entities),
            patch.object(
                photos, "commons_thumbs", return_value={"Good.jpg": "https://u/g.jpg"}
            ),
        ):
            photos.add_missing_photos(people)
        self.assertFalse(people[0]["has_photo"])
        self.assertTrue(people[1]["has_photo"])
        self.assertEqual(people[1]["photo_url"], "https://u/g.jpg")


if __name__ == "__main__":
    unittest.main()
