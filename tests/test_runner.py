"""Testes do runner, do validador e da coleta de ambiente.

Usam programas falsos (scripts Python curtos) para simular timeout, falha e
saída malformada, e uma execução real mínima (c-O3 e python, N pequeno) para
conferir o caminho completo. Nenhum tempo medido aqui é resultado científico.
"""
import contextlib
import csv
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from bench import runner
from bench.counts import inversions
from bench.contract import read_vector
from bench.runner import Config, Execution, execute, parse_output, result_rows, session_order
from bench.sysinfo import collect, sanitize_env_value, sanitize_jvm_notice
from bench.validate import validate_run

HEADER = "phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status"
CONTEXT = {"run_id": "t", "session": 1, "language": "C", "profile": "c-O3", "kernel": "FIXED", "n": 10,
           "distribution": "ascending", "seed": "", "input_sha256": "x", "comparisons": 45,
           "expected_writes": 90}


def quiet(function, *args):
    """Executa sem poluir a saída dos testes; devolve (código, texto impresso)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = function(*args)
    return code, out.getvalue() + err.getvalue()


class ParsingTests(unittest.TestCase):
    def test_parse_valid_output(self):
        rows, problems = parse_output(f"{HEADER}\nwarmup,1,1,2,3,4,5,ok\nmeasure,1,1,2,30,4,,ok\n")
        self.assertEqual(problems, [])
        self.assertEqual([(r["phase"], r["repetition"], r["sort_ns"]) for r in rows],
                         [("warmup", 1, "3"), ("measure", 1, "30")])

    def test_parse_rejects_malformed_lines(self):
        _, problems = parse_output("cabecalho,errado\n")
        self.assertTrue(problems)
        rows, problems = parse_output(f"{HEADER}\nmeasure,1,1,2\nmeasure,x,1,2,3,4,5,ok\n"
                                      f"measure,1,1,2,,4,5,ok\nmeasure,1,1,2,3,4,5,talvez\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(problems), 4)

    def test_result_rows_statuses(self):
        rows, _ = parse_output(f"{HEADER}\nwarmup,1,1,1,9,1,1,ok\nmeasure,1,1,1,10,1,1,ok\n"
                               f"measure,2,1,1,11,1,1,invalid\n")
        execution = Execution(["x"], None, True, 1.0, "", "", rows, [])
        raw, aux = result_rows(execution, CONTEXT, repetitions=3)
        self.assertEqual([(r["repetition"], r["status"], r["sort_ns"]) for r in raw],
                         [(1, "ok", "10"), (2, "invalid", ""), (3, "timeout", "")])
        self.assertEqual(len(aux), 3)
        self.assertEqual(set(raw[0]), set(runner.RAW_FIELDS))
        self.assertEqual(set(aux[0]), set(runner.AUX_FIELDS))
        crashed = Execution(["x"], 3, False, 1.0, "", "", [], [])
        raw, _ = result_rows(crashed, CONTEXT, repetitions=2)
        self.assertEqual([r["status"] for r in raw], ["error", "error"])


class ExecutionTests(unittest.TestCase):
    def test_timeout_keeps_partial_rows(self):
        script = ("import sys, time\n"
                  f"print('{HEADER}', flush=True)\n"
                  "print('measure,1,1,1,123,1,1,ok', flush=True)\n"
                  "time.sleep(60)\n")
        execution = execute([sys.executable, "-c", script], timeout_s=2)
        self.assertTrue(execution.timed_out)
        self.assertIsNone(execution.exit_code)
        self.assertLess(execution.duration_s, 30)
        raw, _ = result_rows(execution, CONTEXT, repetitions=3)
        self.assertEqual([r["status"] for r in raw], ["ok", "timeout", "timeout"])

    def test_crash_and_missing_program(self):
        execution = execute([sys.executable, "-c", f"print('{HEADER}'); raise SystemExit(3)"], 30)
        self.assertEqual(execution.exit_code, 3)
        self.assertFalse(execution.timed_out)
        missing = execute(["/nao/existe/bubble_bench"], 30)
        self.assertIsNone(missing.exit_code)
        self.assertEqual(missing.rows, [])


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.configs = runner.build_configs(["c-O3", "java", "python"], ["classic", "fixed"],
                                            ["ascending", "random"], [100, 300], [42])

    def test_orders_are_deterministic_permutations(self):
        for mode in ("blocked", "shuffle"):
            first = session_order(self.configs, 1, 2026, mode)
            self.assertEqual(first, session_order(self.configs, 1, 2026, mode))
            self.assertEqual(sorted(first, key=str), sorted(self.configs, key=str))
            self.assertNotEqual(first, session_order(self.configs, 2, 2026, mode))

    def test_blocked_mode_keeps_blocks_together(self):
        order = session_order(self.configs, 1, 7, "blocked")
        keys = [(c.n, c.distribution, c.seed, c.kernel) for c in order]
        for start in range(0, len(keys), 3):  # 3 perfis por bloco
            self.assertEqual(len(set(keys[start:start + 3])), 1)

    def test_labels(self):
        self.assertEqual(Config("c-O3", "fixed", "random", 100, 42).label, "c-O3-fixed-random-n100-s42")
        self.assertEqual(Config("java", "classic", "ascending", 10, None).label, "java-classic-ascending-n10")


class SafetyTests(unittest.TestCase):
    def test_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = ["--machine-label", "teste", "--out-dir", tmp]
            self.assertEqual(quiet(runner.run, base + ["--sizes", "5000"])[0], 2)  # exige --allow-large
            self.assertEqual(quiet(runner.run, ["--machine-label", "meu host", "--out-dir", tmp])[0], 2)
            self.assertEqual(quiet(runner.run, base + ["--profiles", "cobol"])[0], 2)
            code, text = quiet(runner.run, base + ["--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("dry-run", text)
            self.assertEqual(list(Path(tmp).iterdir()), [])  # dry-run não cria nada

    def test_sysinfo_has_no_personal_identifiers(self):
        import platform
        data = json.dumps(collect("rotulo-teste"))
        node = platform.node()
        if node and len(node) > 3:
            self.assertNotIn(f'"{node}"', data)
        self.assertNotIn("hostname\":", data)
        with self.assertRaises(ValueError):
            collect("rótulo com espaço")

    def test_sanitizers(self):
        self.assertEqual(sanitize_env_value("JAVA_TOOL_OPTIONS", "-Dhttps.proxyHost=10.0.0.1 -Xmx2g"),
                         "-Dhttps.proxyHost=<omitido> -Xmx2g")
        self.assertEqual(sanitize_env_value("LD_PRELOAD", "/home/ana/lib/libx.so"), "libx.so")
        self.assertEqual(sanitize_jvm_notice("Picked up _JAVA_OPTIONS: -Dsenha=123"),
                         "Picked up _JAVA_OPTIONS: -Dsenha=<omitido>")


@unittest.skipIf(shutil.which("gcc") is None, "gcc ausente")
class EndToEndTests(unittest.TestCase):
    def test_small_real_run_validates_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = ["--machine-label", "teste-ci", "--run-id", "e2e", "--out-dir", tmp,
                    "--build-root", str(Path(tmp) / "build"), "--profiles", "c-O3,python",
                    "--sizes", "12,20", "--distributions", "descending,random", "--seeds", "42",
                    "--warmup", "1", "--repetitions", "2", "--sessions", "2"]
            code, text = quiet(runner.run, args)
            self.assertEqual(code, 0, text)
            run_dir = Path(tmp) / "e2e"
            errors, warnings = validate_run(run_dir)
            self.assertEqual(errors, [])
            self.assertTrue(any("PILOTO" in w for w in warnings))
            with open(run_dir / "raw.csv", newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            # 2 tamanhos x 2 entradas x 2 núcleos x 2 perfis x 2 sessões x 2 repetições
            self.assertEqual(len(rows), 64)
            self.assertTrue(all(r["status"] == "ok" and int(r["sort_ns"]) > 0 for r in rows))
            values = read_vector(run_dir / "inputs" / "random-n20-s42.txt")
            classic = [r for r in rows if r["kernel"] == "CLASSIC" and r["distribution"] == "random"
                       and r["n"] == "20"]
            self.assertTrue(all(int(r["expected_writes"]) == 2 * inversions(values) for r in classic))
            manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "complete")
            self.assertEqual(manifest["results"]["ok"], 64)
            self.assertIn("c-O3", manifest["profiles"])
            # Análise e (se houver matplotlib) gráficos a partir dos dados reais da execução.
            from bench import analysis
            self.assertEqual(quiet(analysis.main, [str(run_dir)])[0], 0)
            self.assertTrue((run_dir / "derived" / "summary.csv").is_file())
            try:
                import matplotlib  # noqa: F401
            except ImportError:
                matplotlib = None
            if matplotlib is not None:
                from bench import plots
                self.assertEqual(quiet(plots.main, [str(run_dir)])[0], 0)
                self.assertTrue(list((run_dir / "derived" / "figures").glob("tempo_vs_n_*.png")))
            # Adulterar um valor teórico precisa reprovar a validação.
            text = (run_dir / "raw.csv").read_text(encoding="utf-8")
            first = text.splitlines()[1]
            fields = first.split(",")
            fields[11] = str(int(fields[11]) + 1)  # comparisons
            (run_dir / "raw.csv").write_text(text.replace(first, ",".join(fields), 1), encoding="utf-8")
            errors, _ = validate_run(run_dir)
            self.assertTrue(any("comparisons" in e for e in errors), errors)
            # Não sobrescreve uma execução existente.
            self.assertEqual(quiet(runner.run, args)[0], 2)


class InterruptTests(unittest.TestCase):
    """Ctrl+C: o bloco em gravação termina inteiro e a execução fica como prefixo válido."""

    @unittest.skipUnless(os.name == "posix" and hasattr(signal, "pthread_sigmask"), "requer POSIX")
    def test_ctrl_c_is_deferred_until_block_is_written(self):
        events = []
        previous = signal.signal(signal.SIGINT, signal.default_int_handler)
        try:
            with self.assertRaises(KeyboardInterrupt):
                with runner.defer_interrupt():
                    signal.pthread_kill(threading.get_ident(), signal.SIGINT)
                    events.append("bloco gravado")  # o sinal não corta o bloco no meio
        finally:
            signal.signal(signal.SIGINT, previous)
        self.assertEqual(events, ["bloco gravado"])

    def test_interrupted_run_is_valid_prefix_and_analysis_needs_allow_partial(self):
        from bench.analysis import AnalysisError, load_runs, summarize
        real_execute = runner.execute
        calls = {"n": 0}

        def interrupting_execute(command, timeout):
            calls["n"] += 1
            if calls["n"] == 2:  # Ctrl+C durante o segundo processo do plano
                raise KeyboardInterrupt
            return real_execute(command, timeout)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = ["--machine-label", "teste", "--run-id", "interrompida", "--out-dir", str(root),
                    "--build-root", str(root / "build"), "--profiles", "python", "--sizes", "6",
                    "--distributions", "descending", "--warmup", "0", "--repetitions", "2",
                    "--sessions", "2"]
            with mock.patch.object(runner, "execute", interrupting_execute), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = runner.run(args)
            run = root / "interrompida"
            self.assertEqual(code, 130)
            manifest = json.loads((run / "run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "interrupted")
            self.assertEqual(manifest["results"]["ok"], 2)  # só o primeiro processo (2 repetições)
            errors, _ = validate_run(run)
            self.assertEqual(errors, [])
            with self.assertRaises(AnalysisError):
                load_runs([run])
            rows, manifests = load_runs([run], allow_partial=True)
            summaries = summarize(rows, manifests)
            self.assertEqual(len(summaries), 1)
            self.assertEqual(summaries[0]["run_status"], "interrupted")


if __name__ == "__main__":
    unittest.main()
