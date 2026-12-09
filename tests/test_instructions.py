"""Testes do inspetor de assembly (bench/instructions.py).

Não fixam números de instruções: eles dependem do compilador e da versão.
Conferem apenas que o analisador encontra as funções nos dois estilos de
rótulo (gcc e clang) e que a compilação para assembly funciona.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from bench.instructions import KERNEL_FUNCTIONS, function_body, static_analysis, summarize_body

GCC_STYLE = """\
bubble_fixed:
\tendbr64
\tcmpl\t%edx, %ecx
\tcmovle\t%ecx, %r8d
\timull\t%eax, %edx
\tjne\t.L11
\tret
\t.size\tbubble_fixed, .-bubble_fixed
"""

CLANG_STYLE = """\
bubble_fixed:                           # @bubble_fixed
\t.cfi_startproc
# %bb.0:
\tcmpq\t$2, %rsi
\tjb\t.LBB1_5
\tcmovgl\t%ecx, %eax
\tretq
.Lfunc_end1:
\t.size\tbubble_fixed, .Lfunc_end1-bubble_fixed
"""


class InstructionParserTests(unittest.TestCase):
    def test_gcc_style(self):
        body = function_body(GCC_STYLE, "bubble_fixed")
        self.assertEqual(body, ["endbr64", "cmpl", "cmovle", "imull", "jne", "ret"])
        summary = summarize_body(body)
        self.assertEqual((summary["cmov"], summary["imul"], summary["conditional_jumps"]), (1, 1, 1))

    def test_clang_style(self):
        body = function_body(CLANG_STYLE, "bubble_fixed")
        self.assertEqual(body, ["cmpq", "jb", "cmovgl", "retq"])

    def test_missing_function(self):
        self.assertEqual(function_body(GCC_STYLE, "bubble_classic"), [])

    @unittest.skipIf(shutil.which("gcc") is None, "gcc ausente")
    def test_static_analysis_finds_both_kernels(self):
        with tempfile.TemporaryDirectory() as tmp:
            for opt in ("-O0", "-O3"):
                result = static_analysis("gcc", opt, Path(tmp))
                for name in KERNEL_FUNCTIONS:
                    self.assertGreater(result[name]["instructions"], 0, (opt, name))


if __name__ == "__main__":
    unittest.main()
