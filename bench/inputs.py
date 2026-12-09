"""Geração reproduzível dos vetores de entrada e do manifesto com SHA-256.

Uso (na raiz do repositório):
    python3 -m bench.inputs generate --out-dir out/entradas --sizes 100,300 \\
        --distributions ascending,descending,random,repeated --seeds 42,43,44
    python3 -m bench.inputs verify out/entradas

Os arquivos são gerados uma única vez e reutilizados, byte a byte, por todas
as linguagens; o SHA-256 registrado permite verificar que nada mudou.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contract import MAX_N, MAX_VALUE, MIN_VALUE, read_vector, sha256_file, write_vector
from .counts import inversions
from .prng import MASK64, SplitMix64

GENERATOR_VERSION = "lob-inputs/1"
MANIFEST_SCHEMA = "lob-inputs-manifest/1"
DISTRIBUTIONS = ("ascending", "descending", "random", "repeated")
SEEDED = frozenset({"random", "repeated"})
REPEATED_RANGE = (-8, 8)
DEFAULT_SEEDS = (42, 43, 44)


def generate(distribution: str, n: int, seed: int | None = None) -> list[int]:
    """Gera o vetor da distribuição pedida.

    ascending: 1..N; descending: N..1 (chaves distintas, sem semente);
    random: uniforme em [MIN_VALUE, MAX_VALUE]; repeated: uniforme em [-8, 8].
    """
    if not 0 <= n <= MAX_N:
        raise ValueError(f"N deve estar em [0, {MAX_N}]")
    if distribution not in DISTRIBUTIONS:
        raise ValueError(f"distribuição desconhecida: {distribution}")
    if distribution in SEEDED:
        if seed is None:
            raise ValueError(f"a distribuição {distribution} exige semente")
        rng = SplitMix64(seed)
        low, high = (MIN_VALUE, MAX_VALUE) if distribution == "random" else REPEATED_RANGE
        return [rng.randint(low, high) for _ in range(n)]
    if seed is not None:
        raise ValueError(f"a distribuição {distribution} é determinística: não use semente")
    if distribution == "ascending":
        return list(range(1, n + 1))
    return list(range(n, 0, -1))


def input_filename(distribution: str, n: int, seed: int | None) -> str:
    """Nome estável do arquivo: random-n1000-s42.txt, descending-n1000.txt."""
    suffix = f"-s{seed}" if seed is not None else ""
    return f"{distribution}-n{n}{suffix}.txt"


def plan_inputs(sizes, distributions, seeds):
    """Lista (distribuição, N, semente) sem repetição, em ordem estável."""
    items = []
    for n in sizes:
        for distribution in distributions:
            for seed in (seeds if distribution in SEEDED else (None,)):
                items.append((distribution, n, seed))
    return items


def generate_set(out_dir, sizes, distributions, seeds=DEFAULT_SEEDS) -> dict:
    """Gera os arquivos em out_dir e grava manifest.json; devolve o manifesto."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    entries = []
    for distribution, n, seed in plan_inputs(sizes, distributions, seeds):
        values = generate(distribution, n, seed)
        name = input_filename(distribution, n, seed)
        path = out / name
        write_vector(path, values)
        entries.append({
            "file": name,
            "distribution": distribution,
            "n": n,
            "seed": seed,
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
            "inversions": inversions(values),
        })
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "generator": GENERATOR_VERSION,
        "prng": "SplitMix64 (Steele, Lea e Flood, 2014) com rejeição para intervalos",
        "domain": [MIN_VALUE, MAX_VALUE],
        "repeated_range": list(REPEATED_RANGE),
        "files": entries,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
    return manifest


def verify_set(directory) -> list[str]:
    """Confere arquivos contra o manifesto: hash, conteúdo e regeneração."""
    problems = []
    base = Path(directory)
    try:
        manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"manifesto ilegível: {exc}"]
    if manifest.get("generator") != GENERATOR_VERSION:
        problems.append(f"gerador diferente: {manifest.get('generator')}")
    for entry in manifest.get("files", []):
        path = base / entry["file"]
        if not path.is_file():
            problems.append(f"arquivo ausente: {entry['file']}")
            continue
        if sha256_file(path) != entry["sha256"]:
            problems.append(f"SHA-256 diferente: {entry['file']}")
            continue
        try:
            values = read_vector(path)
        except ValueError as exc:
            problems.append(f"{entry['file']}: {exc}")
            continue
        if values != generate(entry["distribution"], entry["n"], entry["seed"]):
            problems.append(f"conteúdo não corresponde ao gerador: {entry['file']}")
        elif inversions(values) != entry.get("inversions"):
            problems.append(f"inversões divergentes: {entry['file']}")
    return problems


def _int_list(text: str, low: int, high: int, name: str) -> list[int]:
    try:
        values = [int(part) for part in text.split(",") if part.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError(f"{name}: use inteiros separados por vírgula") from None
    if not values or any(not low <= v <= high for v in values):
        raise argparse.ArgumentTypeError(f"{name}: valores devem estar em [{low}, {high}]")
    return values


def _name_list(text: str) -> list[str]:
    names = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [n for n in names if n not in DISTRIBUTIONS]
    if not names or unknown:
        raise argparse.ArgumentTypeError(f"distribuições válidas: {', '.join(DISTRIBUTIONS)}")
    return names


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="gera arquivos e manifest.json")
    gen.add_argument("--out-dir", required=True)
    gen.add_argument("--sizes", required=True, type=lambda t: _int_list(t, 0, MAX_N, "--sizes"))
    gen.add_argument("--distributions", default=",".join(DISTRIBUTIONS), type=_name_list)
    gen.add_argument("--seeds", default="42,43,44", type=lambda t: _int_list(t, 0, MASK64, "--seeds"))
    ver = sub.add_parser("verify", help="confere arquivos contra manifest.json")
    ver.add_argument("directory")
    args = parser.parse_args(argv)
    if args.command == "generate":
        manifest = generate_set(args.out_dir, args.sizes, args.distributions, args.seeds)
        print(f"{len(manifest['files'])} arquivos gerados em {args.out_dir}")
        return 0
    problems = verify_set(args.directory)
    for problem in problems:
        print(f"erro: {problem}", file=sys.stderr)
    if not problems:
        print("ok: arquivos conferem com o manifesto")
    return 1 if problems else 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
