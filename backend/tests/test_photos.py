import unittest
from unittest.mock import MagicMock, patch

from bs4 import BeautifulSoup
from scraper import photos, run
from scraper.wikipedia import _article_url


def entity(label="Jane Doe", kind="Q5", image="Jane.jpg", aliases=()):
    def claim(value):
        return [{"mainsnak": {"datavalue": {"value": value}}, "rank": "normal"}]

    claims = {"P31": claim({"id": kind})}
    if image:
        claims["P18"] = claim(image)
    return {
        "claims": claims,
        "labels": {"en": {"value": label}},
        "aliases": {"en": [{"value": a} for a in aliases]},
    }


class ImageFileTest(unittest.TestCase):
    def test_uses_p18(self):
        self.assertEqual(
            photos.image_file("Jane Doe", "Jane Doe", entity(), "Lead.jpg"),
            "Jane.jpg",
        )

    def test_falls_back_to_lead_image(self):
        got = photos.image_file("Jane Doe", "Jane Doe", entity(image=None), "A_b.jpg")
        self.assertEqual(got, "A b.jpg")

    def test_rejects_redirect_to_other_person(self):
        got = photos.image_file("Jane Doe", "John Roe", entity(label="John Roe"))
        self.assertIsNone(got)

    def test_rejects_non_human(self):
        got = photos.image_file("Jane Doe", "Jane Doe", entity(kind="Q4830453"))
        self.assertIsNone(got)

    def test_matches_alias_without_accents(self):
        other = entity(label="Jane D.", aliases=["Jané Doe"])
        self.assertEqual(photos.image_file("Jane Doe", "J", other), "Jane.jpg")


class CommonsOnlyTest(unittest.TestCase):
    def test_drops_local_wikipedia_files(self):
        pages = [
            {
                "title": "File:A.jpg",
                "imageinfo": [{"url": "https://x/wikipedia/commons/a/A.jpg"}],
            },
            {
                "title": "File:B.jpg",
                "imageinfo": [{"url": "https://x/wikipedia/en/b/B.jpg"}],
            },
        ]
        with patch.object(photos, "_get", return_value={"query": {"pages": pages}}):
            self.assertEqual(list(photos.commons_thumbs(["A.jpg", "B.jpg"])), ["A.jpg"])


class UnusableFileTest(unittest.TestCase):
    def test_skips_disputed_license(self):
        info = {
            "url": "https://x/wikipedia/commons/a/A.jpg",
            "extmetadata": {"Categories": {"value": "Deletion requests May 2026"}},
        }
        pages = [{"title": "File:A.jpg", "imageinfo": [info]}]
        with patch.object(photos, "_get", return_value={"query": {"pages": pages}}):
            self.assertEqual(photos.commons_thumbs(["A.jpg"]), {})


class ArticleLinkTest(unittest.TestCase):
    def test_picks_the_persons_own_link(self):
        html = (
            '<p><a href="https://en.wikipedia.org/wiki/Bard_College">Bard</a> '
            '<a href="/wiki/Jane_Doe_(author)">Jane Doe</a></p>'
        )
        self.assertEqual(
            _article_url(BeautifulSoup(html, "lxml"), "Jane Doe"),
            "https://en.wikipedia.org/wiki/Jane_Doe_(author)",
        )

    def test_ignores_redlinks(self):
        html = '<p><a href="/w/index.php?title=Jane_Doe&redlink=1">Jane Doe</a></p>'
        self.assertIsNone(_article_url(BeautifulSoup(html, "lxml"), "Jane Doe"))


class BackfillTest(unittest.TestCase):
    def test_updates_person_and_saved_tables(self):
        db = MagicMock()
        db.people.find.return_value = [{"slug": "jane-doe", "has_photo": False}]
        scraped = [
            {
                "name": "Jane Doe",
                "photo_url": "u",
                "has_photo": True,
                "wikipedia_url": "w",
            }
        ]
        with patch.object(run, "scrape_wikipedia", return_value=scraped):
            run.backfill_photos(db)
        db.people.update_one.assert_called_once_with(
            {"slug": "jane-doe"},
            {"$set": {"wikipedia_url": "w", "photo_url": "u", "has_photo": True}},
        )
        db.rotations.update_many.assert_called_once()

    def test_read_failure_does_not_raise(self):
        db = MagicMock()
        db.people.find.side_effect = OSError("down")
        with patch.object(run, "scrape_wikipedia") as scrape:
            run.backfill_photos(db)
        scrape.assert_not_called()
        db.people.update_one.assert_not_called()

    def test_scrape_failure_changes_nothing(self):
        db = MagicMock()
        db.people.find.return_value = [{"slug": "jane-doe", "has_photo": False}]
        with patch.object(run, "scrape_wikipedia", side_effect=OSError("down")):
            run.backfill_photos(db)
        db.people.update_one.assert_not_called()


if __name__ == "__main__":
    unittest.main()
