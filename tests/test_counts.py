"""Verificação das fórmulas de operacoes.md e de propriedades dos núcleos.

Inclui: contagens exaustivas em vetores pequenos, equivalência passo a passo
entre CLASSIC e FIXED, princípio 0-1 das redes de comparadores e análise de
estouro de inteiros de 32 bits. Nada aqui mede tempo.
"""
import itertools
import unittest

from bench.counts import (INT32_MAX, INT32_MIN, comparisons, fixed_comparator_wrap32,
                          fixed_intermediate_range, instrumented, inversions, inversions_naive,
                          loop_counts, max_symmetric_bound, model_counts, trace)
from bench.prng import SplitMix64
from starter.kernels import classic, fixed


def small_vectors(max_len=6, alphabet=(-1, 0, 1)):
    for n in range(max_len + 1):
        yield from itertools.product(alphabet, repeat=n)


class FormulaTests(unittest.TestCase):
    def test_comparisons_examples_from_operacoes_md(self):
        expected = {0: 0, 1: 0, 2: 1, 100: 4_950, 1_000: 499_500,
                    10_000: 49_995_000, 1_000_000: 499_999_500_000}
        for n, c in expected.items():
            self.assertEqual(comparisons(n), c)
        # Tabela de exemplos: leituras/escritas FIXED = 2C; aritmética FIXED = 4C.
        self.assertEqual(model_counts(1_000_000, None)["FIXED"]["writes"], 999_999_000_000)
        fixed_ops = model_counts(10_000, None)["FIXED"]
        self.assertEqual(fixed_ops["subtractions"] + fixed_ops["additions"]
                         + fixed_ops["multiplications"], 199_980_000)
        # README: "quase 50 trilhões de comparações" para N = 10 milhões.
        self.assertEqual(comparisons(10_000_000), 49_999_995_000_000)

    def test_counts_need_64_bits(self):
        # N(N-1) estoura int32 a partir de N = 46_342; C(10^6) exige 64 bits.
        self.assertGreater(46_342 * 46_341, INT32_MAX)
        self.assertLessEqual(46_341 * 46_340, INT32_MAX)
        self.assertGreater(comparisons(1_000_000), INT32_MAX)
        self.assertLess(2 * comparisons(1_000_000), 2**63 - 1)

    def test_instrumented_counts_match_formulas_exhaustively(self):
        for values in small_vectors(6):
            s = inversions_naive(values)
            model = model_counts(len(values), s)
            for kernel in ("classic", "fixed"):
                result, counted = instrumented(kernel, values)
                self.assertEqual(result, sorted(values))
                expected = dict(model[kernel.upper()])
                expected.update(model["loops"])
                for key, value in expected.items():
                    self.assertEqual(counted[key], value, (kernel, values, key))

    def test_swaps_equal_inversions_on_random_vectors(self):
        rng = SplitMix64(123)
        for n in (2, 3, 10, 57, 200):
            values = [rng.randint(-8, 8) for _ in range(n)]
            _, counted = instrumented("classic", values)
            self.assertEqual(counted["swaps"], inversions(values))
            self.assertEqual(inversions(values), inversions_naive(values))

    def test_extreme_inversion_counts(self):
        n = 50
        self.assertEqual(inversions(list(range(n, 0, -1))), comparisons(n))  # S = C
        self.assertEqual(inversions(list(range(1, n + 1))), 0)              # S = 0
        self.assertEqual(inversions([5] * n), 0)                             # chaves iguais
        self.assertLess(inversions([2, 2, 1, 1]), comparisons(4))           # decrescente com repetidos

    def test_loop_counts_edge_cases(self):
        self.assertEqual(loop_counts(0), {"outer_tests": 1, "outer_increments": 0,
                                          "inner_tests": 0, "inner_increments": 0})
        self.assertEqual(loop_counts(1), {"outer_tests": 1, "outer_increments": 0,
                                          "inner_tests": 0, "inner_increments": 0})
        self.assertEqual(loop_counts(2), {"outer_tests": 2, "outer_increments": 1,
                                          "inner_tests": 2, "inner_increments": 1})


class EquivalenceTests(unittest.TestCase):
    def test_classic_and_fixed_identical_after_every_comparator(self):
        for values in small_vectors(6):
            self.assertEqual(trace("classic", values), trace("fixed", values))

    def test_zero_one_principle_up_to_14(self):
        # Princípio 0-1 (Knuth, TAOCP v.3, 5.3.4): uma rede de comparadores que
        # ordena todas as 2^N entradas binárias ordena qualquer entrada de
        # tamanho N. Com o teste do comparador FIXED abaixo, isso prova a
        # correção para N <= 14 com quaisquer chaves do domínio.
        for n in range(15):
            for bits in range(1 << n):
                values = [(bits >> k) & 1 for k in range(n)]
                a = values[:]
                fixed(a)
                self.assertEqual(a, sorted(values))

    def test_reference_kernels_match_instrumented(self):
        rng = SplitMix64(99)
        values = [rng.randint(-1_000_000, 1_000_000) for _ in range(120)]
        for kernel, reference in (("classic", classic), ("fixed", fixed)):
            a = values[:]
            reference(a)
            self.assertEqual(a, instrumented(kernel, values)[0])


class OverflowTests(unittest.TestCase):
    def test_domain_keeps_intermediates_in_int32(self):
        low, high = fixed_intermediate_range(-1_000_000, 1_000_000)
        self.assertEqual((low, high), (-2_000_000, 2_000_000))
        self.assertTrue(INT32_MIN <= low and high <= INT32_MAX)

    def test_maximal_safe_symmetric_domain(self):
        bound = max_symmetric_bound(32)
        self.assertEqual(bound, 2**30 - 1)
        low, high = fixed_intermediate_range(-bound, bound)
        self.assertTrue(INT32_MIN <= low and high <= INT32_MAX)
        low, high = fixed_intermediate_range(-(bound + 1), bound + 1)
        self.assertGreater(high, INT32_MAX)  # um passo além já estoura

    def test_wraparound_fixed_comparator_is_still_min_max(self):
        edges = [INT32_MIN, INT32_MIN + 1, -2**30, -1, 0, 1, 2**30, INT32_MAX - 1, INT32_MAX]
        for x, y in itertools.product(edges, repeat=2):
            self.assertEqual(fixed_comparator_wrap32(x, y), (min(x, y), max(x, y)))


if __name__ == "__main__":
    unittest.main()
