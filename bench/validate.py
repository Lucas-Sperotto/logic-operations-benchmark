"""Valida um diretório de execução out/<run_id>/ antes de qualquer análise.

Uso:
    python3 -m bench.validate out/<run_id>

Erros (reprovam):
- estrutura: arquivos obrigatórios, esquema do manifesto, run_id igual ao nome da pasta;
- plano: a ordem registrada no manifesto precisa ser exatamente a que os
  parâmetros e a semente de ordem produzem (mesmas sessões, configurações e
  posições); cada configuração executada precisa estar planejada, ter um log
  com a posição planejada e, em execução completa, todas as planejadas precisam
  existir; execução interrompida só é aceita como prefixo do plano;
- raw.csv: cabeçalho exato do protocolo, tipos, status, regra "sort_ns vazio
  sem tempo válido", parâmetros (N, núcleo, distribuição, semente), contagens
  teóricas, repetições exatamente 1..R, sem duplicatas;
- entradas: conjunto de arquivos igual ao planejado, SHA-256 e conteúdo
  regenerado iguais ao manifesto, input_sha256 de cada linha conferido;
- aux.csv: linhas só de configurações executadas, aquecimentos 1..W quando o
  processo terminou, medidas iguais ao raw.csv (status e sort_ns);
- manifesto: contagens por status e de repetições acima do orçamento.
Avisos (não reprovam): piloto, git dirty, execução parcial, timeouts/falhas,
repetições acima do orçamento por repetição, sort_ns = 0, possível caminho pessoal.

Valide com a mesma versão do código que produziu a execução (o commit está no
manifesto): a ordem das sessões depende do algoritmo de embaralhamento.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .contract import sha256_file
from .counts import comparisons
from .inputs import DISTRIBUTIONS, SEEDED, input_filename, plan_inputs, verify_set
from .profiles import PROFILES
from .runner import (AUX_FIELDS, MANIFEST_SCHEMA, RAW_FIELDS, RUN_STATUSES, Config, build_configs,
                     session_order)

PERSONAL_PATH = re.compile(r"(/home/|/Users/|[A-Za-z]:\\\\Users\\\\)")
ASCII_INT = re.compile(r"[0-9]+")
LOG_NAME = re.compile(r"s([0-9]+)-([0-9]{4,})-(.+)\.log")
MAX_LISTED = 20  # evita relatórios gigantes quando muita coisa está errada


def _int(text) -> int | None:
    if not isinstance(text, str) or not ASCII_INT.fullmatch(text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def expected_order(params: dict) -> dict[str, list[str]] | None:
    """Ordem que o runner gera para estes parâmetros (mesmo algoritmo e semente)."""
    try:
        configs = build_configs(params["profiles"], params["kernels"], params["distributions"],
                                params["sizes"], params["seeds"])
        return {str(s): [c.label for c in session_order(configs, s, params["order_seed"], params["order"])]
                for s in range(1, params["sessions"] + 1)}
    except (KeyError, TypeError, ValueError):
        return None


def over_budget_count(rows: list[dict], rep_budget_s) -> int:
    """Repetições válidas cujo sort_ns passou do orçamento por repetição (em segundos)."""
    if not isinstance(rep_budget_s, int):
        return 0
    limit = rep_budget_s * 1_000_000_000
    return sum(1 for r in rows if r.get("status") == "ok" and (_int(r.get("sort_ns")) or 0) > limit)


def validate_run(run_dir) -> tuple[list[str], list[str]]:
    run = Path(run_dir)
    errors, warnings = [], []
    for name in ("run_manifest.json", "system_info.json", "raw.csv", "aux.csv", "inputs/manifest.json"):
        if not (run / name).is_file():
            errors.append(f"arquivo ausente: {name}")
    if not (run / "logs").is_dir():
        errors.append("diretório ausente: logs/")
    if errors:
        return errors, warnings
    try:
        manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
        inputs = json.loads((run / "inputs" / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"manifesto ilegível: {exc}"], warnings
    if not isinstance(manifest, dict) or not isinstance(inputs, dict):
        return ["manifesto deve ser um objeto JSON"], warnings
    if manifest.get("schema") != MANIFEST_SCHEMA:
        errors.append(f"esquema de manifesto inesperado: {manifest.get('schema')}")
    run_id = manifest.get("run_id")
    if run_id != run.name:
        errors.append(f"run_id do manifesto ({run_id}) difere do nome da pasta ({run.name})")
    status = manifest.get("status")
    if status not in ("complete", "interrupted", "failed"):
        errors.append(f"status do manifesto inválido ou execução não finalizada: {status}")
    elif status != "complete":
        warnings.append(f"execução com status '{status}': dados parciais")
    if (manifest.get("git") or {}).get("dirty"):
        warnings.append("código com alterações não commitadas durante a execução (git dirty)")
    if manifest.get("mode") == "pilot":
        warnings.append("execução de PILOTO: não usar como resultado comparativo definitivo")

    # ------------------------------------------------------------------ plano
    params = manifest.get("parameters") or {}
    if not isinstance(params, dict):
        return errors + ["parâmetros do manifesto inválidos"], warnings
    repetitions, sessions, warmup = params.get("repetitions"), params.get("sessions"), params.get("warmup")
    order = manifest.get("order")
    if (type(repetitions) is not int or not 1 <= repetitions <= 100
            or type(sessions) is not int or not 1 <= sessions <= 20
            or type(warmup) is not int or not 0 <= warmup <= 100):
        return errors + ["repetitions, sessions ou warmup fora dos limites do runner"], warnings
    expected = expected_order(params)
    if expected is None:
        errors.append("parâmetros do manifesto incompletos: não é possível reconstruir o plano")
        return errors, warnings
    if order != expected:
        errors.append("a ordem registrada no manifesto não é a gerada pelos parâmetros e pela semente "
                      "(manifesto alterado ou código de outra versão)")
        return errors, warnings
    position = {(session, label): index for session, labels in order.items()
                for index, label in enumerate(labels, start=1)}
    flat = [(session, label) for session in sorted(order, key=int) for label in order[session]]
    if status == "complete":
        missing_profiles = [p for p in params["profiles"] if p not in (manifest.get("profiles") or {})]
        if missing_profiles:
            errors.append(f"perfis sem registro de build no manifesto: {missing_profiles}")

    # -------------------------------------------------------------- entradas
    errors.extend(f"entradas: {p}" for p in verify_set(run / "inputs"))
    entries = {(e["distribution"], e["n"], e["seed"]): e for e in inputs.get("files", [])}
    planned_inputs = {input_filename(d, n, s)
                      for d, n, s in plan_inputs(params["sizes"], params["distributions"], params["seeds"])}
    listed_inputs = {e["file"] for e in inputs.get("files", [])}
    if planned_inputs != listed_inputs:
        errors.append(f"entradas diferentes do plano: faltam {sorted(planned_inputs - listed_inputs)}, "
                      f"sobram {sorted(listed_inputs - planned_inputs)}")
    for entry in inputs.get("files", []):
        path = run / "inputs" / entry["file"]
        if not path.is_file():
            errors.append(f"arquivo de entrada ausente: {entry['file']}")
        elif sha256_file(path) != entry["sha256"]:
            errors.append(f"entrada alterada: {entry['file']}")

    # --------------------------------------------------------------- raw.csv
    with open(run / "raw.csv", newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != RAW_FIELDS:
            errors.append(f"cabeçalho do raw.csv difere do protocolo: {reader.fieldnames}")
            return errors, warnings
        rows = list(reader)
    if not rows and status == "complete":
        errors.append("raw.csv sem linhas em execução completa")

    row_errors = []
    seen = Counter()
    groups: dict = defaultdict(set)
    raw_by_key = {}
    allowed_seeds = set(params["seeds"])
    for number, row in enumerate(rows, start=2):
        where = f"raw.csv linha {number}"
        if None in row or any(value is None for value in row.values()):
            row_errors.append(f"{where}: quantidade de campos inválida")
            continue
        if row["run_id"] != run_id:
            row_errors.append(f"{where}: run_id diferente")
        session, n, rep = _int(row["session"]), _int(row["n"]), _int(row["repetition"])
        if session is None or not 1 <= session <= sessions:
            row_errors.append(f"{where}: sessão inválida")
        profile = PROFILES.get(row["profile"])
        if profile is None or row["profile"] not in params["profiles"]:
            row_errors.append(f"{where}: perfil fora do plano: {row['profile']}")
        elif row["language"] != profile.language:
            row_errors.append(f"{where}: linguagem {row['language']} não corresponde ao perfil")
        kernel = row["kernel"].lower()
        if row["kernel"] not in ("CLASSIC", "FIXED") or kernel not in params["kernels"]:
            row_errors.append(f"{where}: núcleo fora do plano: {row['kernel']}")
        if n is None or n not in params["sizes"]:
            row_errors.append(f"{where}: N fora do plano")
            continue
        distribution = row["distribution"]
        if distribution not in DISTRIBUTIONS or distribution not in params["distributions"]:
            row_errors.append(f"{where}: distribuição fora do plano")
            continue
        seed = _int(row["seed"]) if row["seed"] else None
        if distribution in SEEDED:
            if seed is None or seed not in allowed_seeds:
                row_errors.append(f"{where}: semente fora do plano")
        elif row["seed"] != "":
            row_errors.append(f"{where}: entrada determinística não tem semente")
        entry = entries.get((distribution, n, seed))
        if entry is None:
            row_errors.append(f"{where}: entrada sem registro no manifesto")
        else:
            if row["input_sha256"] != entry["sha256"]:
                row_errors.append(f"{where}: input_sha256 não confere com a entrada")
            expected_writes = 2 * entry["inversions"] if kernel == "classic" else n * (n - 1)
            if _int(row["expected_writes"]) != expected_writes:
                row_errors.append(f"{where}: expected_writes deveria ser {expected_writes}")
        if _int(row["comparisons"]) != comparisons(n):
            row_errors.append(f"{where}: comparisons deveria ser {comparisons(n)}")
        if rep is None or not 1 <= rep <= repetitions:
            row_errors.append(f"{where}: repetição fora de 1..{repetitions}")
        if row["status"] not in RUN_STATUSES:
            row_errors.append(f"{where}: status inválido {row['status']}")
        elif row["status"] == "ok":
            value = _int(row["sort_ns"])
            if value is None:
                row_errors.append(f"{where}: status ok exige sort_ns inteiro")
            elif value == 0:
                warnings.append(f"{where}: sort_ns = 0 (resolução do relógio?)")
        elif row["sort_ns"] != "":
            row_errors.append(f"{where}: sort_ns deve ficar vazio quando status = {row['status']}")
        label = Config(row["profile"], kernel, distribution, n, seed).label
        key = (row["session"], label)
        if key not in position:
            row_errors.append(f"{where}: configuração não planejada para a sessão {row['session']}: {label}")
        seen[key + (rep,)] += 1
        groups[key].add(rep)
        raw_by_key[key + (rep,)] = row
    errors.extend(row_errors[:MAX_LISTED])
    if len(row_errors) > MAX_LISTED:
        errors.append(f"... e mais {len(row_errors) - MAX_LISTED} erro(s) no raw.csv")

    for key, count in seen.items():
        if count > 1:
            errors.append(f"repetição duplicada: sessão {key[0]}, {key[1]}, repetição {key[2]}")
    full = set(range(1, repetitions + 1))
    for key, reps in groups.items():
        if reps != full:
            errors.append(f"repetições incompletas em sessão {key[0]}, {key[1]}: {sorted(r for r in reps if r)}")

    # ------------------------------------------- correspondência plano × execução
    executed = set(groups)
    if status == "complete":
        missing = [k for k in flat if k not in executed]
        if missing:
            errors.append(f"{len(missing)} configuração(ões) planejada(s) sem dados; primeira: "
                          f"sessão {missing[0][0]}, {missing[0][1]}")
    elif executed != set(flat[:len(executed)]):
        errors.append("execução parcial que não é um prefixo do plano (configurações fora de ordem)")
    logs = {}
    for path in (run / "logs").glob("*.log"):
        match = LOG_NAME.fullmatch(path.name)
        if not match:
            errors.append(f"log com nome fora do padrão: {path.name}")
            continue
        session, index, label = str(int(match.group(1))), int(match.group(2)), match.group(3)
        if (session, label) in logs:
            errors.append(f"log duplicado para sessão {session}, {label}")
        logs[(session, label)] = index
        if position.get((session, label)) != index:
            errors.append(f"log {path.name}: posição {index} difere da planejada "
                          f"({position.get((session, label))})")
    if set(logs) != executed:
        errors.append(f"logs não correspondem às configurações executadas: sem log "
                      f"{len(executed - set(logs))}, log sem dados {len(set(logs) - executed)}")

    # ------------------------------------------------------- manifesto × dados
    counts = Counter(row["status"] for row in rows)
    results = manifest.get("results")
    if status != "running" and results is None:
        errors.append("manifesto sem contagens finais (results)")
    elif results is not None and (not isinstance(results, dict) or
                                  any(results.get(s, 0) != counts.get(s, 0) for s in RUN_STATUSES)):
        errors.append(f"contagens do manifesto {results} diferem do raw.csv {dict(counts)}")
    for state in ("timeout", "invalid", "error"):
        if counts.get(state):
            warnings.append(f"{counts[state]} repetição(ões) com status {state}")
    over = over_budget_count(rows, params.get("rep_budget_s"))
    if "over_rep_budget" in manifest and manifest["over_rep_budget"] != over:
        errors.append(f"over_rep_budget do manifesto ({manifest['over_rep_budget']}) difere do raw.csv ({over})")
    if over:
        warnings.append(f"{over} repetição(ões) válida(s) com sort_ns acima do orçamento por repetição "
                        f"({params.get('rep_budget_s')} s); o timeout é por processo e não as interrompe "
                        f"(decisão D-08)")

    # ---------------------------------------------------------------- aux.csv
    aux_errors = []
    with open(run / "aux.csv", newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != AUX_FIELDS:
            errors.append("cabeçalho do aux.csv inesperado")
            aux_rows = []
        else:
            aux_rows = list(reader)
    aux_seen = Counter()
    aux_measure = {}
    aux_warm = defaultdict(set)
    for number, row in enumerate(aux_rows, start=2):
        where = f"aux.csv linha {number}"
        if None in row or any(value is None for value in row.values()):
            aux_errors.append(f"{where}: quantidade de campos inválida")
            continue
        n, rep = _int(row["n"]), _int(row["repetition"])
        seed = _int(row["seed"]) if row["seed"] else None
        if row["run_id"] != run_id or n is None or rep is None or row["phase"] not in ("warmup", "measure"):
            aux_errors.append(f"{where}: campos inválidos")
            continue
        key = (row["session"], Config(row["profile"], row["kernel"].lower(), row["distribution"], n, seed).label)
        if key not in executed:
            aux_errors.append(f"{where}: configuração sem dados no raw.csv")
            continue
        phase_limit = warmup if row["phase"] == "warmup" else repetitions
        if not 1 <= rep <= phase_limit:
            aux_errors.append(f"{where}: repetição auxiliar fora de 1..{phase_limit}")
            continue
        if row["status"] not in ("ok", "invalid"):
            aux_errors.append(f"{where}: status auxiliar inválido")
        for field in ("alloc_ns", "init_ns", "sort_ns", "validate_ns", "free_ns"):
            if (field == "sort_ns" or row[field] != "") and _int(row[field]) is None:
                aux_errors.append(f"{where}: {field} inválido")
        aux_seen[key + (row["phase"], rep)] += 1
        if row["phase"] == "measure":
            aux_measure[key + (rep,)] = row
        else:
            aux_warm[key].add(rep)
    for key, count in aux_seen.items():
        if count > 1:
            aux_errors.append(f"aux.csv: linha duplicada {key}")
    for key in executed:
        statuses = {raw_by_key[key + (r,)]["status"] for r in groups[key] if key + (r,) in raw_by_key}
        finished = statuses <= {"ok", "invalid"}
        if finished and aux_warm[key] != set(range(1, warmup + 1)):
            aux_errors.append(f"aux.csv: aquecimentos de {key[1]} (sessão {key[0]}) diferem de 1..{warmup}")
        for rep in groups[key]:
            raw_row = raw_by_key.get(key + (rep,))
            aux_row = aux_measure.get(key + (rep,))
            if raw_row is None:
                continue
            if raw_row["status"] in ("ok", "invalid"):
                if aux_row is None or aux_row["status"] != raw_row["status"]:
                    aux_errors.append(f"aux.csv: medida ausente ou com status diferente em {key[1]} rep. {rep}")
                elif raw_row["status"] == "ok" and aux_row["sort_ns"] != raw_row["sort_ns"]:
                    aux_errors.append(f"aux.csv diverge do raw.csv em {key[1]} (sessão {key[0]}) rep. {rep}")
            elif aux_row is not None:
                aux_errors.append(f"aux.csv: há medida para repetição registrada como {raw_row['status']}")
    errors.extend(aux_errors[:MAX_LISTED])
    if len(aux_errors) > MAX_LISTED:
        errors.append(f"... e mais {len(aux_errors) - MAX_LISTED} erro(s) no aux.csv")

    # -------------------------------------------------------------- privacidade
    for path in [run / "run_manifest.json", run / "system_info.json", *sorted((run / "logs").glob("*.log"))]:
        if PERSONAL_PATH.search(path.read_text(encoding="utf-8", errors="replace")):
            warnings.append(f"possível caminho pessoal em {path.relative_to(run)}: revise antes de publicar")
            break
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
