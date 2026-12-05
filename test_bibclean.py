import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bibclean


FIXTURE = {
    "DOI": "10.1234/example.1",
    "type": "journal-article",
    "title": ["A study of <i>small</i> things"],
    "container-title": ["Journal of Small Things"],
    "issued": {"date-parts": [[2024, 3]]},
    "author": [
        {"family": "El-Saadony", "given": "Mohamed T."},
        {"family": "Saad", "given": "Ahmed M."},
    ],
    "volume": "12",
    "issue": "3",
    "page": "101-110",
    "publisher": "Example Press",
    "ISSN": ["1234-5678"],
}


class DoiTests(unittest.TestCase):
    def test_finds_dois_and_trims_punctuation(self):
        text = "See 10.1126/science.1225829. Also (10.1371/journal.pone.0000217) and doi:10.1016/j.ijbiomac.2024.129427"
        self.assertEqual(
            bibclean.find_dois(text),
            [
                "10.1126/science.1225829",
                "10.1371/journal.pone.0000217",
                "10.1016/j.ijbiomac.2024.129427",
            ],
        )

    def test_removes_duplicates_ignoring_case(self):
        text = "10.1126/science.1225829 10.1126/SCIENCE.1225829"
        self.assertEqual(bibclean.find_dois(text), ["10.1126/science.1225829"])


class EntryTests(unittest.TestCase):
    def setUp(self):
        self.used = set()
        self.entry = bibclean.build_entry("10.1234/example.1", FIXTURE, self.used)

    def test_citation_key_shape(self):
        self.assertIn("@article{elsaadony2024study,", self.entry)

    def test_title_keeps_braces_and_drops_markup(self):
        self.assertIn("title     = {{A study of small things}}", self.entry)

    def test_pages_use_en_dash(self):
        self.assertIn("pages     = {101--110}", self.entry)

    def test_doi_and_url_present(self):
        self.assertIn("doi       = {10.1234/example.1}", self.entry)
        self.assertIn("url       = {https://doi.org/10.1234/example.1}", self.entry)

    def test_duplicate_keys_get_a_suffix(self):
        second = bibclean.build_entry("10.1234/example.1", FIXTURE, self.used)
        self.assertIn("@article{elsaadony2024studya,", second)

    def test_latex_escapes_special_characters(self):
        self.assertEqual(bibclean.latex_escape("A & B 50% _x_"), r"A \& B 50\% \_x\_")


class BibFileTests(unittest.TestCase):
    def test_blocks_split_on_at_lines(self):
        text = "@article{a,\n  title = {One}\n}\n\n@book{b,\n  title = {Two}\n}\n"
        blocks = bibclean.bib_blocks(text)
        self.assertEqual(len(blocks), 2)
        self.assertTrue(blocks[0].startswith("@article{a"))
        self.assertTrue(blocks[1].startswith("@book{b"))


if __name__ == "__main__":
    unittest.main()
