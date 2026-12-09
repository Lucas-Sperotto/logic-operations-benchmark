"""Gerador pseudoaleatório SplitMix64, especificado aqui por completo.

Por que não usar random.Random? A documentação do Python garante a mesma
sequência apenas para random() com a mesma semente; funções como randint e
randrange podem mudar entre versões. A metodologia exige "não confiar em PRNGs
nativos distintos": por isso o algoritmo é implementado explicitamente, e os
arquivos gerados são identificados por SHA-256.

SplitMix64 foi descrito por Steele, Lea e Flood (OOPSLA 2014,
doi:10.1145/2660193.2660195). É o mesmo gerador usado por
java.util.SplittableRandom; os testes conferem a sequência com valores obtidos
dessa classe. Não é criptográfico, e não precisa ser.
"""
from __future__ import annotations

MASK64 = (1 << 64) - 1
GOLDEN_GAMMA = 0x9E3779B97F4A7C15


class SplitMix64:
    """Estado de 64 bits; cada chamada soma GOLDEN_GAMMA e embaralha o resultado."""

    def __init__(self, seed: int):
        if not 0 <= seed <= MASK64:
            raise ValueError("a semente deve estar em [0, 2^64 - 1]")
        self.state = seed

    def next_u64(self) -> int:
        """Próximo inteiro sem sinal de 64 bits."""
        self.state = (self.state + GOLDEN_GAMMA) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def randint(self, low: int, high: int) -> int:
        """Inteiro uniforme em [low, high] (inclusive), sem viés de módulo.

        Descarta sorteios acima do maior múltiplo de span que cabe em 2^64
        (método da rejeição); a probabilidade de descarte é menor que span/2^64.
        """
        if low > high:
            raise ValueError("intervalo vazio")
        span = high - low + 1
        if span > 1 << 64:
            raise ValueError("intervalo maior que 2^64")
        limit = (1 << 64) - ((1 << 64) % span)
        while True:
            x = self.next_u64()
            if x < limit:
                return low + x % span

    def shuffle(self, items: list) -> None:
        """Embaralhamento de Fisher-Yates in-place, determinístico pela semente."""
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
