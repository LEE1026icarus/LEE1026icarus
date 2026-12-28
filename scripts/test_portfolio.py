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

    def test_update_both_layouts_and_accessible_text_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'assets').mkdir()
            names = ['assets/research.svg', 'assets/research-mobile.svg', 'README.md']
            for name in names:
                shutil.copyfile(ROOT / name, root / name)
            counts = read_counts(HOME, POST)
            sync(root, counts)
            first = [(root / name).read_text() for name in names]
            for card in first[:2]:
                for key, value in counts.items():
                    self.assertRegex(card, f'data-metric="{key}"[^>]*>{value}</text>')
                self.assertIn('Patent filings</text>', card)
            self.assertIn('9 publications, 12 honors and awards, 17 projects, 2 patent filings and 1 post', first[2])
            sync(root, counts)
            self.assertEqual(first, [(root / name).read_text() for name in names])
            (root / 'README.md').write_text('missing image')
            with self.assertRaises(ValueError):
                sync(root, dict(counts, patents=1))
            self.assertEqual(first[:2], [(root / name).read_text() for name in names[:2]])
