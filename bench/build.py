"""Compila os perfis e confere cada executável antes de qualquer medição.

Uso (na raiz do repositório):
    python3 -m bench.build                      # perfis padrão em build/
    python3 -m bench.build --profiles all       # inclui o experimental rust-O3
    python3 -m bench.build --profiles c-O3 --cc clang

Para cada perfil: compila, executa --info (confere se -O0/-O3 realmente
produziram binário sem/com otimização) e --self-test (15122 vetores por
kernel). Falhas interrompem o processo: não se mede código não verificado.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .profiles import (PROFILES, ROOT, Tools, artifact, build_commands, parse_profile_list,
                       required_tools, run_prefix)

SELF_TEST_LINE = "self-test ok: 15122 vetores por kernel"


class BuildError(RuntimeError):
    pass


def display_path(path: str | Path) -> str:
    """Caminho para registros: relativo ao repositório ou com ~ no lugar da home."""
    text = str(path)
    root = str(ROOT)
    if text == root:
        return "."
    if text.startswith(root + os.sep):
        return text[len(root) + 1:]
    home = os.path.expanduser("~")
    if home not in ("", "/") and text.startswith(home + os.sep):
        return "~" + text[len(home):]
    return text


def tree_sha256(path: Path) -> str:
    """SHA-256 de um arquivo ou do conjunto de arquivos de um diretório."""
    digest = hashlib.sha256()
    files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
    for file in files:
        if path.is_dir():
            digest.update(file.relative_to(path).as_posix().encode() + b"\0")
        digest.update(file.read_bytes())
    return digest.hexdigest()


def first_line(command: list[str]) -> str | None:
    """Primeira linha de '--version' (ou equivalente), ignorando avisos da JVM."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [l for l in (result.stdout + result.stderr).splitlines()
             if l.strip() and not l.startswith("Picked up ")]
    return lines[0].strip() if lines else None


def build_profile(name: str, build_root: Path, tools: Tools, verify: bool = True) -> dict:
    profile = PROFILES[name]
    missing = [t for t in required_tools(profile, tools) if shutil.which(t) is None]
    if missing:
        raise BuildError(f"{name}: ferramenta ausente: {', '.join(missing)}")
    target = artifact(profile, build_root)
    if profile.toolchain in ("c", "cpp", "rust"):
        target.parent.mkdir(parents=True, exist_ok=True)
    elif profile.toolchain == "java":
        if target.exists():
            shutil.rmtree(target)  # evita classes antigas misturadas
        target.mkdir(parents=True)
    env = dict(os.environ)
    if profile.toolchain == "rust":
        env["LOB_RUSTC_VERSION"] = first_line([tools.rustc, "--version"]) or "desconhecida"
    commands = build_commands(profile, build_root, tools)
    for command in commands:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, env=env, timeout=600)
        if result.returncode != 0:
            raise BuildError(f"{name}: compilação falhou ({' '.join(command)}):\n{result.stderr}")
    prefix = run_prefix(profile, build_root, tools)
    record = {
        "profile": name,
        "language": profile.language,
        "experimental": profile.experimental,
        "build_commands": [[display_path(part) for part in cmd] for cmd in commands],
        "run_prefix": [display_path(part) for part in prefix],
        "artifact": display_path(target),
        "artifact_sha256": tree_sha256(target),
    }
    if verify:
        info = subprocess.run([*prefix, "--info"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        if info.returncode != 0:
            raise BuildError(f"{name}: --info falhou: {info.stderr}")
        record["info"] = json.loads(info.stdout)
        if profile.expect_optimized is not None and record["info"].get("optimized") != profile.expect_optimized:
            raise BuildError(f"{name}: binário com otimização inesperada: {record['info'].get('optimized')}")
        test = subprocess.run([*prefix, "--self-test"], cwd=ROOT, capture_output=True, text=True, timeout=600)
        if test.returncode != 0 or test.stdout.strip() != SELF_TEST_LINE:
            raise BuildError(f"{name}: self-test falhou: {test.stdout}{test.stderr}")
        record["self_test"] = test.stdout.strip()
    return record


def build(names, build_root=ROOT / "build", tools: Tools | None = None, verify: bool = True) -> dict:
    tools = tools or Tools()
    build_root = Path(build_root).resolve()
    return {name: build_profile(name, build_root, tools, verify) for name in names}


def tool_versions(tools: Tools) -> dict:
    """Versões das ferramentas (primeira linha), sem caminhos absolutos."""
    return {
        "cc": first_line([tools.cc, "--version"]),
        "cxx": first_line([tools.cxx, "--version"]),
        "javac": first_line([tools.javac, "-version"]),
        "java": first_line([tools.java, "-version"]),
        "python": first_line([tools.python, "--version"]),
        "rustc": first_line([tools.rustc, "--version"]),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profiles", default="default", help="default, all ou lista separada por vírgula")
    parser.add_argument("--build-root", default=str(ROOT / "build"))
    parser.add_argument("--cc", default="gcc")
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args(argv)
    try:
        names = parse_profile_list(args.profiles)
        records = build(names, args.build_root, Tools(cc=args.cc, cxx=args.cxx))
    except (ValueError, BuildError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    for name, record in records.items():
        print(f"{name:8s} ok  {record['artifact']}  ({record['self_test']})")
    return 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
