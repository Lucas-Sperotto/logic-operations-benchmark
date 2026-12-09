"""Coleta do ambiente computacional, sem dados pessoais.

Uso:
    python3 -m bench.sysinfo --machine-label notebook-aluno

NÃO registra hostname, nome de usuário, endereços de rede, caminhos da home
nem o ambiente completo. A máquina é identificada por um rótulo escolhido
pelo pesquisador (--machine-label). Campos indisponíveis ficam null: ausência
de informação não é preenchida com suposições.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .build import tool_versions
from .profiles import Tools

SCHEMA = "lob-system-info/1"
LABEL_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,40}")
CPU_FLAGS_OF_INTEREST = ("sse4_2", "avx", "avx2", "avx512f", "bmi2", "asimd", "sve")
# Variáveis que alteram o comportamento de runtimes/alocadores e, portanto, medições.
ENV_OF_INTEREST = ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "PYTHONOPTIMIZE",
                   "PYTHONHASHSEED", "PYTHONMALLOC", "PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED",
                   "LD_PRELOAD", "GLIBC_TUNABLES", "MALLOC_ARENA_MAX", "OMP_NUM_THREADS")


def read_text(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def sanitize_env_value(name: str, value: str) -> str:
    """Omite valores de propriedades -D da JVM e diretórios de bibliotecas pré-carregadas."""
    if name in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"):
        parts = []
        for token in value.split():
            if token.startswith("-D") and "=" in token:
                token = token.split("=", 1)[0] + "=<omitido>"
            elif token.startswith(("-javaagent:", "-agentpath:")):
                token = token.split(":", 1)[0] + ":<omitido>"
            parts.append(token)
        return " ".join(parts)
    if name == "LD_PRELOAD":
        return " ".join(Path(p).name for p in value.replace(":", " ").split())
    return value[:200]


def sanitize_jvm_notice(line: str) -> str:
    """'Picked up JAVA_TOOL_OPTIONS: ...' com valores sensíveis omitidos (para logs)."""
    match = re.match(r"Picked up (\w+): ?(.*)", line)
    if not match:
        return line
    return f"Picked up {match.group(1)}: {sanitize_env_value(match.group(1), match.group(2))}"


def lscpu_fields() -> dict:
    if shutil.which("lscpu") is None:
        return {}
    try:
        text = subprocess.run(["lscpu"], capture_output=True, text=True, timeout=30,
                              env=dict(os.environ, LC_ALL="C")).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    wanted = {"Architecture", "Vendor ID", "Model name", "Socket(s)", "Core(s) per socket",
              "Thread(s) per core", "CPU max MHz", "CPU min MHz", "L1d cache", "L2 cache",
              "L3 cache", "Hypervisor vendor", "Virtualization type"}
    fields = {}
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip() in wanted:
            fields[key.strip()] = value.strip()
    return fields


def cpu_info() -> dict:
    lscpu = lscpu_fields()
    cpuinfo = read_text("/proc/cpuinfo") or ""
    model = lscpu.get("Model name")
    if model is None:
        found = re.search(r"^model name\s*:\s*(.+)$", cpuinfo, re.MULTILINE)
        model = found.group(1).strip() if found else platform.processor() or None
    flags_line = re.search(r"^(flags|Features)\s*:\s*(.+)$", cpuinfo, re.MULTILINE)
    flags = set(flags_line.group(2).split()) if flags_line else set()
    try:
        usable = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        usable = None
    governors = sorted({g for g in (read_text(f"/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_governor")
                                    for i in range(os.cpu_count() or 1)) if g})
    return {
        "model": model,
        "architecture": lscpu.get("Architecture") or platform.machine(),
        "vendor": lscpu.get("Vendor ID"),
        "logical_cpus": os.cpu_count(),
        "usable_cpus": usable,
        "sockets": lscpu.get("Socket(s)"),
        "cores_per_socket": lscpu.get("Core(s) per socket"),
        "threads_per_core": lscpu.get("Thread(s) per core"),
        "max_mhz": lscpu.get("CPU max MHz"),
        "min_mhz": lscpu.get("CPU min MHz"),
        "cache_l1d": lscpu.get("L1d cache"),
        "cache_l2": lscpu.get("L2 cache"),
        "cache_l3": lscpu.get("L3 cache"),
        "flags_of_interest": {f: f in flags for f in CPU_FLAGS_OF_INTEREST} if flags else None,
        "cpufreq_governors": governors or None,
        "cpufreq_driver": read_text("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver"),
        "boost_enabled": read_text("/sys/devices/system/cpu/cpufreq/boost"),
        "intel_no_turbo": read_text("/sys/devices/system/cpu/intel_pstate/no_turbo"),
    }


def memory_info() -> dict:
    text = read_text("/proc/meminfo") or ""
    def kb(key):
        found = re.search(rf"^{key}:\s+(\d+) kB", text, re.MULTILINE)
        return int(found.group(1)) if found else None
    return {"total_kb": kb("MemTotal"), "available_kb_at_collection": kb("MemAvailable"),
            "swap_total_kb": kb("SwapTotal")}


def virtualization_info() -> dict:
    cpuinfo = read_text("/proc/cpuinfo") or ""
    detect = None
    if shutil.which("systemd-detect-virt"):
        try:
            detect = subprocess.run(["systemd-detect-virt"], capture_output=True, text=True,
                                    timeout=30).stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            detect = None
    cgroup = read_text("/proc/1/cgroup") or ""
    version = (read_text("/proc/version") or "").lower()
    return {
        "hypervisor_flag": " hypervisor" in cpuinfo,
        "systemd_detect_virt": detect,
        "container_hint": (Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()
                           or bool(re.search(r"docker|kubepods|containerd|lxc", cgroup))),
        "wsl": "microsoft" in version or "WSL_DISTRO_NAME" in os.environ,
    }


def os_info() -> dict:
    release = read_text("/etc/os-release") or ""
    pretty = re.search(r'^PRETTY_NAME="?([^"\n]*)"?', release, re.MULTILINE)
    return {
        "system": platform.system(),
        "kernel_release": platform.release(),
        "kernel_version": platform.version(),
        "machine": platform.machine(),
        "distribution": pretty.group(1) if pretty else None,
    }


def timer_info() -> dict:
    info = {}
    for name in ("perf_counter", "monotonic"):
        clock = time.get_clock_info(name)
        info[f"python_{name}"] = {"implementation": clock.implementation,
                                  "resolution_s": clock.resolution, "monotonic": clock.monotonic}
    info["clocksource"] = read_text("/sys/devices/system/clocksource/clocksource0/current_clocksource")
    return info


def environment_overrides() -> dict:
    return {name: sanitize_env_value(name, os.environ[name]) for name in ENV_OF_INTEREST
            if name in os.environ}


def load_average() -> list | None:
    try:
        return [round(v, 2) for v in os.getloadavg()]
    except (AttributeError, OSError):
        return None


def collect(machine_label: str, tools: Tools | None = None) -> dict:
    if not LABEL_PATTERN.fullmatch(machine_label):
        raise ValueError("rótulo da máquina: 1 a 40 caracteres entre letras, dígitos, '.', '_' e '-'")
    tools = tools or Tools()
    return {
        "schema": SCHEMA,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine_label": machine_label,
        "os": os_info(),
        "cpu": cpu_info(),
        "memory": memory_info(),
        "load_average_1_5_15": load_average(),
        "virtualization": virtualization_info(),
        "timers": timer_info(),
        "tools": tool_versions(tools),
        "python_runner": {"implementation": platform.python_implementation(),
                          "version": platform.python_version()},
        "environment_overrides": environment_overrides(),
        "privacy": "hostname, usuário, endereços de rede e caminhos pessoais não são coletados",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--machine-label", required=True)
    args = parser.parse_args(argv)
    try:
        data = collect(args.machine_label)
    except ValueError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    from .cli import run_cli
    run_cli(main)
