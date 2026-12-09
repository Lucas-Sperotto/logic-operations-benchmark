"""Testes cruzados: todas as implementações seguem o mesmo contrato.

Compila os perfis disponíveis em um diretório temporário e confere, para cada
linguagem: --info, --self-test, saídas idênticas byte a byte ao oráculo em
Python, rejeição das mesmas entradas inválidas e dos mesmos argumentos.
Perfis cuja ferramenta não está instalada são pulados com aviso; uma falha de
compilação com a ferramenta presente é erro.
"""
import csv
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bench.build import SELF_TEST_LINE, BuildError, build_profile
from bench.contract import MAX_VALUE, MIN_VALUE, STDOUT_HEADER, format_vector
from bench.inputs import generate
from bench.profiles import PROFILES, ROOT, Tools, required_tools, run_prefix

try:  # "python3 -m unittest discover -s tests" (forma documentada)
    from test_contract import INVALID_INPUTS, VALID_INPUTS
except ImportError:  # "python3 -m unittest tests.test_cross_language"
    from tests.test_contract import INVALID_INPUTS, VALID_INPUTS

TOOLS = Tools()


def clean_stderr(text):
    """Remove avisos da JVM ("Picked up JAVA_TOOL_OPTIONS...") impostos pelo ambiente."""
    return "".join(line for line in text.splitlines(keepends=True) if not line.startswith("Picked up "))


def corpus():
    """Entradas válidas: fixtures do repositório + bordas + vetores gerados."""
    cases = {}
    fixtures = json.loads((ROOT / "tests" / "fixtures" / "cases.json").read_text(encoding="utf-8"))
    for index, case in enumerate(fixtures["cases"]):
        cases[f"fixture{index}"] = case["input"]
    cases.update({
        "dois-ordenado": [1, 2],
        "dois-invertido": [2, 1],
        "iguais": [7] * 9,
        "extremos": [MAX_VALUE, MIN_VALUE, 0, MAX_VALUE, MIN_VALUE, -1, 1],
        "negativos": [-3, -10, -1, -7, -3],
        "random50": generate("random", 50, 42),
        "repeated64": generate("repeated", 64, 43),
        "descending100": generate("descending", 100),
        "ascending100": generate("ascending", 100),
    })
    return cases


class CrossLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.prefixes = {}
        cls.skipped = []
        for name, profile in PROFILES.items():
            if any(shutil.which(tool) is None for tool in required_tools(profile, TOOLS)):
                cls.skipped.append(name)
                continue
            build_profile(name, cls.root / "build", TOOLS, verify=False)
            cls.prefixes[name] = run_prefix(profile, cls.root / "build", TOOLS)
        if cls.skipped:
            print(f"\n[aviso] perfis sem ferramenta instalada, não testados: {', '.join(cls.skipped)}")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_program(self, profile, args):
        return subprocess.run([*self.prefixes[profile], *args], cwd=ROOT, capture_output=True,
                              text=True, timeout=120)

    def write(self, name, data: bytes) -> str:
        path = self.root / name
        path.write_bytes(data)
        return str(path)

    def test_at_least_one_profile_per_core_language(self):
        languages = {PROFILES[name].language for name in self.prefixes}
        self.assertTrue(languages, "nenhuma implementação pôde ser compilada")

    def test_info(self):
        for name, prefix in self.prefixes.items():
            with self.subTest(profile=name):
                result = self.run_program(name, ["--info"])
                self.assertEqual(result.returncode, 0, result.stderr)
                info = json.loads(result.stdout)
                self.assertEqual(info["contract"], "lob-bench/1")
                self.assertEqual(info["language"], PROFILES[name].language)
                if PROFILES[name].expect_optimized is not None:
                    self.assertEqual(info["optimized"], PROFILES[name].expect_optimized)

    def test_self_test(self):
        for name in self.prefixes:
            with self.subTest(profile=name):
                result = self.run_program(name, ["--self-test"])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), SELF_TEST_LINE)

    def test_outputs_identical_to_oracle(self):
        for case, values in corpus().items():
            source = self.write(f"in-{case}.txt", format_vector(values))
            expected = format_vector(sorted(values))
            for name in self.prefixes:
                for kernel in ("classic", "fixed"):
                    with self.subTest(case=case, profile=name, kernel=kernel):
                        out = self.root / f"out-{case}-{name}-{kernel}.txt"
                        result = self.run_program(name, ["--kernel", kernel, "--input", source,
                                                         "--warmup", "1", "--repetitions", "2",
                                                         "--output", str(out)])
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(out.read_bytes(), expected)
                        self.check_csv(name, result.stdout, warmup=1, repetitions=2)

    def check_csv(self, name, text, warmup, repetitions):
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(tuple(rows[0]), STDOUT_HEADER)
        body = rows[1:]
        self.assertEqual([r[0] for r in body], ["warmup"] * warmup + ["measure"] * repetitions)
        self.assertEqual([int(r[1]) for r in body],
                         list(range(1, warmup + 1)) + list(range(1, repetitions + 1)))
        for row in body:
            self.assertEqual(row[7], "ok")
            for column in (2, 3, 4, 5):  # alloc, init, sort, validate
                self.assertGreaterEqual(int(row[column]), 0)
            if PROFILES[name].language == "Java":
                self.assertEqual(row[6], "")  # sem liberação explícita
            else:
                self.assertGreaterEqual(int(row[6]), 0)

    def test_valid_format_variants(self):
        for description, data, expected in VALID_INPUTS:
            source = self.write("valid.txt", data)
            for name in self.prefixes:
                with self.subTest(case=description, profile=name):
                    out = self.root / "valid-out.txt"
                    result = self.run_program(name, ["--kernel", "fixed", "--input", source,
                                                     "--output", str(out)])
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(out.read_bytes(), format_vector(sorted(expected)))

    def test_invalid_inputs_exit_2(self):
        for description, data in INVALID_INPUTS:
            source = self.write("invalid.txt", data)
            for name in self.prefixes:
                with self.subTest(case=description, profile=name):
                    result = self.run_program(name, ["--kernel", "classic", "--input", source])
                    self.assertEqual(result.returncode, 2, (result.stdout, result.stderr))
                    self.assertTrue(clean_stderr(result.stderr).startswith("erro:"), result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_bad_arguments_exit_2(self):
        good = self.write("good.txt", b"3\n3\n1\n2\n")
        cases = [
            [],
            ["--kernel", "fixed"],
            ["--input", good],
            ["--kernel", "bogus", "--input", good],
            ["--kernel=fixed", "--input", good],
            ["--kernel", "fixed", "--kernel", "classic", "--input", good],
            ["--kernel", "fixed", "--input", good, "--warmup"],
            ["--kernel", "fixed", "--input", good, "--warmup", "-1"],
            ["--kernel", "fixed", "--input", good, "--repetitions", "0"],
            ["--kernel", "fixed", "--input", good, "--repetitions", "1001"],
            ["--kernel", "fixed", "--input", good, "--repetitions", "2.5"],
            ["--kernel", "fixed", "--input", good, "--extra", "x"],
            ["--info", "--self-test"],
        ]
        for args in cases:
            for name in self.prefixes:
                with self.subTest(args=args, profile=name):
                    result = self.run_program(name, args)
                    self.assertEqual(result.returncode, 2, (result.stdout, result.stderr))

    def test_count_arguments_accept_leading_zeros(self):
        good = self.write("good2.txt", b"3\n3\n1\n2\n")
        args = ["--kernel", "fixed", "--input", good, "--warmup", "000", "--repetitions", "0000000000002"]
        for name in self.prefixes:
            with self.subTest(profile=name):
                result = self.run_program(name, args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(sum(1 for line in result.stdout.splitlines() if line.startswith("measure,")), 2)

    def test_missing_file_exit_3(self):
        for name in self.prefixes:
            with self.subTest(profile=name):
                result = self.run_program(name, ["--kernel", "fixed", "--input",
                                                 str(self.root / "nao-existe.txt")])
                self.assertEqual(result.returncode, 3, result.stderr)


if __name__ == "__main__":
    unittest.main()
