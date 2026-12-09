"""Valida um diretório de execução out/<run_id>/ antes de qualquer análise.

Uso:
    python3 -m bench.validate out/<run_id>

Confere estrutura, cabeçalho exato do raw.csv (METODOLOGIA), tipos, status,
regra "sort_ns vazio quando não há tempo válido", contagens teóricas
(comparações e escritas esperadas), SHA-256 das entradas, completude das
repetições, coerência com aux.csv e com o manifesto. Código de saída 1 se
houver erros; avisos não reprovam.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

from .contract import sha256_file
from .counts import comparisons
from .inputs import DISTRIBUTIONS, SEEDED, input_filename, verify_set
from .profiles import PROFILES
from .runner import AUX_FIELDS, MANIFEST_SCHEMA, RAW_FIELDS, RUN_STATUSES

PERSONAL_PATH = re.compile(r"(/home/|/Users/|[A-Za-z]:\\\\Users\\\\)")


def _int(text: str) -> int | None:
    return int(text) if text.isdigit() else None


def validate_run(run_dir) -> tuple[list[str], list[str]]:
    run = Path(run_dir)
    errors, warnings = [], []
    for name in ("run_manifest.json", "system_info.json", "raw.csv", "aux.csv", "inputs/manifest.json"):
        if not (run / name).is_file():
            errors.append(f"arquivo ausente: {name}")
    if errors:
        return errors, warnings
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != MANIFEST_SCHEMA:
        errors.append(f"esquema de manifesto inesperado: {manifest.get('schema')}")
    run_id = manifest.get("run_id")
    if run_id != run.name:
        errors.append(f"run_id do manifesto ({run_id}) difere do nome da pasta ({run.name})")
    status = manifest.get("status")
    if status != "complete":
        warnings.append(f"execução com status '{status}': dados parciais")
    if manifest.get("git", {}).get("dirty"):
        warnings.append("código com alterações não commitadas durante a execução (git dirty)")
    if manifest.get("mode") == "pilot":
        warnings.append("execução de PILOTO: não usar como resultado comparativo definitivo")
    params = manifest.get("parameters", {})
    repetitions = params.get("repetitions")
    sessions = params.get("sessions")

    problems = verify_set(run / "inputs")
    errors.extend(f"entradas: {p}" for p in problems)
    inputs = json.loads((run / "inputs" / "manifest.json").read_text(encoding="utf-8"))
    entries = {(e["distribution"], e["n"], e["seed"]): e for e in inputs["files"]}

    with open(run / "raw.csv", newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != RAW_FIELDS:
            errors.append(f"cabeçalho do raw.csv difere do protocolo: {reader.fieldnames}")
            return errors, warnings
        rows = list(reader)
    if not rows:
        errors.append("raw.csv sem linhas")

    seen = Counter()
    groups: dict = {}
    ok_times = {}
    for number, row in enumerate(rows, start=2):
        where = f"raw.csv linha {number}"
        if row["run_id"] != run_id:
            errors.append(f"{where}: run_id diferente")
        session, n, rep = _int(row["session"]), _int(row["n"]), _int(row["repetition"])
        if session is None or (sessions and not 1 <= session <= sessions):
            errors.append(f"{where}: sessão inválida")
        profile = PROFILES.get(row["profile"])
        if profile is None or row["profile"] not in params.get("profiles", []):
            errors.append(f"{where}: perfil desconhecido {row['profile']}")
        elif row["language"] != profile.language:
            errors.append(f"{where}: linguagem {row['language']} não corresponde ao perfil")
        if row["kernel"] not in ("CLASSIC", "FIXED"):
            errors.append(f"{where}: kernel inválido")
        if n is None or n < 2:
            errors.append(f"{where}: N inválido para medição")
            continue
        distribution = row["distribution"]
        if distribution not in DISTRIBUTIONS:
            errors.append(f"{where}: distribuição inválida")
            continue
        seed = _int(row["seed"]) if row["seed"] else None
        if (distribution in SEEDED) != (seed is not None):
            errors.append(f"{where}: semente deve existir só para random/repeated")
        entry = entries.get((distribution, n, seed))
        if entry is None:
            errors.append(f"{where}: entrada sem registro no manifesto")
        else:
            if row["input_sha256"] != entry["sha256"]:
                errors.append(f"{where}: input_sha256 não confere")
            expected = (2 * entry["inversions"] if row["kernel"] == "CLASSIC" else n * (n - 1))
            if _int(row["expected_writes"]) != expected:
                errors.append(f"{where}: expected_writes deveria ser {expected}")
        if _int(row["comparisons"]) != comparisons(n):
            errors.append(f"{where}: comparisons deveria ser {comparisons(n)}")
        if rep is None or (repetitions and not 1 <= rep <= repetitions):
            errors.append(f"{where}: repetição inválida")
        if row["status"] not in RUN_STATUSES:
            errors.append(f"{where}: status inválido {row['status']}")
        elif row["status"] == "ok":
            value = _int(row["sort_ns"])
            if value is None:
                errors.append(f"{where}: status ok exige sort_ns inteiro")
            elif value == 0:
                warnings.append(f"{where}: sort_ns = 0 (resolução do relógio?)")
            else:
                ok_times[(row["session"], row["profile"], row["kernel"], row["n"], distribution,
                          row["seed"], row["repetition"])] = row["sort_ns"]
        elif row["sort_ns"] != "":
            errors.append(f"{where}: sort_ns deve ficar vazio quando status = {row['status']}")
        key = (row["session"], row["profile"], row["kernel"], row["n"], distribution, row["seed"])
        seen[key + (row["repetition"],)] += 1
        groups.setdefault(key, set()).add(rep)

    for key, count in seen.items():
        if count > 1:
            errors.append(f"repetição duplicada: {key}")
    if repetitions:
        for key, reps in groups.items():
            if reps != set(range(1, repetitions + 1)):
                errors.append(f"repetições incompletas em {key}: {sorted(r for r in reps if r)}")
    executed = len(groups)
    planned = sum(len(order) for order in manifest.get("order", {}).values())
    if status == "complete" and executed != planned:
        errors.append(f"execução completa, mas {executed} de {planned} configurações no raw.csv")

    counts = Counter(row["status"] for row in rows)
    if manifest.get("results") and any(manifest["results"].get(s, 0) != counts.get(s, 0)
                                       for s in RUN_STATUSES):
        errors.append(f"contagens do manifesto {manifest['results']} diferem do raw.csv {dict(counts)}")
    for state in ("timeout", "invalid", "error"):
        if counts.get(state):
            warnings.append(f"{counts[state]} repetição(ões) com status {state}")

    with open(run / "aux.csv", newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != AUX_FIELDS:
            errors.append("cabeçalho do aux.csv inesperado")
        else:
            for row in reader:
                if row["phase"] == "measure" and row["status"] == "ok":
                    key = (row["session"], row["profile"], row["kernel"], row["n"], row["distribution"],
                           row["seed"], row["repetition"])
                    if key in ok_times and ok_times[key] != row["sort_ns"]:
                        errors.append(f"aux.csv diverge do raw.csv em {key}")

    for path in [run / "run_manifest.json", run / "system_info.json", *sorted((run / "logs").glob("*.log"))]:
        if PERSONAL_PATH.search(path.read_text(encoding="utf-8", errors="replace")):
            warnings.append(f"possível caminho pessoal em {path.relative_to(run)}: revise antes de publicar")
            break
    for entry in inputs["files"]:
        path = run / "inputs" / entry["file"]
        if path.is_file() and sha256_file(path) != entry["sha256"]:
            errors.append(f"entrada alterada: {entry['file']}")
    if not any((run / "inputs" / input_filename(d, n, s)).is_file() for d, n, s in entries):
        errors.append("nenhum arquivo de entrada encontrado")
    return errors, warnings


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("uso: python3 -m bench.validate out/<run_id>", file=sys.stderr)
        return 2
    errors, warnings = validate_run(args[0])
    for message in warnings:
        print(f"aviso: {message}")
    for message in errors:
        print(f"erro: {message}", file=sys.stderr)
    print("validação: " + ("REPROVADA" if errors else "aprovada") +
          f" ({len(errors)} erro(s), {len(warnings)} aviso(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
