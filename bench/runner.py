"""Runner de PILOTO: execução serial, segura e rastreável (protocolo v0.1).

Uso (na raiz do repositório):
    python3 -m bench.runner --machine-label notebook-aluno --dry-run   # só mostra o plano
    python3 -m bench.runner --machine-label notebook-aluno             # piloto padrão
    python3 -m bench.runner --machine-label notebook-aluno --sizes 100,300 \\
        --profiles c-O3,python --sessions 1 --repetitions 3            # teste rápido

O que acontece, em ordem:
 1. valida os parâmetros e monta o plano (configurações x sessões);
 2. cria out/<run_id>/ (nunca sobrescreve uma execução existente);
 3. gera as entradas com SHA-256 (bench.inputs) e coleta o ambiente (bench.sysinfo);
 4. compila os perfis e exige --info e --self-test corretos (bench.build);
 5. executa cada configuração em um processo novo, um por vez, com timeout;
 6. grava raw.csv (formato da METODOLOGIA), aux.csv (aquecimento e fases),
    logs/ e run_manifest.json.

Limites de segurança: N <= 3000 sem --allow-large (máximo absoluto 1.000.000);
nada roda em paralelo. Timeouts e falhas viram linhas com status próprio e
sort_ns vazio; tempo zero nunca substitui dado ausente. Resultados de piloto
não são resultados científicos definitivos.

Timeout: o limite é POR PROCESSO (uma configuração em uma sessão), igual a
min(--timeout, (aquecimentos + repetições) x --rep-budget + 10 s), contado
desde o início do processo (inclui JVM/interpretador, leitura, oráculo e
aquecimentos). Não é um limite individual por repetição: uma repetição pode
passar do orçamento sem ser interrompida, e outra pode ser interrompida antes
dele. Repetições válidas acima do orçamento são contadas no manifesto
(over_rep_budget) e acusadas pelo validador; não são reclassificadas (D-08).
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .build import BuildError, build, display_path
from .contract import MAX_N, PHASES, ROW_STATUSES, STDOUT_HEADER, sha256_file
from .counts import comparisons
from .inputs import DISTRIBUTIONS, SEEDED, generate_set, input_filename, plan_inputs
from .prng import MASK64, SplitMix64
from .profiles import PROFILES, ROOT, Tools, parse_profile_list, run_prefix
from .sysinfo import LABEL_PATTERN, collect, load_average, sanitize_jvm_notice

MANIFEST_SCHEMA = "lob-run-manifest/1"
PROTOCOL_VERSION = "0.1"
RAW_FIELDS = ("run_id", "session", "language", "profile", "kernel", "n", "distribution", "seed",
              "input_sha256", "repetition", "sort_ns", "comparisons", "expected_writes", "status")
AUX_FIELDS = ("run_id", "session", "profile", "kernel", "n", "distribution", "seed", "phase",
              "repetition", "alloc_ns", "init_ns", "sort_ns", "validate_ns", "free_ns", "status")
RUN_STATUSES = ("ok", "invalid", "timeout", "error")
PILOT_MAX_N = 3000
DEFAULT_SIZES = (100, 300, 1000, 3000)
RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,80}")
STARTUP_ALLOWANCE_S = 10  # inicialização da JVM/interpretador e leitura da entrada


@dataclass(frozen=True)
class Config:
    profile: str
    kernel: str
    distribution: str
    n: int
    seed: int | None

    @property
    def label(self) -> str:
        seed = f"-s{self.seed}" if self.seed is not None else ""
        return f"{self.profile}-{self.kernel}-{self.distribution}-n{self.n}{seed}"


@dataclass
class Execution:
    """Resultado bruto de um processo do benchmark."""
    command: list
    exit_code: int | None
    timed_out: bool
    duration_s: float
    stdout: str
    stderr: str
    rows: list = field(default_factory=list)
    problems: list = field(default_factory=list)


# ---------------------------------------------------------------- planejamento

def build_configs(profiles, kernels, distributions, sizes, seeds) -> list[Config]:
    return [Config(p, k, d, n, s) for d, n, s in plan_inputs(sizes, distributions, seeds)
            for k in kernels for p in profiles]


def session_order(configs: list[Config], session: int, order_seed: int, mode: str) -> list[Config]:
    """Ordem de execução de uma sessão, determinística e registrada no manifesto.

    blocked: blocos (N, distribuição, semente, núcleo) em ordem embaralhada e,
    dentro de cada bloco, os perfis em ordem embaralhada (METODOLOGIA: "variar a
    ordem dos perfis em blocos"). shuffle: permutação completa.
    """
    rng = SplitMix64((order_seed * 1_000_003 + session) & MASK64)
    if mode == "shuffle":
        order = list(configs)
        rng.shuffle(order)
        return order
    blocks: dict = {}
    for config in configs:
        blocks.setdefault((config.n, config.distribution, config.seed, config.kernel), []).append(config)
    keys = list(blocks)
    rng.shuffle(keys)
    order = []
    for key in keys:
        block = list(blocks[key])
        rng.shuffle(block)
        order.extend(block)
    return order


# -------------------------------------------------------------------- execução

def parse_output(stdout: str) -> tuple[list[dict], list[str]]:
    """Converte o CSV emitido pela implementação; linhas malformadas viram problemas."""
    rows, problems = [], []
    lines = stdout.splitlines()
    if not lines:
        return rows, ["saída vazia"]
    if tuple(lines[0].split(",")) != STDOUT_HEADER:
        problems.append(f"cabeçalho inesperado: {lines[0][:80]!r}")
        return rows, problems
    for number, line in enumerate(lines[1:], start=2):
        parts = line.split(",")
        if len(parts) != len(STDOUT_HEADER):
            problems.append(f"linha {number}: {len(parts)} campos")
            continue
        row = dict(zip(STDOUT_HEADER, parts))
        numeric = ("alloc_ns", "init_ns", "sort_ns", "validate_ns", "free_ns")
        if (row["phase"] not in PHASES or row["status"] not in ROW_STATUSES
                or not row["repetition"].isdigit()
                or any(row[k] and not row[k].isdigit() for k in numeric)
                or not row["sort_ns"]):
            problems.append(f"linha {number}: valores fora do contrato")
            continue
        row["repetition"] = int(row["repetition"])
        rows.append(row)
    return rows, problems


def execute(command: list, timeout_s: float) -> Execution:
    """Executa um processo com timeout; em caso de estouro, mata o grupo e guarda a saída parcial."""
    start = time.monotonic()
    posix = os.name == "posix"
    try:
        # Sessão própria: o timeout mata o processo e eventuais filhos de uma vez.
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=posix)
    except OSError as exc:
        return Execution(command, None, False, 0.0, "", f"falha ao iniciar: {exc}", [], ["não iniciou"])

    def kill():
        if posix:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        else:
            process.kill()

    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill()
        stdout, stderr = process.communicate()
    except BaseException:  # Ctrl+C: o filho está em outra sessão e não recebe o sinal
        kill()
        process.communicate()
        raise
    duration = time.monotonic() - start
    rows, problems = parse_output(stdout)
    return Execution(command, None if timed_out else process.returncode, timed_out, duration,
                     stdout, stderr, rows, problems)


def result_rows(execution: Execution, context: dict, repetitions: int) -> tuple[list[dict], list[dict]]:
    """Linhas de raw.csv (uma por repetição medida) e de aux.csv (todas as linhas emitidas)."""
    measured = {row["repetition"]: row for row in execution.rows if row["phase"] == "measure"}
    missing_status = "timeout" if execution.timed_out else "error"
    raw = []
    for repetition in range(1, repetitions + 1):
        row = measured.get(repetition)
        if row is None:
            status, sort_ns = missing_status, ""
        elif row["status"] == "ok":
            status, sort_ns = "ok", row["sort_ns"]
        else:
            status, sort_ns = "invalid", ""
        raw.append({**{k: context[k] for k in RAW_FIELDS if k in context},
                    "repetition": repetition, "sort_ns": sort_ns, "status": status})
    aux = [{**{k: context[k] for k in AUX_FIELDS if k in context},
            **{k: row[k] for k in ("phase", "alloc_ns", "init_ns", "sort_ns", "validate_ns", "free_ns",
                                   "status")},
            "repetition": row["repetition"]} for row in execution.rows]
    return raw, aux


def write_log(path: Path, execution: Execution, config: Config, session: int) -> None:
    stderr = "\n".join(sanitize_jvm_notice(line) for line in execution.stderr.splitlines())
    text = [
        f"configuração: {config.label}",
        f"sessão: {session}",
        "comando: " + " ".join(display_path(part) for part in execution.command),
        f"código de saída: {execution.exit_code}",
        f"timeout: {execution.timed_out}",
        f"duração do processo (s): {execution.duration_s:.3f}",
        f"problemas de formato: {execution.problems or 'nenhum'}",
        "--- stdout ---", execution.stdout.rstrip(),
        "--- stderr ---", stderr.rstrip(), "",
    ]
    path.write_text("\n".join(text), encoding="utf-8")


@contextlib.contextmanager
def defer_interrupt():
    """Adia Ctrl+C (SIGINT) durante a gravação de um bloco; o sinal é entregue logo depois."""
    if os.name != "posix" or not hasattr(signal, "pthread_sigmask"):
        yield
        return
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})


# ------------------------------------------------------------------ manifesto

def git_info() -> dict:
    def git(*args):
        try:
            result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        return result.stdout.strip() if result.returncode == 0 else None
    status = git("status", "--porcelain")
    return {"commit": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "describe": git("describe", "--always", "--dirty"),
            "dirty": None if status is None else bool(status)}


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- argumentos

def int_list(text: str, low: int, high: int) -> list[int]:
    try:
        values = [int(part) for part in text.split(",") if part.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError("use inteiros separados por vírgula") from None
    if not values or any(not low <= v <= high for v in values) or len(set(values)) != len(values):
        raise argparse.ArgumentTypeError(f"valores distintos em [{low}, {high}]")
    return values


def name_list(allowed):
    def parse(text: str) -> list[str]:
        names = [part.strip() for part in text.split(",") if part.strip()]
        if not names or any(n not in allowed for n in names) or len(set(names)) != len(names):
            raise argparse.ArgumentTypeError(f"valores válidos: {', '.join(allowed)}")
        return names
    return parse


def bounded(low, high):
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"inteiro entre {low} e {high}") from None
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"inteiro entre {low} e {high}")
        return value
    return parse


def make_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--machine-label", required=True, help="rótulo da máquina (não use o hostname)")
    p.add_argument("--run-id", help="nome da pasta em out/ (padrão: data UTC + rótulo)")
    p.add_argument("--out-dir", default=str(ROOT / "out"))
    p.add_argument("--build-root", default=str(ROOT / "build"))
    p.add_argument("--sizes", type=lambda t: int_list(t, 2, MAX_N), default=list(DEFAULT_SIZES))
    p.add_argument("--kernels", type=name_list(("classic", "fixed")), default=["classic", "fixed"])
    p.add_argument("--distributions", type=name_list(DISTRIBUTIONS), default=list(DISTRIBUTIONS))
    p.add_argument("--seeds", type=lambda t: int_list(t, 0, MASK64), default=[42, 43, 44])
    p.add_argument("--profiles", default="default", help="default, all ou lista (ex.: c-O3,java)")
    p.add_argument("--warmup", type=bounded(0, 100), default=5)
    p.add_argument("--repetitions", type=bounded(1, 100), default=10)
    p.add_argument("--sessions", type=bounded(1, 20), default=3)
    p.add_argument("--timeout", type=bounded(1, 3600), default=600,
                   help="teto do limite de cada processo (uma configuração em uma sessão), "
                        "em segundos (padrão 600 = 10 min)")
    p.add_argument("--rep-budget", type=bounded(1, 3600), default=30,
                   help="orçamento por repetição, em segundos (padrão 30): entra no cálculo do "
                        "limite do processo e marca repetições lentas; NÃO interrompe repetições "
                        "individualmente")
    p.add_argument("--order", choices=("blocked", "shuffle"), default="blocked")
    p.add_argument("--order-seed", type=bounded(0, 2**63 - 1), default=2026)
    p.add_argument("--cpu-affinity", type=bounded(0, 4095), help="fixa os processos em uma CPU (taskset)")
    p.add_argument("--allow-large", action="store_true", help=f"permite N > {PILOT_MAX_N} (até {MAX_N})")
    p.add_argument("--cc", default="gcc")
    p.add_argument("--cxx", default="g++")
    p.add_argument("--notes", default="", help="observações livres registradas no manifesto")
    p.add_argument("--dry-run", action="store_true", help="mostra o plano e não executa nada")
    return p


# ----------------------------------------------------------------- principal

def run(argv=None) -> int:
    args = make_parser().parse_args(argv)
    if not LABEL_PATTERN.fullmatch(args.machine_label):
        print("erro: --machine-label aceita 1 a 40 caracteres (letras, dígitos, '.', '_', '-')",
              file=sys.stderr)
        return 2
    try:
        profiles = parse_profile_list(args.profiles)
    except ValueError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    if max(args.sizes) > PILOT_MAX_N and not args.allow_large:
        print(f"erro: N > {PILOT_MAX_N} exige --allow-large (METODOLOGIA: expandir só após o piloto)",
              file=sys.stderr)
        return 2
    seeds = args.seeds if any(d in SEEDED for d in args.distributions) else []
    run_id = args.run_id or (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + args.machine_label)
    if not RUN_ID_PATTERN.fullmatch(run_id):
        print("erro: --run-id aceita 1 a 80 caracteres (letras, dígitos, '.', '_', '-')", file=sys.stderr)
        return 2
    taskset = None
    if args.cpu_affinity is not None:
        taskset = shutil.which("taskset")
        if taskset is None:
            print("erro: --cpu-affinity requer o comando taskset (Linux)", file=sys.stderr)
            return 2

    configs = build_configs(profiles, args.kernels, args.distributions, args.sizes, seeds)
    orders = {s: session_order(configs, s, args.order_seed, args.order) for s in range(1, args.sessions + 1)}
    per_process = args.warmup + args.repetitions
    process_timeout = min(args.timeout, per_process * args.rep_budget + STARTUP_ALLOWANCE_S)
    total_processes = len(configs) * args.sessions

    print(f"run_id: {run_id}")
    print(f"configurações: {len(configs)} x {args.sessions} sessão(ões) = {total_processes} processos")
    print(f"cada processo: {args.warmup} aquecimento(s) + {args.repetitions} repetição(ões); "
          f"limite do processo inteiro {process_timeout} s (não é limite por repetição)")
    for profile in profiles:
        ops = sum(comparisons(c.n) for c in configs if c.profile == profile) * per_process * args.sessions
        print(f"  {profile:8s} comparações (todas as execuções): {ops:,}".replace(",", "."))
    if args.dry_run:
        print("ordem da sessão 1 (primeiras 12):")
        for config in orders[1][:12]:
            print(f"  {config.label}")
        print("dry-run: nada foi executado")
        return 0

    out_root = Path(args.out_dir).resolve()  # os programas rodam com cwd na raiz do repositório
    run_dir = out_root / run_id
    if run_dir.exists():
        print(f"erro: {display_path(run_dir)} já existe; escolha outro --run-id", file=sys.stderr)
        return 2
    (run_dir / "logs").mkdir(parents=True)
    tools = Tools(cc=args.cc, cxx=args.cxx)
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "run_id": run_id,
        "mode": "large" if max(args.sizes) > PILOT_MAX_N else "pilot",
        "status": "running",
        "protocol": {"version": PROTOCOL_VERSION, "document": "docs/METODOLOGIA.md",
                     "contract": "docs/CONTRATO.md"},
        "machine_label": args.machine_label,
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git": git_info(),
        "parameters": {
            "sizes": args.sizes, "kernels": args.kernels, "distributions": args.distributions,
            "seeds": seeds, "profiles": profiles, "warmup": args.warmup,
            "repetitions": args.repetitions, "sessions": args.sessions, "timeout_s": args.timeout,
            "rep_budget_s": args.rep_budget, "process_timeout_s": process_timeout,
            "order": args.order, "order_seed": args.order_seed, "cpu_affinity": args.cpu_affinity,
            "allow_large": args.allow_large,
        },
        "notes": args.notes,
        "inputs_manifest": "inputs/manifest.json",
        "order": {str(s): [c.label for c in order] for s, order in orders.items()},
    }
    manifest_path = run_dir / "run_manifest.json"
    write_json(manifest_path, manifest)

    print("gerando entradas e coletando o ambiente...")
    inputs = generate_set(run_dir / "inputs", args.sizes, args.distributions, seeds or [0])
    by_name = {entry["file"]: entry for entry in inputs["files"]}
    write_json(run_dir / "system_info.json", collect(args.machine_label, tools))
    print("compilando e verificando os perfis...")
    try:
        manifest["profiles"] = build(profiles, args.build_root, tools)
    except BuildError as exc:
        manifest["status"] = "failed"
        manifest["failure"] = str(exc)
        write_json(manifest_path, manifest)
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    write_json(manifest_path, manifest)
    prefixes = {name: run_prefix(PROFILES[name], Path(args.build_root).resolve(), tools) for name in profiles}

    counts = {status: 0 for status in RUN_STATUSES}
    over_budget = 0
    budget_ns = args.rep_budget * 1_000_000_000
    raw_file = open(run_dir / "raw.csv", "w", newline="", encoding="utf-8")
    aux_file = open(run_dir / "aux.csv", "w", newline="", encoding="utf-8")
    raw_writer = csv.DictWriter(raw_file, fieldnames=RAW_FIELDS, lineterminator="\n")
    aux_writer = csv.DictWriter(aux_file, fieldnames=AUX_FIELDS, lineterminator="\n")
    raw_writer.writeheader()
    aux_writer.writeheader()
    status = "complete"
    started = time.monotonic()
    try:
        for session, order in orders.items():
            for index, config in enumerate(order, start=1):
                name = input_filename(config.distribution, config.n, config.seed)
                entry = by_name[name]
                path = run_dir / "inputs" / name
                if sha256_file(path) != entry["sha256"]:
                    raise RuntimeError(f"entrada alterada durante a execução: {name}")
                command = [*([taskset, "-c", str(args.cpu_affinity)] if taskset else []),
                           *prefixes[config.profile], "--kernel", config.kernel, "--input", str(path),
                           "--warmup", str(args.warmup), "--repetitions", str(args.repetitions)]
                execution = execute(command, process_timeout)
                context = {
                    "run_id": run_id, "session": session, "language": PROFILES[config.profile].language,
                    "profile": config.profile, "kernel": config.kernel.upper(), "n": config.n,
                    "distribution": config.distribution,
                    "seed": "" if config.seed is None else config.seed,
                    "input_sha256": entry["sha256"], "comparisons": comparisons(config.n),
                    "expected_writes": (2 * entry["inversions"] if config.kernel == "classic"
                                        else config.n * (config.n - 1)),
                }
                raw, aux = result_rows(execution, context, args.repetitions)
                slow = sum(1 for row in raw if row["status"] == "ok" and int(row["sort_ns"]) > budget_ns)
                with defer_interrupt():  # linhas, log e contagens ficam coerentes mesmo com Ctrl+C
                    raw_writer.writerows(raw)
                    aux_writer.writerows(aux)
                    raw_file.flush()
                    aux_file.flush()
                    write_log(run_dir / "logs" / f"s{session}-{index:04d}-{config.label}.log",
                              execution, config, session)
                    for row in raw:
                        counts[row["status"]] += 1
                    over_budget += slow
                ok = sum(1 for row in raw if row["status"] == "ok")
                print(f"[s{session} {index}/{len(order)}] {config.label}: {ok}/{args.repetitions} ok"
                      f"{' TIMEOUT' if execution.timed_out else ''}"
                      f"{f' ({slow} acima do orçamento por repetição)' if slow else ''}"
                      f"{f' (código {execution.exit_code})' if execution.exit_code not in (0, None) else ''}"
                      f" em {execution.duration_s:.1f} s", flush=True)
    except KeyboardInterrupt:
        status = "interrupted"
        print("\ninterrompido pelo usuário; linhas já gravadas foram preservadas", file=sys.stderr)
    except RuntimeError as exc:
        status = "failed"
        manifest["failure"] = str(exc)
        print(f"erro: {exc}", file=sys.stderr)
    finally:
        raw_file.close()
        aux_file.close()
    manifest.update({
        "status": status,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_s": round(time.monotonic() - started, 1),
        "load_average_at_end": load_average(),
        "results": counts,
        "over_rep_budget": over_budget,
    })
    write_json(manifest_path, manifest)
    print(f"resultado: {counts}")
    print(f"próximos passos: python3 -m bench.validate {display_path(run_dir)}  e  "
          f"python3 -m bench.analysis {display_path(run_dir)}")
    return {"complete": 0, "interrupted": 130}.get(status, 1)


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(run)
