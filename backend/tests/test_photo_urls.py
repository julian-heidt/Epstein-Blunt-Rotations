import unittest

from app.models import PersonDetail, PersonSnapshot, PersonSummary
from scraper.wikipedia import _fix_image_url

# https://www.mediawiki.org/wiki/Common_thumbnail_sizes
STANDARD_WIDTHS = (20, 40, 60, 120, 250, 330, 500, 960, 1280, 1920, 3840)

BASE = "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/A.jpg/"


class PhotoUrlWidthTest(unittest.TestCase):
    def assert_standard(self, url):
        width = int(url.split("/")[-1].split("px-")[0])
        self.assertIn(width, STANDARD_WIDTHS, url)

    def test_scraper_asks_for_a_standard_width(self):
        self.assert_standard(_fix_image_url(BASE + "250px-A.jpg"))

    def test_api_models_rewrite_stored_400px_urls(self):
        for model in (PersonSummary, PersonDetail, PersonSnapshot):
            with self.subTest(model=model.__name__):
                person = model(name="A", slug="a", photo_url=BASE + "400px-A.jpg")
                self.assert_standard(person.photo_url)

    def test_missing_and_unscaled_urls_are_unchanged(self):
        original = "https://upload.wikimedia.org/wikipedia/commons/a/ab/A.jpg"
        for url in (None, original):
            person = PersonSnapshot(name="A", slug="a", photo_url=url)
            self.assertEqual(person.photo_url, url)


if __name__ == "__main__":
    unittest.main()
