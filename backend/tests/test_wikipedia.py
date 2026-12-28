import unittest
from unittest.mock import MagicMock, patch

from scraper.wikipedia import _image_url, _is_wide, scrape_wikipedia


class WidthTest(unittest.TestCase):
    def test_non_numeric_width_not_wide(self):
        """A bad width attribute skips the image, it does not raise."""
        self.assertFalse(_is_wide("abc"))
        self.assertFalse(_is_wide(None))
        self.assertFalse(_is_wide(""))

    def test_numeric_width_threshold(self):
        """Widths over 50 px count as wide; 50 and below do not."""
        self.assertTrue(_is_wide("120"))
        self.assertFalse(_is_wide("50"))


class ImageHostTest(unittest.TestCase):
    def test_wikimedia_upload_host_kept(self):
        """A protocol-relative Wikimedia upload URL becomes an HTTPS URL."""
        got = _image_url(
            "//upload.wikimedia.org/wikipedia/commons/thumb/a/ab/J.jpg/400px-J.jpg"
        )
        self.assertEqual(
            got,
            "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/J.jpg/330px-J.jpg",
        )

    def test_other_hosts_skipped(self):
        """An image from any other host, or a relative path, is not used."""
        self.assertIsNone(_image_url("https://example.org/photo.jpg"))
        self.assertIsNone(_image_url("//en.wikipedia.org/static/icon.png"))
        self.assertIsNone(_image_url("/wiki/static/logo.png"))
        self.assertIsNone(_image_url(""))


class SkipBadEntryTest(unittest.TestCase):
    def test_bad_entry_skipped_next_loads(self):
        """One entry that raises is skipped; the next entry still loads."""
        html = """
        <div class="mw-parser-output">
          <h2>A</h2>
          <h3>Bad Person</h3>
          <p>This paragraph is long enough to be a description at all.</p>
          <h3>Good Person</h3>
          <p>This paragraph is long enough to be a description at all.</p>
        </div>
        """
        resp = MagicMock(status_code=200, text=html)

        with (
            patch("scraper.wikipedia.requests.get", return_value=resp),
            patch(
                "scraper.wikipedia._article_url",
                side_effect=[ValueError("malformed entry"), None],
            ),
        ):
            people = scrape_wikipedia()
        self.assertEqual([p["name"] for p in people], ["Good Person"])


if __name__ == "__main__":
    unittest.main()
