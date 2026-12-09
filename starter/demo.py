"""Piloto didático limitado. Execute python3 -m starter.demo --help."""
import argparse
import csv
import random
import sys
from time import perf_counter_ns

from .kernels import classic, fixed

FIELDS = ("kernel", "n", "distribution", "seed", "repetition", "sort_ns", "comparisons", "expected_writes")


def make_input(n, distribution, seed):
    if distribution == "ascending":
        return list(range(1, n + 1))
    if distribution == "descending":
        return list(range(n, 0, -1))
    rng = random.Random(seed)
    if distribution == "random":
        return [rng.randint(-1000000, 1000000) for _ in range(n)]
    if distribution == "repeated":
        return [rng.randint(-8, 8) for _ in range(n)]
    raise ValueError("Distribuição desconhecida")


def run(n, distribution, seed, repetitions):
    if not 2 <= n <= 1000 or not 1 <= repetitions <= 10:
        raise ValueError("Limites didáticos: 2 <= N <= 1000, 1 <= repetições <= 10")
    original = make_input(n, distribution, seed)
    expected = sorted(original)
    comparisons = n * (n - 1) // 2
    inversions = sum(x > y for i, x in enumerate(original) for y in original[i + 1:])
    kernels = (("CLASSIC", classic, 2 * inversions), ("FIXED", fixed, 2 * comparisons))
    for _, kernel, _ in kernels:
        a = original.copy()
        kernel(a)
        if a != expected:
            raise RuntimeError("Falha de correção no aquecimento")
    for repetition in range(1, repetitions + 1):
        # Alterna a ordem em cada repetição para reduzir viés simples.
        for name, kernel, writes in (kernels if repetition % 2 else reversed(kernels)):
            a = original.copy()
            start = perf_counter_ns()
            kernel(a)
            elapsed = perf_counter_ns() - start
            if a != expected:
                raise RuntimeError("Falha de correção: " + name)
            yield dict(zip(FIELDS, (name, n, distribution, seed, repetition,
                                    elapsed, comparisons, writes)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=100, choices=range(2, 1001), metavar="2..1000")
    p.add_argument("--distribution", choices=("ascending", "descending", "random", "repeated"), default="descending")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--repetitions", type=int, default=3, choices=range(1, 11), metavar="1..10")
    args = p.parse_args()
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(run(args.n, args.distribution, args.seed, args.repetitions))


if __name__ == "__main__":
    main()
