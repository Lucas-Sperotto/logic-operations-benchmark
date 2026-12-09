"""Gráficos a partir de dados reais de uma execução (requer matplotlib).

Uso:
    python3 -m bench.plots out/<run_id>                 # figuras em out/<run_id>/derived/figures/
    python3 -m bench.plots out/<run_id> --baseline c-O3 --format svg

Figuras (uma por núcleo e, quando faz sentido, por distribuição):
  tempo_vs_n_*         mediana do tempo de ordenação versus N (log-log), barras = IQR;
  ns_por_comparacao_*  mediana / C versus N (não é a latência de uma comparação);
  razao_*              razão para o perfil de referência versus N (log);
  efeito_distribuicao_* mediana versus N por distribuição, dentro de cada perfil;
  dispersao_*          todas as amostras válidas no maior N (pontos brutos).
Em random/repeated, as amostras das sementes são agregadas nas figuras (a
tabela summary.csv mantém cada semente separada). A execução passa antes pelo
validador (as mesmas proteções de bench.analysis): dados reprovados não geram
figuras, e execução interrompida exige --allow-partial. Toda figura de piloto leva o
aviso "PILOTO" no título. Cores fixas por perfil e marcadores distintos para
não depender só de cor; o summary.csv é a tabela de apoio.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from .analysis import load_runs, quantile
from .inputs import DISTRIBUTIONS
from .profiles import PROFILES

# Paleta categórica validada (ordem fixa; cor segue o perfil, nunca a posição).
PALETTE = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "*")
PROFILE_STYLE = {name: (PALETTE[i], MARKERS[i]) for i, name in enumerate(PROFILES)}
DISTRIBUTION_STYLE = {name: (PALETTE[i], MARKERS[i]) for i, name in enumerate(DISTRIBUTIONS)}
TEXT, GRID = "#191919", "#e6e6e6"
LABELS = {"ascending": "crescente", "descending": "decrescente", "random": "aleatória", "repeated": "repetidos"}


def pooled(rows):
    """Tempos válidos agrupados por (perfil, núcleo, distribuição, N), sementes agregadas."""
    data = defaultdict(list)
    for row in rows:
        if row["status"] == "ok":
            data[(row["profile"], row["kernel"], row["distribution"], int(row["n"]))].append(int(row["sort_ns"]))
    return {k: sorted(v) for k, v in data.items()}


def stats(values):
    return quantile(values, 0.5), quantile(values, 0.25), quantile(values, 0.75)


def style_axes(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel, color=TEXT)
    ax.set_ylabel(ylabel, color=TEXT)
    ax.grid(True, which="major", color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#999999")
    ax.tick_params(colors=TEXT)


def make_figures(run_dir: Path, baseline: str, fmt: str, allow_partial: bool = False) -> list[Path]:
    """Gera as figuras; a execução passa antes pelo validador (via analysis.load_runs)."""
    rows, manifests = load_runs([run_dir], allow_partial=allow_partial)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    manifest = next(iter(manifests.values()))
    pilot = manifest.get("mode") == "pilot"
    header = f"{manifest['run_id']} · máquina {manifest.get('machine_label')}"
    if pilot:
        header += " · PILOTO — não é resultado definitivo"
    if manifest.get("status") != "complete":
        header += " · PARCIAL"
    data = pooled(rows)
    out = run_dir / "derived" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    profiles = [p for p in PROFILES if any(k[0] == p for k in data)]
    kernels = sorted({k[1] for k in data})
    distributions = [d for d in DISTRIBUTIONS if any(k[2] == d for k in data)]
    sizes = sorted({k[3] for k in data})
    comparisons = {int(r["n"]): int(r["comparisons"]) for r in rows}
    written = []
    from matplotlib.ticker import NullFormatter

    def set_size_ticks(ax):
        """Marcas do eixo x exatamente nos tamanhos medidos, sem notação científica."""
        ax.set_xticks(sizes)
        ax.set_xticklabels([str(n) for n in sizes])
        ax.xaxis.set_minor_formatter(NullFormatter())

    summary_note = ("Mediana das amostras válidas; barras: IQR (Q1–Q3); "
                    "random/repeated: sementes agregadas.")

    def save(fig, name, note=summary_note):
        fig.text(0.01, 0.005, note, fontsize=7, color="#666666")
        fig.suptitle(header, fontsize=9, color=TEXT)
        path = out / f"{name}.{fmt}"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        written.append(path)

    def line_plot(kernel, distribution, metric, ylabel, name, log_y=True):
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for profile in profiles:
            xs, ys, low, high = [], [], [], []
            for n in sizes:
                values = data.get((profile, kernel, distribution, n))
                if not values:
                    continue
                transformed = metric(profile, kernel, distribution, n, values)
                if transformed is None:
                    continue
                median, q1, q3 = transformed
                xs.append(n)
                ys.append(median)
                low.append(median - q1)
                high.append(q3 - median)
            if xs:
                color, marker = PROFILE_STYLE[profile]
                ax.errorbar(xs, ys, yerr=[low, high], color=color, marker=marker, markersize=6,
                            linewidth=1.6, capsize=2, label=profile)
        if not ax.lines:
            plt.close(fig)
            return
        ax.set_xscale("log")
        if log_y:
            ax.set_yscale("log")
        set_size_ticks(ax)
        ax.set_title(f"{kernel} · entrada {LABELS.get(distribution, distribution)}", fontsize=10, color=TEXT)
        style_axes(ax, "N (tamanho do vetor, escala log)", ylabel)
        ax.legend(title="perfil", fontsize=8, title_fontsize=8, frameon=False,
                  loc="upper left", bbox_to_anchor=(1.01, 1))
        fig.subplots_adjust(bottom=0.2, top=0.86)
        save(fig, name)

    def time_metric(profile, kernel, distribution, n, values):
        return tuple(v / 1e6 for v in stats(values))

    def per_comparison(profile, kernel, distribution, n, values):
        c = comparisons[n]
        return tuple(v / c for v in stats(values)) if c else None

    def ratio_metric(profile, kernel, distribution, n, values):
        reference = data.get((baseline, kernel, distribution, n))
        if not reference:
            return None
        base = quantile(reference, 0.5)
        return tuple(v / base for v in stats(values)) if base > 0 else None

    for kernel in kernels:
        for distribution in distributions:
            suffix = f"{kernel.lower()}_{distribution}"
            line_plot(kernel, distribution, time_metric, "tempo de ordenação (ms, escala log)",
                      f"tempo_vs_n_{suffix}")
            line_plot(kernel, distribution, per_comparison, "ns por comparação (mediana / C)",
                      f"ns_por_comparacao_{suffix}")
            if any(k[0] == baseline for k in data):
                line_plot(kernel, distribution, ratio_metric, f"razão de tempo para {baseline} (log)",
                          f"razao_{suffix}")

        # Efeito da distribuição dentro de cada perfil (painéis pequenos, mesmo eixo y).
        columns = min(3, len(profiles))
        rows_count = -(-len(profiles) // columns)
        fig, axes = plt.subplots(rows_count, columns, figsize=(4 * columns, 3.2 * rows_count),
                                 squeeze=False, sharey=True)
        for index, profile in enumerate(profiles):
            ax = axes[index // columns][index % columns]
            for distribution in distributions:
                points = [(n, quantile(data[(profile, kernel, distribution, n)], 0.5) / 1e6) for n in sizes
                          if data.get((profile, kernel, distribution, n))]
                if points:
                    color, marker = DISTRIBUTION_STYLE[distribution]
                    ax.plot(*zip(*points), color=color, marker=marker, markersize=5, linewidth=1.4,
                            label=LABELS.get(distribution, distribution))
            ax.set_xscale("log")
            ax.set_yscale("log")
            set_size_ticks(ax)
            ax.set_title(profile, fontsize=9, color=TEXT)
            style_axes(ax, "N", "ms (log)" if index % columns == 0 else "")
        for index in range(len(profiles), rows_count * columns):
            axes[index // columns][index % columns].set_visible(False)
        handles, labels = axes[0][0].get_legend_handles_labels()
        fig.legend(handles, labels, title="distribuição", fontsize=8, title_fontsize=8, frameon=False,
                   loc="upper right")
        fig.tight_layout(rect=(0, 0.03, 0.88, 0.95))
        save(fig, f"efeito_distribuicao_{kernel.lower()}",
             "Mediana das amostras válidas por distribuição, dentro de cada perfil; "
             "random/repeated: sementes agregadas.")

        # Dispersão: todas as amostras válidas no maior N.
        n_max = sizes[-1]
        fig, axes = plt.subplots(1, len(distributions), figsize=(3.2 * len(distributions), 4),
                                 squeeze=False, sharey=True)
        for column, distribution in enumerate(distributions):
            ax = axes[0][column]
            for position, profile in enumerate(profiles):
                values = data.get((profile, kernel, distribution, n_max), [])
                if values:
                    color, marker = PROFILE_STYLE[profile]
                    # Deslocamento horizontal determinístico (razão áurea), só para separar pontos.
                    jitter = [position + 0.3 * (((i * 0.6180339887) % 1.0) - 0.5) for i in range(len(values))]
                    ax.scatter(jitter, [v / 1e6 for v in values], s=14, color=color, marker=marker,
                               alpha=0.8, linewidths=0)
            ax.set_xticks(range(len(profiles)))
            ax.set_xticklabels(profiles, rotation=45, ha="right", fontsize=8)
            ax.set_yscale("log")
            ax.set_title(f"{LABELS.get(distribution, distribution)}, N = {n_max}", fontsize=9, color=TEXT)
            style_axes(ax, "", "tempo (ms, log)" if column == 0 else "")
        fig.tight_layout(rect=(0, 0.04, 1, 0.94))
        save(fig, f"dispersao_{kernel.lower()}_n{n_max}",
             "Cada ponto é uma repetição válida (todas as sessões); deslocamento horizontal "
             "apenas visual; random/repeated: sementes agregadas.")
    return written


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="diretório out/<run_id>")
    parser.add_argument("--baseline", default="c-O3")
    parser.add_argument("--format", choices=("png", "svg", "pdf"), default="png")
    parser.add_argument("--allow-partial", action="store_true",
                        help="aceita execução interrompida (já validada); figuras marcadas PARCIAL")
    args = parser.parse_args(argv)
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        print("erro: matplotlib não está instalado (python3 -m pip install matplotlib); "
              "as tabelas de bench.analysis não dependem dele", file=sys.stderr)
        return 1
    try:
        written = make_figures(Path(args.run), args.baseline, args.format, args.allow_partial)
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
