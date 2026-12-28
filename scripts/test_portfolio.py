from pathlib import Path
import shutil
import tempfile
import unittest

from portfolio import ROOT, read_counts, sync


HOME = "".join(
    f'<li class="count" data-value="{n}"><span class="label">{key}</span></li>'
    for key, n in [('수상', 12), ('특허', 2), ('프로젝트', 17), ('논문', 9)]
)
POST = '<a class="card" href="/posts/a/" data-slug="a"></a><article data-letter="a"></article>'


def papers(n):
    return "".join(f'<article data-paper="p{i}" data-year="2026"><h2>논문 {i}</h2>'
                   f'<p class="venue">Journal {i}, 2026</p></article>' for i in range(n))


def awards(n):
    return ('<details><summary>Honors &amp; Awards<span>12</span></summary>'
            + "".join(f'<div class="timeline-item"><span>2026</span><div>'
                      f'<h4>수상 {i}</h4></div></div>' for i in range(n)) + '</details>')


class PortfolioTests(unittest.TestCase):
    def test_label_order_and_unique_posts(self):
        self.assertEqual(read_counts(HOME, POST * 2), dict(
            publications=9, awards=12, projects=17, patents=2, posts=1))

    def test_missing_or_invalid_data_is_rejected(self):
        for home, posts in [(HOME, ""), (HOME, POST.replace('letter="a"', 'letter="b"')),
                            (HOME * 2, POST), (HOME.replace("논문", "other"), POST),
                            (HOME.replace('"17"', '"0"'), POST), (HOME.replace('"17"', '"bad"'), POST)]:
            with self.subTest(home=home, posts=posts), self.assertRaises(ValueError):
                read_counts(home, posts)

    def test_update_both_layouts_and_accessible_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'assets').mkdir()
            names = ['assets/research.svg', 'assets/research-mobile.svg', 'README.md']
            for name in names:
                shutil.copyfile(ROOT / name, root / name)
            counts = read_counts(HOME, POST)
            sync(root, counts, papers(9), awards(12))
            first = [(root / name).read_text() for name in names]
            for card in first[:2]:
                for key, value in counts.items():
                    self.assertRegex(card, f'data-metric="{key}"[^>]*>{value}</text>')
                self.assertIn('Patent filings</text>', card)
            self.assertIn('9 publications, 12 honors and awards, 17 projects, 2 patent filings and 1 post', first[2])
            sync(root, counts, papers(9), awards(12))
            self.assertEqual(first, [(root / name).read_text() for name in names])
            with self.assertRaises(ValueError):
                sync(root, dict(counts, patents=1), papers(8), awards(12))
            self.assertEqual(first, [(root / name).read_text() for name in names])
            (root / 'README.md').write_text('missing image')
            with self.assertRaises(ValueError):
                sync(root, dict(counts, patents=1), papers(9), awards(12))
            self.assertEqual(first[:2], [(root / name).read_text() for name in names[:2]])
