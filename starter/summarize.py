"""Resumo didático de um CSV da demonstração; sem dependências externas."""
import argparse
import csv
from collections import defaultdict
from statistics import median


def summarize(path):
    groups = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[k] for k in ("kernel", "n", "distribution", "seed"))
            elapsed = int(row["sort_ns"])
            if elapsed < 0:
                raise ValueError("Tempo negativo")
            groups[key].append(elapsed)
    if not groups:
        raise ValueError("CSV sem amostras")
    return [(key, len(times), median(times), min(times), max(times))
            for key, times in sorted(groups.items())]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path")
    args = p.parse_args()
    print("kernel,n,distribution,seed,samples,median_ns,min_ns,max_ns")
    for key, count, med, low, high in summarize(args.path):
        print(",".join(map(str, (*key, count, med, low, high))))


if __name__ == "__main__":
    main()
