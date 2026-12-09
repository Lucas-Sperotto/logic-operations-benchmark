import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from starter.kernels import classic, fixed
from starter.demo import make_input, run
from starter.summarize import summarize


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


ROOT = Path(__file__).resolve().parent.parent


class StarterCliTests(unittest.TestCase):
    """Correções de usabilidade do starter (auditoria de 2026-12-09)."""

    def run_module(self, *args, **kwargs):
        return subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True,
                              text=True, timeout=120, **kwargs)

    def test_demo_limit_message_is_short(self):
        # Antes: choices=range(2, 1001) imprimia ~7 mil caracteres listando os valores.
        for flag, value, expected in (("--n", "1", "entre 2 e 1000"),
                                      ("--repetitions", "11", "entre 1 e 10"),
                                      ("--n", "abc", "entre 2 e 1000")):
            with self.subTest(flag=flag, value=value):
                result = self.run_module("starter.demo", flag, value)
                self.assertEqual(result.returncode, 2)
                self.assertIn(expected, result.stderr)
                self.assertLess(len(result.stderr), 600)

    def test_demo_closed_pipe_without_traceback(self):
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        proc = subprocess.Popen([sys.executable, "-m", "starter.demo", "--n", "300", "--repetitions", "3"],
                                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        header = proc.stdout.readline()
        proc.stdout.close()  # simula "| head -1"
        stderr = proc.stderr.read().decode("utf-8", "replace")
        proc.stderr.close()
        proc.wait(timeout=120)
        self.assertTrue(header.startswith(b"kernel,"))
        self.assertNotIn("Traceback", stderr)

    def test_summarize_handles_missing_times_and_bad_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "demo.csv"
            good.write_text("kernel,n,distribution,seed,repetition,sort_ns,comparisons,expected_writes\n"
                            "FIXED,10,random,42,1,300,45,90\n"
                            "FIXED,10,random,42,2,,45,90\n"
                            "FIXED,10,random,42,3,100,45,90\n", encoding="utf-8")
            rows = summarize(good)
            self.assertEqual(rows, [(("FIXED", "10", "random", "42"), 2, 200.0, 100, 300, 1)])
            bad = Path(tmp) / "bad.csv"
            bad.write_text("a,b\n1,2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                summarize(bad)
            result = self.run_module("starter.summarize", str(bad))
            self.assertEqual(result.returncode, 2)
            self.assertTrue(result.stderr.startswith("erro:"))
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
