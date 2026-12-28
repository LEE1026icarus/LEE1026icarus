import unittest
from datetime import date, timedelta
from xml.etree import ElementTree

from activity import Calendar, calendar_svg, metrics, snake_route, stats_svg


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.days = [(date(2025, 12, 28) + timedelta(days=i), 0, 0) for i in range(366)]

    def test_streaks(self):
        for i in (0, 4, 5, 6, 8, 364, 365):
            self.days[i] = (self.days[i][0], 1, 3)
        self.assertEqual(metrics(self.days), (21, 7, 3))
        self.assertIn('21 contributions', stats_svg(self.days))

    def test_all_active_days_visited_once(self):
        for spacing in [1, 3, 11, 367]:
            days = [(dt, 1, 2) if i % spacing == 0 else (dt, 0, 0)
                    for i, (dt, _, _) in enumerate(self.days)]
            route = snake_route(days)
            self.assertEqual(len(route), len(set(route)))
            for (x, y), (a, b) in zip(route, route[1:]):
                self.assertEqual(abs(x - a) + abs(y - b), 1)
            for i, (_, _, n) in enumerate(days):
                if n:
                    self.assertIn(divmod(i, 7), route)
            for svg in [calendar_svg(days), stats_svg(days)]:
                ElementTree.fromstring(svg)

    def test_tooltips_matched_by_id(self):
        c = Calendar()
        for i, (dt, _, _) in reversed(list(enumerate(self.days))):
            c.feed(f'<td id="d{i}" data-level="{int(i == 0)}" data-date="{dt}"></td>')
        with self.assertRaises(ValueError):
            c.days()
        for i in range(len(self.days)):
            label = '1 contribution' if i == 0 else 'No contributions'
            c.feed(f'<tool-tip for="d{i}">{label} on a date</tool-tip>')
        self.assertEqual(metrics(c.days()), (1, 1, 1))

    def test_missing_calendar_fails_closed(self):
        with self.assertRaises(ValueError):
            Calendar().days()
