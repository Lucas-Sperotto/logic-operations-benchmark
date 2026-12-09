"""Núcleos de referência; entrada de inteiros em [-1000000, 1000000].

Os chamadores validam a entrada fora da medição. Sem contadores ou I/O.
"""
def classic(a):
    """Ordena in-place; compara todos os pares da sequência triangular."""
    for i in range(len(a) - 1):
        for j in range(len(a) - i - 1):
            x, y = a[j], a[j + 1]
            if x > y:
                a[j] = y
                a[j + 1] = x


def fixed(a):
    """Ordena in-place; duas escritas e quatro operações aritméticas por par."""
    for i in range(len(a) - 1):
        for j in range(len(a) - i - 1):
            x, y = a[j], a[j + 1]
            b = int(x > y)
            d = (y - x) * b
            a[j] = x + d
            a[j + 1] = y - d
