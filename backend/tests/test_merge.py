import unittest

from scraper.merge import merge_data


class AmbiguousJmailNameTest(unittest.TestCase):
    def test_ambiguous_name_skipped(self):
        """Two jmail contacts with one normalized name match nobody by name."""
        wiki = [{"name": "Jane Doe", "section_letter": "D", "description": "x" * 30}]
        jmail = [
            {"name": "Jane Doe", "slug": "jane-doe-1", "email_count": 3},
            {"name": "Jane  Doe", "slug": "jane-doe-2", "email_count": 9},
        ]
        merged = merge_data(wiki, jmail)
        self.assertIsNone(merged[0]["email_count"])

    def test_ambiguous_name_no_fuzzy_match(self):
        """A close name must not stand in for an ambiguous one."""
        wiki = [{"name": "Jane Doe", "section_letter": "D", "description": "x" * 30}]
        jmail = [
            {"name": "Jane Doe", "slug": "jane-doe-1", "email_count": 3},
            {"name": "Jane  Doe", "slug": "jane-doe-2", "email_count": 9},
            {"name": "Janet Doe", "slug": "janet-doe", "email_count": 500},
        ]
        merged = merge_data(wiki, jmail)
        self.assertIsNone(merged[0]["email_count"])

    def test_unique_name_still_matches(self):
        """A normalized name held by one contact still merges its email count."""
        wiki = [{"name": "Jane Doe", "section_letter": "D", "description": "x" * 30}]
        jmail = [{"name": "Jane Doe", "slug": "jane-doe-1", "email_count": 3}]
        merged = merge_data(wiki, jmail)
        self.assertEqual(merged[0]["email_count"], 3)


if __name__ == "__main__":
    unittest.main()
