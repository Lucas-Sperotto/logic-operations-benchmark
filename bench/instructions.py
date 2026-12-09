"""Inspeção didática: do código-fonte às instruções de máquina (núcleos em C).

Uso (na raiz do repositório):
    python3 -m bench.instructions                   # assembly gerado: -O0 e -O3
    python3 -m bench.instructions --callgrind       # + instruções executadas (valgrind)
    python3 -m bench.instructions --cc clang --n 300

Parte estática: compila src/c/kernels.c com -S e conta, em cada função, as
instruções emitidas, desvios condicionais (jcc), movimentos condicionais
(cmov) e multiplicações (imul). Mostra, por exemplo, se o compilador manteve
o desvio do CLASSIC ou o trocou por cmov, e se manteve a multiplicação do FIXED.

Parte dinâmica (opcional): executa uma ordenação sob valgrind --tool=callgrind
coletando apenas dentro do núcleo e reporta "Ir" (instruções executadas).
São contagens de instruções da arquitetura no emulador do valgrind; NÃO são
ciclos nem tempo, e mudam com compilador, opções e arquitetura.
Resultados vão para build/inspect/ (fora do Git).
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .contract import write_vector
from .counts import comparisons
from .inputs import generate
from .profiles import C_FLAGS, C_SOURCES, ROOT

KERNEL_FUNCTIONS = ("bubble_classic", "bubble_fixed")
INSTRUCTION = re.compile(r"^\s+([a-z][a-z0-9.]*)\b")


def function_body(asm: str, name: str) -> list[str]:
    """Linhas de instrução entre o rótulo da função e a diretiva .size (sintaxe AT&T do GNU as)."""
    lines = asm.splitlines()
    # O clang escreve "bubble_fixed:   # @bubble_fixed"; o gcc, apenas "bubble_fixed:".
    labels = [i for i, line in enumerate(lines) if line.split("#")[0].strip() == f"{name}:"]
    if not labels:
        return []
    start = labels[0]
    body = []
    for line in lines[start + 1:]:
        if line.strip().startswith(".size") and name in line:
            break
        match = INSTRUCTION.match(line)
        if match and not match.group(1).startswith("."):
            body.append(match.group(1))
    return body


def summarize_body(mnemonics: list[str]) -> dict:
    return {
        "instructions": len(mnemonics),
        "conditional_jumps": sum(1 for m in mnemonics if m.startswith("j") and m != "jmp"),
        "cmov": sum(1 for m in mnemonics if m.startswith("cmov")),
        "imul": sum(1 for m in mnemonics if m.startswith("imul")),
        "setcc": sum(1 for m in mnemonics if m.startswith("set")),
        "vector_like": sum(1 for m in mnemonics if m.startswith(("pmin", "pmax", "vpmin", "vpmax", "movdq"))),
    }


def static_analysis(cc: str, opt: str, out_dir: Path) -> dict:
    asm_path = out_dir / f"kernels-{Path(cc).name}{opt}.s"
    subprocess.run([cc, *C_FLAGS, opt, "-S", "-fno-asynchronous-unwind-tables", "-o", str(asm_path),
                    "src/c/kernels.c"], cwd=ROOT, check=True, capture_output=True, text=True)
    asm = asm_path.read_text(encoding="utf-8")
    return {name: summarize_body(function_body(asm, name)) for name in KERNEL_FUNCTIONS}


def callgrind_ir(binary: Path, kernel: str, input_path: Path, work: Path) -> int | None:
    out_file = work / "callgrind.out"
    result = subprocess.run(
        ["valgrind", "--tool=callgrind", f"--toggle-collect=bubble_{kernel}",
         f"--callgrind-out-file={out_file}", str(binary), "--kernel", kernel,
         "--input", str(input_path), "--repetitions", "1"],
        capture_output=True, text=True, timeout=600)
    if result.returncode != 0 or not out_file.exists():
        return None
    for line in out_file.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith(("summary:", "totals:")):
            return int(line.split()[1])
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cc", default="gcc")
    parser.add_argument("--n", type=int, default=200, help="tamanho do vetor no callgrind (2..2000)")
    parser.add_argument("--callgrind", action="store_true")
    parser.add_argument("--out-dir", default=str(ROOT / "build" / "inspect"))
    args = parser.parse_args(argv)
    if shutil.which(args.cc) is None:
        print(f"erro: compilador {args.cc} não encontrado", file=sys.stderr)
        return 2
    if not 2 <= args.n <= 2000:
        print("erro: use 2 <= N <= 2000 (callgrind é lento)", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"# Assembly de src/c/kernels.c ({args.cc}); arquivos .s em {out_dir}")
    print("| opção | núcleo | instruções | jcc | cmov | imul | setcc |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for opt in ("-O0", "-O3"):
        for name, row in static_analysis(args.cc, opt, out_dir).items():
            print(f"| {opt} | {name} | {row['instructions']} | {row['conditional_jumps']} | "
                  f"{row['cmov']} | {row['imul']} | {row['setcc']} |")

    if not args.callgrind:
        return 0
    if shutil.which("valgrind") is None:
        print("\nvalgrind não encontrado: parte dinâmica pulada")
        return 0
    c = comparisons(args.n)
    print(f"\n# Instruções executadas no núcleo (valgrind/callgrind), N = {args.n}, C = {c}")
    print("| opção | núcleo | distribuição | Ir | Ir por comparação |")
    print("|---|---|---|---:|---:|")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        inputs = {}
        for distribution, seed in (("ascending", None), ("descending", None),
                                   ("random", 42), ("repeated", 42)):
            path = work / f"{distribution}.txt"
            write_vector(path, generate(distribution, args.n, seed))
            inputs[distribution] = path
        for opt in ("-O0", "-O3"):
            binary = work / f"bench{opt}"
            subprocess.run([args.cc, *C_FLAGS, opt, "-g", "-o", str(binary), *C_SOURCES],
                           cwd=ROOT, check=True, capture_output=True)
            for kernel in ("classic", "fixed"):
                for distribution, path in inputs.items():
                    ir = callgrind_ir(binary, kernel, path, work)
                    per = "?" if ir is None else f"{ir / c:.2f}"
                    print(f"| {opt} | {kernel} | {distribution} | {ir if ir is not None else '?'} | {per} |")
    print("\nIr = instruções executadas (contagem do valgrind), não ciclos nem tempo.")
    return 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
