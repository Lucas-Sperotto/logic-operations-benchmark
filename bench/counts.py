"""Contagens do modelo de operações (operacoes.md) e versões instrumentadas.

Tudo aqui descreve o CÓDIGO-FONTE dos núcleos, não instruções de máquina,
ciclos ou acessos físicos à memória. As versões instrumentadas existem para
verificar as fórmulas em vetores pequenos e NUNCA são cronometradas.

Uso didático:
    python3 -m bench.counts --n 100                 # tabela teórica (S livre)
    python3 -m bench.counts --input arquivo.txt     # S = inversões do arquivo
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter

INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1


def comparisons(n: int) -> int:
    """C(N) = N(N-1)/2: vale também para N = 0 e N = 1 (zero comparações)."""
    if n < 0:
        raise ValueError("N negativo")
    return n * (n - 1) // 2


def inversions(values) -> int:
    """Número de pares p < q com a[p] > a[q], em O(N log N) (merge sort).

    Para CLASSIC, é exatamente o número de trocas S. Chaves iguais não contam,
    porque a comparação é estrita (x > y).
    """
    def sort_count(seq):
        if len(seq) <= 1:
            return list(seq), 0
        middle = len(seq) // 2
        left, a = sort_count(seq[:middle])
        right, b = sort_count(seq[middle:])
        merged, count, i, j = [], a + b, 0, 0
        while i < len(left) and j < len(right):
            if right[j] < left[i]:  # right[j] é menor que todos os restantes da esquerda
                merged.append(right[j])
                count += len(left) - i
                j += 1
            else:
                merged.append(left[i])
                i += 1
        merged.extend(left[i:])
        merged.extend(right[j:])
        return merged, count
    return sort_count(list(values))[1]


def inversions_naive(values) -> int:
    """Definição direta, O(N^2); usada nos testes para conferir inversions()."""
    return sum(x > y for i, x in enumerate(values) for y in values[i + 1:])


def loop_counts(n: int) -> dict:
    """Controle dos laços triangulares, contado separadamente das chaves.

    Laço externo "for i = 0 .. N-2" e interno "for j = 0 .. N-i-2", escritos
    como testes i < N-1 e j < N-i-1 (inclui o teste final que encerra cada laço).
    """
    c = comparisons(n)
    return {
        "outer_tests": max(n, 1),
        "outer_increments": max(n - 1, 0),
        "inner_tests": c + n - 1 if n >= 1 else 0,
        "inner_increments": c,
    }


def model_counts(n: int, swaps: int | None) -> dict:
    """Tabela de operacoes.md por núcleo; swaps = S (inversões) ou None se desconhecido."""
    c = comparisons(n)
    classic = {
        "comparisons": c,
        "reads": 2 * c,
        "writes": None if swaps is None else 2 * swaps,
        "subtractions": 0,
        "additions": 0,
        "multiplications": 0,
        "bool_to_int": 0,
        "swaps": swaps,
        "index_plus_one": None if swaps is None else c + swaps,
    }
    fixed = {
        "comparisons": c,
        "reads": 2 * c,
        "writes": 2 * c,
        "subtractions": 2 * c,
        "additions": c,
        "multiplications": c,
        "bool_to_int": c,
        "swaps": swaps,
        "index_plus_one": 2 * c,
    }
    return {"CLASSIC": classic, "FIXED": fixed, "loops": loop_counts(n)}


def instrumented(kernel: str, values) -> tuple[list[int], Counter]:
    """Executa CLASSIC ou FIXED contando cada operação do pseudocódigo.

    "index_plus_one" conta cada avaliação de j + 1 escrita no fonte para
    acessar a[j+1]; compiladores costumam calcular uma vez só.
    """
    if kernel not in ("classic", "fixed"):
        raise ValueError("kernel deve ser 'classic' ou 'fixed'")
    a = list(values)
    n = len(a)
    k = Counter()
    i = 0
    while True:
        k["outer_tests"] += 1
        if not i < n - 1:
            break
        j = 0
        while True:
            k["inner_tests"] += 1
            if not j < n - i - 1:
                break
            x = a[j]
            y = a[j + 1]
            k["reads"] += 2
            k["index_plus_one"] += 1
            k["comparisons"] += 1
            if kernel == "classic":
                if x > y:
                    a[j] = y
                    a[j + 1] = x
                    k["writes"] += 2
                    k["index_plus_one"] += 1
                    k["swaps"] += 1
            else:
                b = int(x > y)
                k["bool_to_int"] += 1
                d = (y - x) * b
                k["subtractions"] += 1
                k["multiplications"] += 1
                a[j] = x + d
                k["additions"] += 1
                a[j + 1] = y - d
                k["subtractions"] += 1
                k["writes"] += 2
                k["index_plus_one"] += 1
                k["swaps"] += b  # troca efetiva de chaves distintas quando b == 1
            j += 1
            k["inner_increments"] += 1
        i += 1
        k["outer_increments"] += 1
    return a, k


def trace(kernel: str, values) -> list[tuple[int, ...]]:
    """Estados do vetor após cada comparador (para comparar CLASSIC e FIXED)."""
    a = list(values)
    n = len(a)
    states = []
    for i in range(n - 1):
        for j in range(n - i - 1):
            x, y = a[j], a[j + 1]
            if kernel == "classic":
                if x > y:
                    a[j], a[j + 1] = y, x
            else:
                d = (y - x) * int(x > y)
                a[j], a[j + 1] = x + d, y - d
            states.append(tuple(a))
    return states


def wrap32(value: int) -> int:
    """Reduz um inteiro ao intervalo de int32 com complemento de dois (como Java)."""
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value > INT32_MAX else value


def fixed_comparator_wrap32(x: int, y: int) -> tuple[int, int]:
    """Comparador FIXED com aritmética de 32 bits que "dá a volta" (Java, Rust release).

    Mesmo quando y - x estoura, x + d e y - d recuperam y e x módulo 2^32;
    por isso o resultado é (min, max) para quaisquer x, y em int32. Em C/C++
    o estouro com sinal é comportamento indefinido: lá o domínio é obrigatório.
    """
    b = 1 if x > y else 0
    d = wrap32(wrap32(y - x) * b)
    return wrap32(x + d), wrap32(y - d)


def max_symmetric_bound(bits: int = 32) -> int:
    """Maior L tal que, para x, y em [-L, L], y - x cabe em inteiro com sinal de `bits` bits."""
    return ((1 << (bits - 1)) - 1) // 2


def fixed_intermediate_range(low: int, high: int) -> tuple[int, int]:
    """Faixa de y - x (e de d) quando x, y pertencem a [low, high]."""
    return low - high, high - low


def _format_table(n: int, swaps: int | None) -> str:
    table = model_counts(n, swaps)
    labels = [
        ("comparisons", "Comparações entre chaves"),
        ("reads", "Leituras explícitas de elementos"),
        ("writes", "Escritas explícitas de elementos"),
        ("subtractions", "Subtrações sobre valores"),
        ("additions", "Adições sobre valores"),
        ("multiplications", "Multiplicações sobre valores"),
        ("bool_to_int", "Comparação materializada como 0/1"),
        ("swaps", "Trocas efetivas (S)"),
        ("index_plus_one", "Avaliações de j+1 no fonte"),
    ]
    fmt = lambda v: "?" if v is None else f"{v:,}".replace(",", ".")
    lines = [f"N = {n}; S = {fmt(swaps)}", "",
             "| Operação (modelo do fonte) | CLASSIC | FIXED |", "|---|---:|---:|"]
    for key, label in labels:
        lines.append(f"| {label} | {fmt(table['CLASSIC'][key])} | {fmt(table['FIXED'][key])} |")
    lines += ["", "| Controle dos laços (iguais nos dois núcleos) | Quantidade |", "|---|---:|"]
    for key, value in table["loops"].items():
        lines.append(f"| {key} | {fmt(value)} |")
    lines += ["", "Contagens do código-fonte: não são instruções, ciclos nem acessos físicos."]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--n", type=int, help="tamanho N (S fica indeterminado)")
    group.add_argument("--input", help="arquivo de vetor; S = inversões do arquivo")
    args = parser.parse_args(argv)
    if args.input:
        from .contract import read_vector
        try:
            values = read_vector(args.input)
        except (OSError, ValueError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 2
        print(_format_table(len(values), inversions(values)))
        return 0
    if args.n < 0:
        print("erro: N negativo", file=sys.stderr)
        return 2
    print(_format_table(args.n, None))
    return 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
