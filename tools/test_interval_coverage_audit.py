import unittest
from interval_coverage_audit import coverage

class CoverageTests(unittest.TestCase):
    def test_inclusive_bounds(self):
        self.assertEqual(coverage([(2,2,3),(3,2,3)])["coverage"],1)
    def test_missing(self):
        result=coverage([(None,1,2),(2,float("nan"),3)])
        self.assertEqual(result["missing"],2)
        self.assertIsNone(result["coverage"])
    def test_reversed(self):
        with self.assertRaises(ValueError):
            coverage([(2,3,1)])
    def test_empty(self):
        self.assertEqual(coverage([])["valid"],0)
        self.assertIsNone(coverage([])["mean_width"])

if __name__ == "__main__":
    unittest.main()
