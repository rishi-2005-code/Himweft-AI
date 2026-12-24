"""Check unmet demand independently of rounding in grand totals."""
import unittest

from himweft_core import assess_commitments, simulate_capacity


class ShortfallTests(unittest.TestCase):
    def test_small_unserved_provider(self):
        report = assess_commitments(
            {"large": 1e16, "small": 0},
            [("a", "large", 1e16), ("b", "small", 1)],
        )
        self.assertEqual(report["shortfall"], 1)

    def test_small_unserved_day(self):
        report = simulate_capacity(1, 1e16, [1e16, 1], [1, 0], operating_hours=1)
        self.assertEqual(report["shortfall"], 1)

    def test_ordinary_partial_coverage(self):
        report = simulate_capacity(80, 50, [1.1, 1.35, 1.2], [.95, .85, .90])
        self.assertAlmostEqual(report["covered"], 135)
        self.assertAlmostEqual(report["shortfall"], 157)

    def test_no_requests(self):
        self.assertEqual(assess_commitments({}, [])["shortfall"], 0)
