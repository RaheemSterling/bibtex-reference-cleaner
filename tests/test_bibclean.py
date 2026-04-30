import unittest

from bibclean import clean_bibtex, parse_entry, split_entries


class BibCleanTests(unittest.TestCase):
    def test_split_entries_respects_nested_braces(self):
        text = """
        @article{a,
          title = {A {Nested} Title},
          year = {2024}
        }
        @book{b, title = "Second", year = {2023}}
        """
        self.assertEqual(len(split_entries(text)), 2)

    def test_parse_entry_normalizes_key_and_fields(self):
        entry = parse_entry("@article{ smith2024 , AUTHOR={ Jane Smith }, title={  Test   Title }}")
        self.assertEqual(entry.key, "smith2024")
        self.assertEqual(entry.fields["author"], "{Jane Smith}")
        self.assertEqual(entry.fields["title"], "{Test Title}")

    def test_clean_bibtex_orders_fields_and_entries(self):
        text = """
        @article{b, year={2023}, title={ B Title }, author={B Person}}
        @article{a, title={A Title}, year={2024}, author={A Person}}
        """
        cleaned = clean_bibtex(text)
        self.assertLess(cleaned.find("@article{a,"), cleaned.find("@article{b,"))
        self.assertIn("  author = {A Person},\n  title = {A Title},\n  year = {2024}", cleaned)

    def test_sort_by_year(self):
        text = """
        @article{new, year={2024}, title={New}}
        @article{old, year={2020}, title={Old}}
        """
        cleaned = clean_bibtex(text, sort_by="year")
        self.assertLess(cleaned.find("@article{old,"), cleaned.find("@article{new,"))


if __name__ == "__main__":
    unittest.main()
