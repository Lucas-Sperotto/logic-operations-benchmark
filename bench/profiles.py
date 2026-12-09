"""Perfis de compilação e execução: fonte única usada pelo build, pelo runner e pelos testes.

Um perfil é uma combinação linguagem + opções de compilação/execução. Os perfis
de medição NÃO usam sanitizers nem -Werror; verificações de qualidade ficam em
scripts/check_c_cpp.sh, separadas da medição (AGENTS.md).

Escolhas registradas para decisão do orientador (ver relatório de auditoria):
- sem -march=native (portabilidade entre máquinas; altera vetorização);
- sem LTO (mantém o núcleo opaco ao código de medição);
- Java compilado com --release 11 e executado com as opções padrão da JVM;
- Python executado pelo mesmo interpretador que roda o runner (CPython).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

C_SOURCES = ("src/c/bench.c", "src/c/kernels.c")
CPP_SOURCES = ("src/cpp/bench.cpp", "src/cpp/kernels.cpp")
JAVA_SOURCES = ("src/java/BubbleBench.java", "src/java/Kernels.java")
PYTHON_SOURCE = "src/python/bubble_bench.py"
RUST_SOURCE = "src/rust/bubble_bench.rs"

C_FLAGS = ("-std=c11", "-Wall", "-Wextra", "-Wpedantic")
CPP_FLAGS = ("-std=c++17", "-Wall", "-Wextra", "-Wpedantic")


@dataclass(frozen=True)
class Profile:
    name: str
    language: str
    toolchain: str             # c, cpp, java, python ou rust
    opt_flags: tuple = ()      # opções de otimização do compilador
    expect_optimized: bool | None = None  # conferido com --info (__OPTIMIZE__)
    experimental: bool = False


PROFILES = {
    "c-O0": Profile("c-O0", "C", "c", ("-O0",), False),
    "c-O3": Profile("c-O3", "C", "c", ("-O3",), True),
    "cpp-O0": Profile("cpp-O0", "C++", "cpp", ("-O0",), False),
    "cpp-O3": Profile("cpp-O3", "C++", "cpp", ("-O3",), True),
    "java": Profile("java", "Java", "java"),
    "python": Profile("python", "Python", "python"),
    "rust-O3": Profile("rust-O3", "Rust", "rust", ("-C", "opt-level=3"), True, experimental=True),
}
DEFAULT_PROFILES = ("c-O0", "c-O3", "cpp-O0", "cpp-O3", "java", "python")


@dataclass
class Tools:
    """Executáveis usados; podem ser trocados (ex.: --cc clang)."""
    cc: str = "gcc"
    cxx: str = "g++"
    javac: str = "javac"
    java: str = "java"
    rustc: str = "rustc"
    python: str = sys.executable


def required_tools(profile: Profile, tools: Tools) -> list[str]:
    return {
        "c": [tools.cc],
        "cpp": [tools.cxx],
        "java": [tools.javac, tools.java],
        "python": [tools.python],
        "rust": [tools.rustc],
    }[profile.toolchain]


def artifact(profile: Profile, build_root: Path) -> Path:
    """Caminho do executável (ou diretório de classes, no caso do Java)."""
    if profile.toolchain == "java":
        return build_root / "java"
    if profile.toolchain == "python":
        return ROOT / PYTHON_SOURCE
    return build_root / profile.name / "bubble_bench"


def build_commands(profile: Profile, build_root: Path, tools: Tools) -> list[list[str]]:
    """Comandos de compilação, executados a partir da raiz do repositório."""
    out = str(artifact(profile, build_root))
    if profile.toolchain == "c":
        return [[tools.cc, *C_FLAGS, *profile.opt_flags, "-o", out, *C_SOURCES]]
    if profile.toolchain == "cpp":
        return [[tools.cxx, *CPP_FLAGS, *profile.opt_flags, "-o", out, *CPP_SOURCES]]
    if profile.toolchain == "java":
        return [[tools.javac, "--release", "11", "-d", out, *JAVA_SOURCES]]
    if profile.toolchain == "rust":
        return [[tools.rustc, "--edition", "2021", *profile.opt_flags, "-o", out, RUST_SOURCE]]
    return []  # Python não é compilado


def run_prefix(profile: Profile, build_root: Path, tools: Tools) -> list[str]:
    """Início do comando de execução; o runner acrescenta --kernel, --input etc."""
    if profile.toolchain == "java":
        return [tools.java, "-cp", str(artifact(profile, build_root)), "BubbleBench"]
    if profile.toolchain == "python":
        return [tools.python, str(ROOT / PYTHON_SOURCE)]
    return [str(artifact(profile, build_root))]


def parse_profile_list(text: str) -> list[str]:
    """Aceita 'default', 'all' ou nomes separados por vírgula."""
    if text == "default":
        return list(DEFAULT_PROFILES)
    if text == "all":
        return list(PROFILES)
    names = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [n for n in names if n not in PROFILES]
    if not names or unknown:
        raise ValueError(f"perfis válidos: {', '.join(PROFILES)} (ou default/all)")
    return names
