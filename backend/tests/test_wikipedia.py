import unittest

from scraper.wikipedia import _image_url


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


if __name__ == "__main__":
    unittest.main()
