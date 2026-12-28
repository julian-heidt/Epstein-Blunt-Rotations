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


class FuzzyNameMatchTest(unittest.TestCase):
    def _count(self, wiki_name, jmail_names):
        wiki = [{"name": wiki_name, "section_letter": "D", "description": "x" * 30}]
        jmail = [
            {"name": n, "slug": f"c{i}", "email_count": 100 + i}
            for i, n in enumerate(jmail_names)
        ]
        return merge_data(wiki, jmail)[0]["email_count"]

    def test_near_first_name_not_matched(self):
        """Janet Doe must not give Jane Doe her email count."""
        self.assertIsNone(self._count("Jane Doe", ["Janet Doe"]))

    def test_near_surname_not_matched(self):
        """Smyth must not give Smith his email count."""
        self.assertIsNone(self._count("John Smith", ["John Smyth"]))

    def test_several_close_names_not_matched(self):
        """Two close contacts leave no way to tell which one is the person."""
        self.assertIsNone(
            self._count("Ana Maria Lopez", ["Ana Mara Lopez", "Ana Mar Lopez"])
        )

    def test_shared_close_name_not_matched(self):
        """A shared close name still counts toward uniqueness."""
        self.assertIsNone(
            self._count(
                "Ana Maria Lopez",
                ["Ana Mara Lopez", "Ana  Mara Lopez", "Ana Mar Lopez"],
            )
        )

    def test_one_close_name_still_matches(self):
        """A single contact with the same first and last word still merges."""
        self.assertEqual(self._count("Ana Maria Lopez", ["Ana Mara Lopez"]), 100)


if __name__ == "__main__":
    unittest.main()
