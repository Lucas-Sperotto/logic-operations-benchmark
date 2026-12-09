"""Proteções da análise: validação obrigatória, run_id único e conjuntos compatíveis.

Três execuções reais mínimas (perfil python, N pequeno) são criadas uma vez:
duas compatíveis (máquinas diferentes) e uma incompatível (outro número de
repetições). Os tempos produzidos não são resultados.
"""
import contextlib
import csv
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from bench import analysis, runner
from bench.analysis import AnalysisError, load_runs


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)


def make_run(root, run_id, label, repetitions="2"):
    args = ["--machine-label", label, "--run-id", run_id, "--out-dir", str(root),
            "--build-root", str(root / "build"), "--profiles", "python", "--sizes", "6",
            "--distributions", "descending,random", "--seeds", "42", "--warmup", "1",
            "--repetitions", repetitions, "--sessions", "2"]
    assert quiet(runner.run, args) == 0, run_id
    return root / run_id


def rewrite_run_id(run, new_id):
    """Renomeia uma cópia de execução de forma consistente (pasta, manifesto, CSVs)."""
    manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
    manifest["run_id"] = new_id
    (run / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for name in ("raw.csv", "aux.csv"):
        with open(run / name, newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            fields, rows = reader.fieldnames, list(reader)
        for row in rows:
            row["run_id"] = new_id
        with open(run / name, "w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    target = run.with_name(new_id)
    run.rename(target)
    return target


class AnalysisGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.run_a = make_run(cls.root, "maquina-a", "maquina-a")
        cls.run_b = make_run(cls.root, "maquina-b", "maquina-b")
        cls.run_c = make_run(cls.root, "outro-protocolo", "maquina-a", repetitions="3")
        # Os testes podem rodar numa árvore com alterações locais (git dirty); aqui o
        # interesse é a lógica de proteção, então o estado do Git é fixado como limpo.
        for run in (cls.run_a, cls.run_b, cls.run_c):
            manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
            manifest["git"] = {"commit": "f" * 40, "branch": "teste", "describe": "teste", "dirty": False}
            (run / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def copy(self, source, new_id):
        target = self.root / f"tmp-{new_id}"
        shutil.copytree(source, target)
        return rewrite_run_id(target, new_id)

    def assertRefused(self, fragment, runs, **kwargs):
        with self.assertRaises(AnalysisError) as context:
            load_runs(runs, **kwargs)
        self.assertIn(fragment, str(context.exception))

    def test_single_valid_run_and_compatible_machines(self):
        rows, manifests = load_runs([self.run_a])
        self.assertEqual(set(manifests), {"maquina-a"})
        rows, manifests = load_runs([self.run_a, self.run_b])
        self.assertEqual(set(manifests), {"maquina-a", "maquina-b"})
        summaries = analysis.summarize(rows, manifests)
        self.assertEqual({s["machine_label"] for s in summaries}, {"maquina-a", "maquina-b"})
        self.assertTrue(all(s["run_status"] == "complete" for s in summaries))
        self.assertTrue(all(s["samples"] == 4 for s in summaries))  # 2 sessões x 2 repetições

    def test_duplicate_directory_or_run_id_is_refused(self):
        self.assertRefused("mais de uma vez", [self.run_a, self.run_a])
        relative = os.path.relpath(self.run_a)  # o caminho digitado aparece, não o absoluto
        self.assertRefused(f"mais de uma vez: {relative}", [relative, self.run_a])
        clone_parent = self.root / "outra-pasta"
        clone_parent.mkdir(exist_ok=True)
        clone = clone_parent / "maquina-a"
        if not clone.exists():
            shutil.copytree(self.run_a, clone)
        self.assertRefused("run_id duplicado", [self.run_a, clone])

    def test_unvalidated_data_is_refused_and_nothing_is_written(self):
        run = self.copy(self.run_a, "adulterada")
        text = (run / "raw.csv").read_text(encoding="utf-8").splitlines()
        fields = text[1].split(",")
        fields[11] = str(int(fields[11]) + 1)  # comparisons
        text[1] = ",".join(fields)
        (run / "raw.csv").write_text("\n".join(text) + "\n", encoding="utf-8")
        self.assertRefused("validação reprovada", [run])
        self.assertEqual(quiet(analysis.main, [str(run)]), 2)
        self.assertFalse((run / "derived").exists())

    def test_incompatible_sets_are_refused(self):
        self.assertRefused("parâmetro repetitions", [self.run_a, self.run_c])
        other_commit = self.copy(self.run_b, "outro-commit")
        manifest = json.loads((other_commit / "run_manifest.json").read_text(encoding="utf-8"))
        manifest["git"]["commit"] = "0" * 40
        manifest["git"]["dirty"] = False
        (other_commit / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertRefused("commit do código", [self.run_a, other_commit])

    def test_dirty_code_cannot_be_combined(self):
        dirty = self.copy(self.run_b, "sujo")
        manifest = json.loads((dirty / "run_manifest.json").read_text(encoding="utf-8"))
        manifest["git"]["dirty"] = True
        (dirty / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertRefused("não commitadas", [self.run_a, dirty])
        load_runs([dirty])  # sozinha, a análise é permitida (o validador já avisa)

    def test_partial_run_requires_flag_and_is_marked(self):
        run = self.copy(self.run_a, "parcial")
        manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
        manifest["status"] = "interrupted"
        (run / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        self.assertRefused("--allow-partial", [run])
        self.assertEqual(quiet(analysis.main, [str(run), "--allow-partial"]), 0)
        self.assertIn("PARCIAL", (run / "derived" / "summary.md").read_text(encoding="utf-8"))
        with open(run / "derived" / "summary.csv", newline="", encoding="utf-8") as stream:
            self.assertTrue(all(r["run_status"] == "interrupted" for r in csv.DictReader(stream)))

    def test_plots_also_refuse_unvalidated_runs(self):
        try:
            import matplotlib  # noqa: F401
        except ImportError:
            self.skipTest("matplotlib ausente (opcional)")
        from bench import plots
        run = self.copy(self.run_a, "adulterada-plots")
        (run / "aux.csv").write_text("cabecalho,errado\n", encoding="utf-8")
        self.assertEqual(quiet(plots.main, [str(run)]), 2)
        self.assertFalse((run / "derived" / "figures").exists())


if __name__ == "__main__":
    unittest.main()
