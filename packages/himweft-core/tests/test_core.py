import unittest
from himweft_core import assess_commitments, simulate_capacity


class CoreTests(unittest.TestCase):
    def test_shared_provider(self):
        result = assess_commitments({"a": 50, "b": 40}, [("x", "a", 40), ("y", "a", 40)])
        self.assertEqual(result["covered"], 50)
        self.assertEqual(result["shortfall"], 30)
        self.assertEqual(result["coverage_percent"], 62.5)
        self.assertEqual(result["independence_score"], 50)

    def test_independent_providers(self):
        result = assess_commitments({"a": 50, "b": 40}, [("x", "a", 40), ("y", "b", 40)])
        self.assertEqual(result["covered"], 80)
        self.assertEqual(result["independence_score"], 100)

    def test_duplicate_requests_do_not_inflate_arrangements(self):
        result = assess_commitments({"a": 20}, [("x", "a", 5), ("x", "a", 5)])
        self.assertEqual(result["independence_score"], 100)
        self.assertEqual(result["demand"], 10)

    def test_empty(self):
        self.assertEqual(assess_commitments({}, [])["coverage_percent"], 0)

    def test_invalid_inputs(self):
        for n in [-1, float("nan"), float("inf"), True, "12"]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                assess_commitments({"a": n}, [])
        with self.assertRaises(ValueError):
            assess_commitments({}, [("x", "a", 10)])
        with self.assertRaises(ValueError):
            simulate_capacity(80, 50, [1], [1.1])
        with self.assertRaises(ValueError):
            simulate_capacity(80, 50, [1], [])
        with self.assertRaises(ValueError):
            simulate_capacity(80, 50, [1], [1], operating_hours=0)

    def test_reference_scenario(self):
        baseline = simulate_capacity(80, 50, [1.10, 1.35, 1.20], [.95, .85, .90])
        improved = simulate_capacity(80, 80, [1.10, 1.35, 1.20], [.95, .85, .90])
        self.assertEqual(len(baseline["timeline"]), 72)
        self.assertAlmostEqual(baseline["covered"], 135)
        self.assertAlmostEqual(improved["covered"], 216)
        self.assertAlmostEqual(baseline["total_demand"], 292)
        for row in baseline["timeline"]:
            self.assertGreaterEqual(row["covered"], 0)
            self.assertLessEqual(row["covered"], row["demand"])

    def test_zero_and_custom_operating_window(self):
        result = simulate_capacity(0, 12, [1], [1], operating_start=0, operating_hours=24)
        self.assertEqual(result["coverage_percent"], 0)
        result = simulate_capacity(24, 12, [1], [1], operating_start=0, operating_hours=24)
        self.assertEqual(result["covered"], 12)
        self.assertEqual(result["shortfall"], 12)


if __name__ == "__main__":
    unittest.main()
