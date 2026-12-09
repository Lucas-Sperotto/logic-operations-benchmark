"""Testes do contrato de entrada/saída em Python (bench/contract.py).

Os mesmos casos inválidos são reutilizados nos testes cruzados entre
linguagens (tests/test_cross_language.py), por isso ficam em INVALID_INPUTS.
"""
import tempfile
import unittest
from pathlib import Path

from bench.contract import (MAX_N, MAX_VALUE, MIN_VALUE, InputFormatError, format_vector,
                            parse_bytes, read_vector, sha256_file, write_vector)

# (descrição, conteúdo) — todos devem ser rejeitados por todas as implementações.
INVALID_INPUTS = [
    ("arquivo vazio", b""),
    ("somente espaços", b" \n\t "),
    ("N negativo", b"-1\n"),
    ("N com sinal +", b"+2\n1\n2\n"),
    ("N não numérico", b"dois\n1\n2\n"),
    ("N acima do máximo", b"1000001\n"),
    ("faltam valores", b"3\n1\n2\n"),
    ("valores excedentes", b"2\n1\n2\n3\n"),
    ("valor com sinal +", b"2\n+1\n2\n"),
    ("valor decimal", b"2\n1.0\n2\n"),
    ("notação científica", b"2\n1e3\n2\n"),
    ("hexadecimal", b"2\n0x10\n2\n"),
    ("hífen duplo", b"2\n--1\n2\n"),
    ("hífen sozinho", b"2\n-\n2\n"),
    ("sinal no fim", b"2\n5-\n2\n"),
    ("valor acima do domínio", b"1\n1000001\n"),
    ("valor abaixo do domínio", b"1\n-1000001\n"),
    ("número gigante", b"1\n" + b"9" * 40 + b"\n"),
    ("vírgula como separador", b"2\n1,2\n"),
    ("BOM UTF-8", b"\xef\xbb\xbf1\n5\n"),
    ("dígito não ASCII", "1\n١\n".encode("utf-8")),
    ("byte nulo", b"1\n5\x00\n"),
]

# (descrição, conteúdo, vetor esperado) — todos devem ser aceitos.
VALID_INPUTS = [
    ("N zero", b"0\n", []),
    ("N zero sem quebra final", b"0", []),
    ("um elemento", b"1\n7\n", [7]),
    ("espaços e tabulações", b"3 \t 3 -1\t2", [3, -1, 2]),
    ("CRLF do Windows", b"2\r\n5\r\n-5\r\n", [5, -5]),
    ("tab vertical e form feed", b"2\x0b1\x0c2", [1, 2]),
    ("zeros à esquerda", b"0003\n007\n-0005\n00\n", [7, -5, 0]),
    ("menos zero", b"1\n-0\n", [0]),
    ("muitos zeros à esquerda", b"1\n" + b"0" * 50 + b"5\n", [5]),
    ("extremos do domínio", b"2\n-1000000\n1000000\n", [MIN_VALUE, MAX_VALUE]),
]


class ContractTests(unittest.TestCase):
    def test_invalid_inputs_are_rejected(self):
        for description, data in INVALID_INPUTS:
            with self.subTest(description):
                with self.assertRaises(InputFormatError):
                    parse_bytes(data)

    def test_valid_inputs_are_accepted(self):
        for description, data, expected in VALID_INPUTS:
            with self.subTest(description):
                self.assertEqual(parse_bytes(data), expected)

    def test_canonical_format(self):
        self.assertEqual(format_vector([]), b"0\n")
        self.assertEqual(format_vector([3, -1, 0]), b"3\n3\n-1\n0\n")

    def test_roundtrip_and_hash(self):
        values = [MIN_VALUE, -1, 0, 1, MAX_VALUE, 5, 5]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v.txt"
            write_vector(path, values)
            self.assertEqual(read_vector(path), values)
            self.assertEqual(len(sha256_file(path)), 64)

    def test_writer_refuses_out_of_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(InputFormatError):
                write_vector(Path(tmp) / "v.txt", [MAX_VALUE + 1])

    def test_limits_are_the_documented_ones(self):
        self.assertEqual((MIN_VALUE, MAX_VALUE, MAX_N), (-1_000_000, 1_000_000, 1_000_000))


if __name__ == "__main__":
    unittest.main()
