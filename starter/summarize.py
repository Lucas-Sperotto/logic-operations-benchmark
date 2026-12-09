"""Resumo didático de um CSV da demonstração; sem dependências externas."""
import argparse
import csv
import sys
from collections import defaultdict
from statistics import median

KEY_COLUMNS = ("kernel", "n", "distribution", "seed")
REQUIRED_COLUMNS = KEY_COLUMNS + ("sort_ns",)


def summarize(path):
    """Agrupa os tempos por (kernel, n, distribution, seed).

    Linhas com sort_ns vazio (sem tempo válido) são ignoradas no cálculo, mas
    contadas em "missing". Tempo zero não é usado como substituto de ausência.
    """
    groups = defaultdict(list)
    missing = defaultdict(int)
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        absent = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or ())]
        if absent:
            raise ValueError("CSV sem as colunas obrigatórias: " + ", ".join(absent))
        for line, row in enumerate(reader, start=2):
            key = tuple(row[k] for k in KEY_COLUMNS)
            text = (row["sort_ns"] or "").strip()
            if not text:
                missing[key] += 1
                continue
            try:
                elapsed = int(text)
            except ValueError:
                raise ValueError(f"linha {line}: sort_ns não é inteiro: {text!r}") from None
            if elapsed < 0:
                raise ValueError(f"linha {line}: tempo negativo")
            groups[key].append(elapsed)
    if not groups:
        raise ValueError("CSV sem amostras com tempo válido")
    return [(key, len(times), median(times), min(times), max(times), missing[key])
            for key, times in sorted(groups.items())]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path")
    args = p.parse_args()
    try:
        rows = summarize(args.path)
    except (OSError, ValueError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        sys.exit(2)
    print("kernel,n,distribution,seed,samples,median_ns,min_ns,max_ns,missing")
    for key, count, med, low, high, absent in rows:
        print(",".join(map(str, (*key, count, med, low, high, absent))))


if __name__ == "__main__":
    main()
