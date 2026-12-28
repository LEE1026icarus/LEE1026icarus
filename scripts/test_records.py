import unittest
from records import START, END, update_records
from test_portfolio import papers, awards

BASE = f"Keep the header\n{START}\nOld records\n{END}\nKeep the footer"
COUNTS = {"publications": 2, "awards": 2}


class RecordTests(unittest.TestCase):
    def test_additions_corrections_removals_and_no_duplicates(self):
        first = update_records(BASE, COUNTS, papers(2), awards(2))
        new_paper = ('<article hidden data-paper="new" data-year="2027">'
                     '<h2>New &amp; original</h2><a href="https://doi.org/10.1234/test">DOI</a></article>')
        new_awards = awards(3).replace('수상 2', '새로운 상').replace('수상 0', '수정된 상')
        new = dict(publications=5, awards=3)
        updated = update_records(first, new, papers(4) + new_paper, new_awards)
        self.assertLess(updated.index('New &amp; original'), updated.index('논문 0'))
        self.assertIn('https://doi.org/10.1234/test', updated)
        self.assertIn('More publications (2)', updated)
        self.assertIn('새로운 상', updated)
        self.assertIn('수정된 상', updated)
        self.assertNotIn('수상 0', updated)
        self.assertEqual(updated, update_records(updated, new, papers(4) + new_paper, new_awards))
        self.assertEqual(first, update_records(updated, COUNTS, papers(2), awards(2)))
        self.assertTrue(first.startswith("Keep the header"))
        self.assertTrue(first.endswith("Keep the footer"))

    def test_only_awards_and_text_from_public_titles(self):
        other = awards(2).replace("Honors &amp; Awards", "Scholarships").replace("수상", "불포함")
        titles = awards(2).replace("수상 0", '<a href="https://example.org">수상 0<svg></svg></a>')
        pub = papers(2).replace("논문 0", '&lt;img src=x&gt;<a href="javascript:alert(1)">원문</a>')
        result = update_records(BASE, COUNTS, pub, other + titles + other)
        self.assertIn('&lt;img src=x&gt;원문', result)
        self.assertIn('수상 0', result)
        for forbidden in ['<img', 'javascript:', 'example.org', '불포함', '<svg']:
            self.assertNotIn(forbidden, result)

    def test_incomplete_input_and_bad_markers(self):
        for readme, pub, profile in [
            (BASE, papers(2), awards(1)), (BASE, papers(1) * 2, awards(2)),
            (BASE, papers(2), awards(2).replace('수상 0', '')),
            (BASE + START, papers(2), awards(2)), (END + START, papers(2), awards(2))
        ]:
            with self.subTest(readme=readme, pub=pub), self.assertRaises(ValueError):
                update_records(readme, COUNTS, pub, profile)
