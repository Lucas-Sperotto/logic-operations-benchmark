"""Contrato de entrada e saída (versão lob-bench/1).

Este módulo é a referência em Python das regras descritas em docs/CONTRATO.md.
As implementações em src/ (C, C++, Java, Python e Rust) reimplementam as mesmas
regras de forma independente; os testes cruzados verificam que todas aceitam e
rejeitam os mesmos arquivos e produzem saídas idênticas byte a byte.

Formato de um arquivo de vetor (ASCII):
    N
    v1
    v2
    ...
O primeiro token é N (0 <= N <= MAX_N, apenas dígitos). Seguem exatamente N
inteiros no domínio [MIN_VALUE, MAX_VALUE] ("-" opcional seguido de dígitos).
Separadores: espaço, \\t, \\n, \\r, \\v, \\f. Qualquer outro caractere invalida o
arquivo. A forma canônica (escrita pelos programas) usa um valor por linha.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

CONTRACT_VERSION = "lob-bench/1"
MIN_VALUE = -1_000_000
MAX_VALUE = 1_000_000
MAX_N = 1_000_000
KERNELS = ("classic", "fixed")

# Cabeçalho do CSV que cada implementação escreve na saída padrão.
STDOUT_HEADER = ("phase", "repetition", "alloc_ns", "init_ns", "sort_ns",
                 "validate_ns", "free_ns", "status")
PHASES = ("warmup", "measure")
ROW_STATUSES = ("ok", "invalid")

# Códigos de saída comuns a todas as linguagens.
EXIT_OK = 0             # execução concluída e todas as repetições válidas
EXIT_INVALID_RESULT = 1  # alguma repetição falhou na validação (ou self-test falhou)
EXIT_USAGE = 2          # argumentos ou arquivo de entrada inválidos
EXIT_IO = 3             # erro de E/S ou de recurso (arquivo ausente, memória)

_N_TOKEN = re.compile(rb"[0-9]+")
_VALUE_TOKEN = re.compile(rb"-?[0-9]+")


class InputFormatError(ValueError):
    """Arquivo de entrada fora do contrato (equivale ao código de saída 2)."""


def _token_value(token: bytes, allow_negative: bool) -> int | None:
    """Converte um token já validado pela expressão regular, sem estourar.

    Zeros à esquerda são aceitos ("007" == 7). Devolve None se o valor
    excede o domínio, sem converter números gigantes (o Python limita a
    conversão de textos muito longos para int).
    """
    negative = allow_negative and token.startswith(b"-")
    digits = (token[1:] if negative else token).lstrip(b"0") or b"0"
    if len(digits) > 7:  # 7 dígitos bastam para 1_000_000
        return None
    value = int(digits)
    return -value if negative else value


def parse_bytes(data: bytes) -> list[int]:
    """Valida e converte o conteúdo de um arquivo de vetor.

    Lança InputFormatError com mensagem em português quando o conteúdo viola
    o contrato. bytes.split() sem argumentos separa exatamente pelos seis
    caracteres de espaço ASCII do contrato.
    """
    tokens = data.split()
    if not tokens:
        raise InputFormatError("arquivo vazio: N ausente")
    first = tokens[0]
    if not _N_TOKEN.fullmatch(first):
        raise InputFormatError(f"N inválido: {first[:20]!r}")
    n = _token_value(first, allow_negative=False)
    if n is None or n > MAX_N:
        raise InputFormatError(f"N fora do intervalo [0, {MAX_N}]")
    found = len(tokens) - 1
    if found < n:
        raise InputFormatError(f"esperados {n} valores, encontrados {found}")
    if found > n:
        raise InputFormatError(f"valores excedentes: esperados {n}, encontrados {found}")
    values = []
    for position, token in enumerate(tokens[1:], start=1):
        if not _VALUE_TOKEN.fullmatch(token):
            raise InputFormatError(f"valor inválido na posição {position}: {token[:20]!r}")
        value = _token_value(token, allow_negative=True)
        if value is None or not MIN_VALUE <= value <= MAX_VALUE:
            raise InputFormatError(
                f"valor fora do intervalo [{MIN_VALUE}, {MAX_VALUE}] na posição {position}")
        values.append(value)
    return values


def read_vector(path: str | Path) -> list[int]:
    """Lê um arquivo de vetor aplicando todas as regras do contrato."""
    return parse_bytes(Path(path).read_bytes())


def format_vector(values: list[int]) -> bytes:
    """Forma canônica: N na primeira linha e um valor por linha, com '\\n' final."""
    lines = [str(len(values))]
    lines.extend(str(v) for v in values)
    return ("\n".join(lines) + "\n").encode("ascii")


def write_vector(path: str | Path, values: list[int]) -> None:
    """Grava o vetor na forma canônica após conferir o domínio."""
    if len(values) > MAX_N:
        raise InputFormatError(f"N acima de {MAX_N}")
    for position, value in enumerate(values, start=1):
        if not MIN_VALUE <= value <= MAX_VALUE:
            raise InputFormatError(f"valor fora do domínio na posição {position}")
    Path(path).write_bytes(format_vector(values))


def sha256_file(path: str | Path) -> str:
    """SHA-256 hexadecimal do arquivo, lido em blocos (serve para arquivos grandes)."""
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
