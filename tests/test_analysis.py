"""Testes da análise descritiva com dados SINTÉTICOS (escritos à mão no teste).

Os números abaixo não são medições: servem apenas para conferir as fórmulas.
"""
import csv
import tempfile
import unittest
from pathlib import Path

from bench.analysis import SUMMARY_FIELDS, quantile, summarize, write_outputs


def row(profile, status, sort_ns, session="1", repetition="1", n="100"):
    return {"run_id": "sintetico", "session": session, "language": "?", "profile": profile,
            "kernel": "FIXED", "n": n, "distribution": "random", "seed": "42", "input_sha256": "x",
            "repetition": repetition, "sort_ns": sort_ns, "comparisons": str(int(n) * (int(n) - 1) // 2),
            "expected_writes": "0", "status": status}


class QuantileTests(unittest.TestCase):
    def test_type7_values(self):
        data = [1, 2, 3, 4]
        self.assertEqual(quantile(data, 0.5), 2.5)
        self.assertEqual(quantile(data, 0.25), 1.75)
        self.assertEqual(quantile(data, 0.75), 3.25)
        self.assertEqual(quantile([7], 0.25), 7)
        self.assertEqual(quantile([10, 20, 30, 40, 50], 0.5), 30)

    def test_matches_numpy_when_available(self):
        try:
            import numpy
        except ImportError:
            self.skipTest("numpy ausente (opcional)")
        data = sorted([3, 9, 1, 7, 7, 2, 10, 4])
        for q in (0.1, 0.25, 0.5, 0.75, 0.9):
            self.assertAlmostEqual(quantile(data, q), float(numpy.quantile(data, q)))

    def test_rejects_bad_arguments(self):
        with self.assertRaises(ValueError):
            quantile([], 0.5)
        with self.assertRaises(ValueError):
            quantile([1], 1.5)


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row("c-O3", "ok", "100", "1", "1"), row("c-O3", "ok", "200", "1", "2"),
            row("c-O3", "ok", "300", "2", "1"), row("c-O3", "ok", "400", "2", "2"),
            row("python", "ok", "1000", "1", "1"), row("python", "ok", "3000", "1", "2"),
            row("python", "timeout", "", "2", "1"), row("python", "invalid", "", "2", "2"),
        ]
        self.manifests = {"sintetico": {"machine_label": "m", "mode": "pilot", "status": "complete",
                                        "git": {"commit": "abc"}}}

    def test_statistics_and_ratios(self):
        summaries = {s["profile"]: s for s in summarize(self.rows, self.manifests, "c-O3", short_ns=1_000)}
        c = summaries["c-O3"]
        self.assertEqual((c["ok"], c["samples"], c["median_ns"]), (4, 4, 250.0))
        self.assertEqual((c["q1_ns"], c["q3_ns"], c["iqr_ns"]), (175.0, 325.0, 150.0))
        self.assertEqual((c["session_median_min_ns"], c["session_median_max_ns"]), (150.0, 350.0))
        self.assertAlmostEqual(c["ns_per_comparison"], 250 / 4950)
        self.assertAlmostEqual(c["comparisons_per_s"], 4950 / 250e-9)
        self.assertTrue(c["short_measurement"])
        p = summaries["python"]
        self.assertEqual((p["ok"], p["timeout"], p["invalid"], p["median_ns"]), (2, 1, 1, 2000.0))
        self.assertEqual(p["sessions_with_ok"], 1)
        self.assertAlmostEqual(p["ratio_to_baseline"], 2000 / 250)
        self.assertFalse(p["short_measurement"])

    def test_missing_baseline_and_no_valid_samples(self):
        rows = [row("python", "timeout", ""), row("java", "ok", "50")]
        summaries = {s["profile"]: s for s in summarize(rows, self.manifests, "c-O3")}
        self.assertNotIn("ratio_to_baseline", summaries["java"])
        self.assertNotIn("median_ns", summaries["python"])  # sem amostra válida: sem estatística

    def test_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            summaries = summarize(self.rows, self.manifests)
            write_outputs(summaries, self.manifests, Path(tmp), "c-O3", 100_000)
            with open(Path(tmp) / "summary.csv", newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(tuple(reader.fieldnames), SUMMARY_FIELDS)
                self.assertEqual(len(list(reader)), 2)
            self.assertIn("PILOTO", (Path(tmp) / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
