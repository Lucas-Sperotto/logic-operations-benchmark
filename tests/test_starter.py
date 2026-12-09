import itertools
import json
from pathlib import Path
import unittest

from starter.kernels import classic, fixed
from starter.demo import make_input, run


class KernelTests(unittest.TestCase):
    def test_fixtures(self):
        path = Path(__file__).parent / "fixtures" / "cases.json"
        for case in json.loads(path.read_text(encoding="utf-8"))["cases"]:
            a = case["input"]
            n = len(a)
            self.assertEqual(case["comparisons"], n * (n - 1) // 2)
            self.assertEqual(case["fixed_writes"], n * (n - 1))
            self.assertEqual(case["classic_swaps"], sum(x > y for i, x in enumerate(a) for y in a[i+1:]))
            for kernel in (classic, fixed):
                with self.subTest(case=a, kernel=kernel.__name__):
                    v = a.copy()
                    kernel(v)
                    self.assertEqual(v, case["expected"])

    def test_exhaustive_small(self):
        for n in range(8):
            for values in itertools.product((-1, 0, 1), repeat=n):
                for kernel in (classic, fixed):
                    a = list(values)
                    kernel(a)
                    self.assertEqual(a, sorted(values))

    def test_demo(self):
        for distribution in ("ascending", "descending", "random", "repeated"):
            self.assertEqual(make_input(8, distribution, 42), make_input(8, distribution, 42))
            rows = list(run(8, distribution, 42, 2))
            self.assertEqual(len(rows), 4)
            self.assertEqual({row["kernel"] for row in rows}, {"CLASSIC", "FIXED"})
            self.assertTrue(all(row["comparisons"] == 28 and row["sort_ns"] >= 0 for row in rows))
            self.assertTrue(all(row["expected_writes"] == 56 for row in rows if row["kernel"] == "FIXED"))

    def test_limits(self):
        for n, reps in ((1, 1), (1001, 1), (10, 0), (10, 11)):
            with self.assertRaises(ValueError):
                list(run(n, "descending", 42, reps))


if __name__ == "__main__":
    unittest.main()
