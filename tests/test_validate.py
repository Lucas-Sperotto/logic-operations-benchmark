"""Testes do validador: correspondência exata entre plano e execução.

Uma execução real mínima (perfil python, N pequeno, 2 sessões) é criada uma
vez; cada cenário adultera uma cópia e confere que o validador acusa o problema
(ou, no caso de execução interrompida legítima, que aceita com aviso). Os tempos
desta execução não são resultados.
"""
import contextlib
import csv
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from bench import runner
from bench.validate import validate_run


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def label_of(row):
    seed = f"-s{row['seed']}" if row["seed"] else ""
    return f"{row['profile']}-{row['kernel'].lower()}-{row['distribution']}-n{row['n']}{seed}"


class ValidatorPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        args = ["--machine-label", "teste-validador", "--run-id", "base", "--out-dir", str(cls.root),
                "--build-root", str(cls.root / "build"), "--profiles", "python", "--sizes", "6,9",
                "--distributions", "descending,random", "--seeds", "42,43", "--warmup", "1",
                "--repetitions", "2", "--sessions", "2"]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = runner.run(args)
        assert code == 0, "execução de referência falhou"
        cls.base = cls.root / "base"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def copy(self, name):
        target = self.root / name
        shutil.copytree(self.base, target)
        # O run_id precisa acompanhar o nome da pasta para isolar o cenário testado.
        manifest = json.loads((target / "run_manifest.json").read_text(encoding="utf-8"))
        manifest["run_id"] = name
        (target / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        for csv_name in ("raw.csv", "aux.csv"):
            fields, rows = read_csv(target / csv_name)
            for row in rows:
                row["run_id"] = name
            write_csv(target / csv_name, fields, rows)
        return target

    def manifest(self, run):
        return json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))

    def save_manifest(self, run, data):
        (run / "run_manifest.json").write_text(json.dumps(data), encoding="utf-8")

    def drop_config(self, run, session, label):
        """Remove uma configuração executada (raw, aux e log) e corrige as contagens."""
        fields, rows = read_csv(run / "raw.csv")
        removed = [r for r in rows if r["session"] == session and label_of(r) == label]
        write_csv(run / "raw.csv", fields, [r for r in rows if r not in removed])
        fields, aux = read_csv(run / "aux.csv")
        write_csv(run / "aux.csv", fields,
                  [r for r in aux if not (r["session"] == session and label_of(r) == label)])
        for log in (run / "logs").glob(f"s{session}-*-{label}.log"):
            log.unlink()
        manifest = self.manifest(run)
        for r in removed:
            manifest["results"][r["status"]] -= 1
        self.save_manifest(run, manifest)

    def assertError(self, run, fragment):
        errors, _ = validate_run(run)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_pristine_run_is_valid(self):
        errors, warnings = validate_run(self.base)
        self.assertEqual(errors, [])
        self.assertTrue(any("PILOTO" in w for w in warnings))

    def test_missing_planned_configuration(self):
        run = self.copy("falta-config")
        label = self.manifest(run)["order"]["1"][0]
        self.drop_config(run, "1", label)
        self.assertError(run, "planejada(s) sem dados")

    def test_session_identifier_tampering(self):
        run = self.copy("sessao-trocada")
        label = self.manifest(run)["order"]["1"][0]
        fields, rows = read_csv(run / "raw.csv")
        for r in rows:
            if r["session"] == "1" and label_of(r) == label:
                r["session"] = "2"
        write_csv(run / "raw.csv", fields, rows)
        self.assertError(run, "repetição duplicada")
        self.assertError(run, "planejada(s) sem dados")

    def test_unplanned_seed_profile_and_repetition(self):
        run = self.copy("fora-do-plano")
        fields, rows = read_csv(run / "raw.csv")
        extra = dict(rows[0], repetition="3")
        alien = dict(next(r for r in rows if r["seed"] == "42"), seed="44")
        other = dict(rows[1], profile="c-O3", language="C")
        write_csv(run / "raw.csv", fields, rows + [extra, alien, other])
        errors, _ = validate_run(run)
        for fragment in ("repetição fora de 1..2", "semente fora do plano", "perfil fora do plano"):
            self.assertTrue(any(fragment in e for e in errors), (fragment, errors))

    def test_manifest_order_must_match_parameters_and_seed(self):
        run = self.copy("ordem-trocada")
        manifest = self.manifest(run)
        order = manifest["order"]["1"]
        order[0], order[1] = order[1], order[0]
        self.save_manifest(run, manifest)
        self.assertError(run, "não é a gerada pelos parâmetros")
        run = self.copy("semente-ordem")
        manifest = self.manifest(run)
        manifest["parameters"]["order_seed"] += 1
        self.save_manifest(run, manifest)
        self.assertError(run, "não é a gerada pelos parâmetros")

    def test_log_position_must_match_plan(self):
        run = self.copy("log-posicao")
        logs = sorted((run / "logs").glob("s1-0001-*.log"))
        logs[0].rename(logs[0].with_name(logs[0].name.replace("s1-0001-", "s1-0099-")))
        self.assertError(run, "difere da planejada")

    def test_inputs_must_match_plan_and_hashes(self):
        run = self.copy("entrada-ausente")
        inputs = json.loads((run / "inputs" / "manifest.json").read_text(encoding="utf-8"))
        removed = inputs["files"].pop()
        (run / "inputs" / "manifest.json").write_text(json.dumps(inputs), encoding="utf-8")
        (run / "inputs" / removed["file"]).unlink()
        self.assertError(run, "entradas diferentes do plano")
        run = self.copy("hash-linha")
        fields, rows = read_csv(run / "raw.csv")
        rows[0]["input_sha256"] = "0" * 64
        write_csv(run / "raw.csv", fields, rows)
        self.assertError(run, "input_sha256 não confere")

    def test_aux_must_match_raw(self):
        run = self.copy("aux-tempo")
        fields, aux = read_csv(run / "aux.csv")
        target = next(r for r in aux if r["phase"] == "measure" and r["status"] == "ok")
        target["sort_ns"] = str(int(target["sort_ns"]) + 1)
        write_csv(run / "aux.csv", fields, aux)
        self.assertError(run, "aux.csv diverge do raw.csv")
        run = self.copy("aux-aquecimento")
        fields, aux = read_csv(run / "aux.csv")
        first_warm = next(r for r in aux if r["phase"] == "warmup")
        write_csv(run / "aux.csv", fields, [r for r in aux if r is not first_warm])
        self.assertError(run, "aquecimentos")

    def test_interrupted_run_must_be_a_prefix(self):
        run = self.copy("interrompida-ok")
        manifest = self.manifest(run)
        manifest["status"] = "interrupted"
        self.save_manifest(run, manifest)
        self.drop_config(run, "2", manifest["order"]["2"][-1])
        errors, warnings = validate_run(run)
        self.assertEqual(errors, [])
        self.assertTrue(any("interrupted" in w for w in warnings))
        run = self.copy("interrompida-buraco")
        manifest = self.manifest(run)
        manifest["status"] = "interrupted"
        self.save_manifest(run, manifest)
        self.drop_config(run, "1", manifest["order"]["1"][0])
        self.assertError(run, "não é um prefixo do plano")

    def test_repetitions_over_budget_are_counted_and_warned(self):
        run = self.copy("acima-orcamento")
        fields, rows = read_csv(run / "raw.csv")
        target = rows[0]
        target["sort_ns"] = "31000000000"  # 31 s, acima do orçamento padrão de 30 s
        write_csv(run / "raw.csv", fields, rows)
        fields, aux = read_csv(run / "aux.csv")
        for r in aux:
            if (r["phase"] == "measure" and r["session"] == target["session"] and label_of(r) == label_of(target)
                    and r["repetition"] == target["repetition"]):
                r["sort_ns"] = "31000000000"
        write_csv(run / "aux.csv", fields, aux)
        self.assertError(run, "over_rep_budget do manifesto")
        manifest = self.manifest(run)
        manifest["over_rep_budget"] = 1
        self.save_manifest(run, manifest)
        errors, warnings = validate_run(run)
        self.assertEqual(errors, [])
        self.assertTrue(any("acima do orçamento" in w for w in warnings))


    def test_truncated_or_extra_csv_fields(self):
        for filename in ("raw.csv", "aux.csv"):
            for suffix, alter in (("short", lambda line: line.rsplit(",", 1)[0]),
                                  ("extra", lambda line: line + ",unexpected")):
                run = self.copy(filename.replace(".", "-") + "-" + suffix)
                path = run / filename
                lines = path.read_text(encoding="utf-8").splitlines()
                lines[1] = alter(lines[1])
                path.write_text("\n".join(lines) + "\n", encoding="utf-8")
                self.assertError(run, "quantidade de campos inválida")

    def test_extra_aux_repetition_and_invalid_time(self):
        run = self.copy("aux-extra")
        fields, rows = read_csv(run / "aux.csv")
        row = next(r for r in rows if r["phase"] == "measure")
        rows.append(dict(row, repetition="3"))
        rows[0]["sort_ns"] = "-1"
        write_csv(run / "aux.csv", fields, rows)
        self.assertError(run, "repetição auxiliar fora")
        self.assertError(run, "sort_ns inválido")

    def test_empty_manifest_results(self):
        run = self.copy("contagens-vazias")
        manifest = self.manifest(run)
        manifest["results"] = {}
        self.save_manifest(run, manifest)
        self.assertError(run, "contagens do manifesto")


if __name__ == "__main__":
    unittest.main()
