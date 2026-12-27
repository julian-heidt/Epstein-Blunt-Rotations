import unittest
from unittest.mock import MagicMock, call, patch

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


class CreditTest(unittest.TestCase):
    URL = "https://x/wikipedia/commons/thumb/a/ab/A_%28b%29.jpg/330px-A.jpg?u=1"

    def test_file_name_from_urls(self):
        self.assertEqual(photos.file_from_url(self.URL), "A (b).jpg")
        original = "https://x/wikipedia/commons/a/ab/A.jpg"
        self.assertEqual(photos.file_from_url(original), "A.jpg")
        self.assertIsNone(photos.file_from_url("https://x/wikipedia/en/a/ab/A.jpg"))

    def test_credit_strips_html(self):
        artist = '<a href="//x">Jane</a> <span style="display: none;">Jane</span>'
        info = {
            "descriptionurl": "https://x/wiki/File:A",
            "extmetadata": {
                "Artist": {"value": artist},
                "LicenseShortName": {"value": "CC BY 4.0"},
            },
        }
        pages = [{"title": "File:A (b).jpg", "imageinfo": [info]}]
        people = [{"photo_url": self.URL}]
        with patch.object(photos, "_get", return_value={"query": {"pages": pages}}):
            photos.add_credits(people)
        self.assertEqual(
            people[0]["photo_credit"],
            {"author": "Jane", "license": "CC BY 4.0", "url": "https://x/wiki/File:A"},
        )

    def test_agency_notice_becomes_its_name(self):
        notice = (
            '<table><tr><td><span style="display:none">x</span>This image was '
            "released by the United States Department of Defense with the "
            '<a href="#">ID</a> 1. This tag does not indicate...</td></tr></table>'
        )
        self.assertEqual(
            photos._plain_text(notice), "United States Department of Defense"
        )

    def test_drops_a_held_photo(self):
        name = next(n for n in photos.UNUSABLE if n.startswith("Karyna"))
        url = "https://x/wikipedia/commons/a/ab/" + name.replace(" ", "_")
        people = [{"photo_url": url, "has_photo": True}]
        photos.add_credits(people)
        self.assertIsNone(people[0]["photo_url"])
        self.assertFalse(people[0]["has_photo"])

    def test_backfill_writes_the_credit(self):
        db = MagicMock()
        db.people.find.return_value = [{"slug": "jane-doe", "photo_url": "u"}]

        def credit(people):
            people[0]["photo_credit"] = {"author": "J"}

        with patch.object(run, "add_credits", side_effect=credit):
            run.backfill_credits(db)
        db.people.update_one.assert_called_once_with(
            {"slug": "jane-doe"}, {"$set": {"photo_credit": {"author": "J"}}}
        )


class HeldPhotoTest(unittest.TestCase):
    def test_clears_stored_copies(self):
        base = "https://x/wikipedia/commons/thumb/a/ab/"
        names = sorted(n.replace(" ", "_") for n in photos.UNUSABLE)
        no_credit, stale, saved = (
            f"{base}{names[0]}/330px-a.jpg",
            f"{base}{names[1]}/330px-b.jpg",
            f"{base}{names[0]}/400px-c.jpg",
        )
        fine = base + "Fine.jpg/330px-Fine.jpg"
        db = MagicMock()
        db.people.find.return_value = [
            {"slug": "no-credit", "photo_url": no_credit},
            {"slug": "stale", "photo_url": stale, "photo_credit": {"author": "J"}},
            {"slug": "fine", "photo_url": fine},
        ]
        db.rotations.distinct.return_value = [saved, fine, None]

        run.drop_held_photos(db)

        change = {
            "$set": {"photo_url": None, "has_photo": False},
            "$unset": {"photo_credit": ""},
        }
        self.assertEqual(
            db.people.update_one.call_args_list,
            [call({"slug": "no-credit"}, change), call({"slug": "stale"}, change)],
        )
        self.assertEqual(
            db.rotations.update_many.call_args_list,
            [
                call(
                    {"people.photo_url": url},
                    {"$set": {"people.$[p].photo_url": None}},
                    array_filters=[{"p.photo_url": url}],
                )
                for url in sorted([no_credit, stale, saved])
            ],
        )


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
