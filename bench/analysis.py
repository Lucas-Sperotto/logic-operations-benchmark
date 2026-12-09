"""Estatística descritiva a partir do raw.csv (somente biblioteca padrão).

Uso:
    python3 -m bench.analysis out/<run_id>                 # grava out/<run_id>/derived/
    python3 -m bench.analysis out/<run_id> --baseline c-O3 --short-ns 100000

Por configuração (execução, máquina, perfil, núcleo, distribuição, N, semente):
amostras por status, mediana, quartis (Q1, Q3), IQR, mínimo, máximo, faixa
das medianas por sessão, ns por comparação (mediana / C), comparações por
segundo (C / mediana) e razão para o perfil de referência (mesmo núcleo, N,
distribuição, semente e execução). Só amostras com status ok entram nas
estatísticas; timeouts e falhas são contados, nunca substituídos por zero.

Quartis: interpolação linear entre estatísticas de ordem (tipo 7 de Hyndman e
Fan, 1996; padrão do R e do NumPy). Resultados de piloto continuam sendo
piloto: nenhuma conclusão comparativa deve ser tirada deles.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from .profiles import PROFILES
from .runner import RAW_FIELDS

SUMMARY_FIELDS = ("run_id", "machine_label", "language", "profile", "kernel", "distribution", "n",
                  "seed", "samples", "ok", "invalid", "timeout", "error", "sessions_with_ok",
                  "median_ns", "q1_ns", "q3_ns", "iqr_ns", "rel_iqr", "min_ns", "max_ns",
                  "session_median_min_ns", "session_median_max_ns", "comparisons",
                  "ns_per_comparison", "comparisons_per_s", "baseline", "ratio_to_baseline",
                  "short_measurement")


def quantile(sorted_values: list, q: float) -> float:
    """Quantil tipo 7 (interpolação linear); sorted_values precisa estar ordenada."""
    if not sorted_values:
        raise ValueError("lista vazia")
    if not 0 <= q <= 1:
        raise ValueError("q fora de [0, 1]")
    position = (len(sorted_values) - 1) * q
    low = math.floor(position)
    high = min(low + 1, len(sorted_values) - 1)
    fraction = position - low
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * fraction


def load_runs(run_dirs) -> tuple[list[dict], dict]:
    rows, manifests = [], {}
    for run_dir in run_dirs:
        run = Path(run_dir)
        manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
        manifests[manifest["run_id"]] = manifest
        with open(run / "raw.csv", newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != RAW_FIELDS:
                raise ValueError(f"{run}: raw.csv fora do formato do protocolo")
            rows.extend(reader)
    return rows, manifests


def summarize(rows: list[dict], manifests: dict, baseline: str = "c-O3",
              short_ns: int = 100_000) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        key = (row["run_id"], row["profile"], row["kernel"], row["distribution"], int(row["n"]), row["seed"])
        groups[key].append(row)
    summaries = []
    for (run_id, profile, kernel, distribution, n, seed), items in groups.items():
        ok = sorted(int(r["sort_ns"]) for r in items if r["status"] == "ok")
        per_session = defaultdict(list)
        for r in items:
            if r["status"] == "ok":
                per_session[r["session"]].append(int(r["sort_ns"]))
        session_medians = [quantile(sorted(v), 0.5) for v in per_session.values()]
        c = int(items[0]["comparisons"])
        record = {
            "run_id": run_id,
            "machine_label": manifests.get(run_id, {}).get("machine_label", ""),
            "language": PROFILES[profile].language if profile in PROFILES else items[0]["language"],
            "profile": profile, "kernel": kernel, "distribution": distribution, "n": n, "seed": seed,
            "samples": len(items),
            **{state: sum(1 for r in items if r["status"] == state)
               for state in ("ok", "invalid", "timeout", "error")},
            "sessions_with_ok": len(per_session),
            "comparisons": c, "baseline": baseline,
        }
        if ok:
            median = quantile(ok, 0.5)
            q1, q3 = quantile(ok, 0.25), quantile(ok, 0.75)
            record.update({
                "median_ns": median, "q1_ns": q1, "q3_ns": q3, "iqr_ns": q3 - q1,
                "rel_iqr": (q3 - q1) / median if median > 0 else None,
                "min_ns": ok[0], "max_ns": ok[-1],
                "session_median_min_ns": min(session_medians),
                "session_median_max_ns": max(session_medians),
                "ns_per_comparison": median / c if c > 0 and median > 0 else None,
                "comparisons_per_s": c / (median / 1e9) if c > 0 and median > 0 else None,
                "short_measurement": median < short_ns,
            })
        summaries.append(record)
    medians = {(s["run_id"], s["profile"], s["kernel"], s["distribution"], s["n"], s["seed"]):
               s.get("median_ns") for s in summaries}
    for s in summaries:
        reference = medians.get((s["run_id"], baseline, s["kernel"], s["distribution"], s["n"], s["seed"]))
        if s.get("median_ns") and reference:
            s["ratio_to_baseline"] = s["median_ns"] / reference
    order = {name: index for index, name in enumerate(PROFILES)}
    summaries.sort(key=lambda s: (s["run_id"], s["kernel"], s["distribution"], s["n"], s["seed"],
                                  order.get(s["profile"], 99)))
    return summaries


def _fmt(value, digits=4) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "sim" if value else "não"
    if isinstance(value, float):
        return f"{value:.{digits}g}"
    return str(value)


def write_outputs(summaries: list[dict], manifests: dict, out_dir: Path, baseline: str,
                  short_ns: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "summary.csv", "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SUMMARY_FIELDS, lineterminator="\n")
        writer.writeheader()
        for s in summaries:
            writer.writerow({k: ("" if s.get(k) is None else s.get(k)) for k in SUMMARY_FIELDS})
    lines = ["# Resumo descritivo", ""]
    for run_id, manifest in manifests.items():
        lines.append(f"- Execução `{run_id}`: máquina `{manifest.get('machine_label')}`, modo "
                     f"`{manifest.get('mode')}`, status `{manifest.get('status')}`, commit "
                     f"`{(manifest.get('git') or {}).get('commit')}`.")
        if manifest.get("mode") == "pilot":
            lines.append("  **PILOTO: não usar como resultado comparativo definitivo.**")
    lines += ["", f"Referência das razões: `{baseline}` (mesmo núcleo, N, distribuição, semente e execução). "
              f"Medição curta: mediana < {short_ns} ns. Tempos em ns; mediana e quartis tipo 7.", "",
              "| perfil | núcleo | distribuição | N | semente | ok/total | mediana (ns) | IQR (ns) | "
              "ns/comparação | razão | curta |", "|---|---|---|---:|---|---:|---:|---:|---:|---:|---|"]
    for s in summaries:
        lines.append(f"| {s['profile']} | {s['kernel']} | {s['distribution']} | {s['n']} | {s['seed']} | "
                     f"{s['ok']}/{s['samples']} | {_fmt(s.get('median_ns'), 6)} | {_fmt(s.get('iqr_ns'), 4)} | "
                     f"{_fmt(s.get('ns_per_comparison'))} | {_fmt(s.get('ratio_to_baseline'), 3)} | "
                     f"{_fmt(s.get('short_measurement'))} |")
    lines += ["", "Gerado por `python3 -m bench.analysis` a partir do raw.csv. Interpretação e ameaças à "
              "validade: docs/APRESENTACAO_DADOS.md e docs/AMEACAS_VALIDADE.md.", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", help="um ou mais diretórios out/<run_id>")
    parser.add_argument("--baseline", default="c-O3", help="perfil de referência para as razões")
    parser.add_argument("--short-ns", type=int, default=100_000,
                        help="mediana abaixo deste valor é marcada como medição curta")
    parser.add_argument("--out", help="diretório de saída (padrão: <primeira execução>/derived)")
    args = parser.parse_args(argv)
    try:
        rows, manifests = load_runs(args.runs)
    except (OSError, ValueError, KeyError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    summaries = summarize(rows, manifests, args.baseline, args.short_ns)
    out_dir = Path(args.out) if args.out else Path(args.runs[0]) / "derived"
    write_outputs(summaries, manifests, out_dir, args.baseline, args.short_ns)
    print(f"{len(summaries)} configurações resumidas em {out_dir / 'summary.csv'} e summary.md")
    return 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
