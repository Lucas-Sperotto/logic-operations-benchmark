"""Testes do gerador SplitMix64 e da geração reproduzível de entradas."""
import hashlib
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from bench.contract import MAX_VALUE, MIN_VALUE, format_vector, read_vector
from bench.counts import inversions_naive
from bench.inputs import generate, generate_set, input_filename, verify_set
from bench.prng import SplitMix64

# Valores obtidos em 2026-12-09 com java.util.SplittableRandom(seed).nextLong()
# (OpenJDK 21.0.13.1), impressos como inteiros sem sinal. SplittableRandom
# implementa SplitMix64; a coincidência confere a implementação em Python.
JAVA_SPLITTABLE_RANDOM = {
    0: [16294208416658607535, 7960286522194355700, 487617019471545679,
        17909611376780542444, 1961750202426094747],
    42: [13679457532755275413, 2949826092126892291, 5139283748462763858,
         6349198060258255764, 701532786141963250],
    2026: [15824617304438902051, 8699989649721214301, 12310341597754734734,
           7097835237234771186, 14602530494585831241],
}

# SHA-256 da forma canônica de vetores gerados por lob-inputs/1. Se algum
# destes valores mudar, o gerador mudou: entradas antigas deixam de ser
# reproduzíveis e a versão do gerador precisa ser incrementada.
GOLDEN_SHA256 = {
    ("random", 10, 42): "8df2838ea055d519b963334954dd34e7e1ee3a572ef55a29b1b154095b4cee34",
    ("repeated", 10, 42): "05ef077bff13eb1d47bd34685fef09176530f20cbe0eaea20295af8e1154dd1c",
    ("ascending", 5, None): "8b612d789398d77cabbfaf3a1c9d3ba26a49e2bf052eb184268700a2e6b71877",
    ("descending", 5, None): "e9db368aa60809bc87f6d116c35b7b8fb0e57f5932217f1cd69b6d1663ceebbc",
    ("random", 1000, 43): "86bc0efad4a6b7118b48724a710e04ee7037ce613f14231b3e6f6567ae3b0d10",
}


class PrngTests(unittest.TestCase):
    def test_matches_java_splittable_random(self):
        for seed, expected in JAVA_SPLITTABLE_RANDOM.items():
            rng = SplitMix64(seed)
            self.assertEqual([rng.next_u64() for _ in expected], expected)

    def test_randint_bounds_and_rough_uniformity(self):
        rng = SplitMix64(7)
        counts = Counter(rng.randint(-8, 8) for _ in range(17_000))
        self.assertEqual(set(counts), set(range(-8, 9)))
        # 1000 esperados por valor; semente fixa, logo o teste é determinístico.
        self.assertTrue(all(850 < c < 1150 for c in counts.values()), counts)

    def test_shuffle_is_a_permutation_and_deterministic(self):
        a, b = list(range(20)), list(range(20))
        SplitMix64(1).shuffle(a)
        SplitMix64(1).shuffle(b)
        self.assertEqual(a, b)
        self.assertEqual(sorted(a), list(range(20)))
        self.assertNotEqual(a, list(range(20)))

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            SplitMix64(-1)
        with self.assertRaises(ValueError):
            SplitMix64(0).randint(1, 0)


class InputGenerationTests(unittest.TestCase):
    def test_golden_hashes(self):
        for (distribution, n, seed), digest in GOLDEN_SHA256.items():
            with self.subTest(distribution=distribution, n=n, seed=seed):
                data = format_vector(generate(distribution, n, seed))
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)

    def test_distributions(self):
        self.assertEqual(generate("ascending", 4), [1, 2, 3, 4])
        self.assertEqual(generate("descending", 4), [4, 3, 2, 1])
        self.assertEqual(generate("ascending", 0), [])
        random_values = generate("random", 5000, 42)
        self.assertTrue(all(MIN_VALUE <= v <= MAX_VALUE for v in random_values))
        repeated = generate("repeated", 5000, 42)
        self.assertEqual(set(repeated), set(range(-8, 9)))
        self.assertNotEqual(generate("random", 50, 42), generate("random", 50, 43))

    def test_seed_rules(self):
        with self.assertRaises(ValueError):
            generate("random", 10)
        with self.assertRaises(ValueError):
            generate("ascending", 10, 42)
        with self.assertRaises(ValueError):
            generate("gaussian", 10, 1)

    def test_generate_and_verify_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = generate_set(tmp, [0, 7], ["ascending", "random"], [42, 43])
            names = [e["file"] for e in manifest["files"]]
            self.assertEqual(names, ["ascending-n0.txt", "random-n0-s42.txt", "random-n0-s43.txt",
                                     "ascending-n7.txt", "random-n7-s42.txt", "random-n7-s43.txt"])
            self.assertEqual(verify_set(tmp), [])
            for entry in manifest["files"]:
                values = read_vector(Path(tmp) / entry["file"])
                self.assertEqual(entry["inversions"], inversions_naive(values))
            stored = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(stored, manifest)
            # Alterar um byte deve ser detectado pelo SHA-256.
            target = Path(tmp) / "random-n7-s42.txt"
            target.write_bytes(target.read_bytes().replace(b"\n", b" ", 1))
            self.assertTrue(any("SHA-256" in p for p in verify_set(tmp)))

    def test_filename(self):
        self.assertEqual(input_filename("random", 1000, 42), "random-n1000-s42.txt")
        self.assertEqual(input_filename("descending", 10, None), "descending-n10.txt")


if __name__ == "__main__":
    unittest.main()
