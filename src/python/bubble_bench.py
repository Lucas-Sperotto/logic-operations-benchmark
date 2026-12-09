"""bubble_bench (Python 3.10+) — implementação Python do contrato lob-bench/1.

Uso (docs/CONTRATO.md):
    python3 src/python/bubble_bench.py --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]
    python3 src/python/bubble_bench.py --info
    python3 src/python/bubble_bench.py --self-test

Arquivo autocontido de propósito: assim como nas outras linguagens, as regras do
contrato são reimplementadas aqui (sem importar bench/) e os testes cruzados
conferem que todas as implementações se comportam igual.

Fases de cada repetição: alocação ([0] * n) -> inicialização (work[:] = original)
-> ORDENAÇÃO (métrica do protocolo) -> validação (work == oracle) -> liberação
(del work; no CPython a lista é liberada pela contagem de referências).
Relógio: time.perf_counter_ns(). Os valores são int do Python (precisão
arbitrária), não int32: diferença de representação documentada na metodologia.
"""
import itertools
import json
import platform
import sys
import time

CONTRACT = "lob-bench/1"
MIN_VALUE, MAX_VALUE, MAX_N = -1_000_000, 1_000_000, 1_000_000
EXIT_INVALID_RESULT, EXIT_USAGE, EXIT_IO = 1, 2, 3
MAX_REPEAT = 1000
SPACES = frozenset(b" \t\n\r\x0b\x0c")
DIGITS = frozenset(b"0123456789")
USAGE = ("uso: python3 src/python/bubble_bench.py --kernel classic|fixed --input ARQ "
         "[--warmup W] [--repetitions R] [--output ARQ]\n"
         "     python3 src/python/bubble_bench.py --info | --self-test")


class Failure(Exception):
    """Erro com código de saída do contrato."""

    def __init__(self, code, message, show_usage=False):
        super().__init__(message)
        self.code = code
        self.show_usage = show_usage


# ----------------------------------------------------------------- núcleos

def classic(a):
    """Troca condicional: escreve somente quando a[j] > a[j+1]."""
    for i in range(len(a) - 1):
        for j in range(len(a) - i - 1):
            x, y = a[j], a[j + 1]
            if x > y:
                a[j] = y
                a[j + 1] = x


def fixed(a):
    """Comparação-troca aritmética: duas escritas por par.

    int(x > y) segue operacoes.md; em Python, bool já é subclasse de int, e a
    chamada a int() tem custo próprio (decisão registrada na auditoria).
    """
    for i in range(len(a) - 1):
        for j in range(len(a) - i - 1):
            x, y = a[j], a[j + 1]
            b = int(x > y)
            d = (y - x) * b
            a[j] = x + d
            a[j + 1] = y - d


KERNELS = {"classic": classic, "fixed": fixed}


# --------------------------------------------------------- leitura estrita

def _token_value(token, allow_negative, limit):
    """Valida um token [-]dígitos; devolve (status, valor) como nas outras linguagens."""
    negative = allow_negative and token[:1] == b"-"
    digits = token[1:] if negative else token
    if not digits or any(c not in DIGITS for c in digits):
        return "bad", 0
    digits = digits.lstrip(b"0") or b"0"
    if len(digits) > 7:
        return "range", 0
    value = int(digits)
    if value > limit:
        return "range", 0
    return "ok", -value if negative else value


def load_input(path):
    try:
        with open(path, "rb") as stream:
            data = stream.read()
    except OSError as exc:
        raise Failure(EXIT_IO, f"não foi possível abrir {path}: {exc.strerror}") from None
    tokens = data.split()  # separa exatamente por espaço, \t, \n, \r, \v e \f (ASCII)
    if not tokens:
        raise Failure(EXIT_USAGE, "arquivo vazio: N ausente")
    status, n = _token_value(tokens[0], False, MAX_N)
    if status == "bad":
        raise Failure(EXIT_USAGE, "N inválido")
    if status == "range":
        raise Failure(EXIT_USAGE, f"N fora do intervalo [0, {MAX_N}]")
    values = []
    for position, token in enumerate(tokens[1:n + 1], start=1):
        status, value = _token_value(token, True, MAX_VALUE)
        if status == "bad":
            raise Failure(EXIT_USAGE, f"valor inválido na posição {position}")
        if status == "range":
            raise Failure(EXIT_USAGE, f"valor fora do intervalo [{MIN_VALUE}, {MAX_VALUE}] na posição {position}")
        values.append(value)
    if len(values) < n:
        raise Failure(EXIT_USAGE, f"esperados {n} valores, encontrados {len(values)}")
    if len(tokens) - 1 > n:
        raise Failure(EXIT_USAGE, f"valores excedentes: esperados {n}")
    return values


def write_output(path, values):
    try:
        with open(path, "wb") as stream:
            stream.write(("\n".join([str(len(values)), *map(str, values)]) + "\n").encode("ascii"))
    except OSError as exc:
        raise Failure(EXIT_IO, f"falha ao gravar {path}: {exc.strerror}") from None


# -------------------------------------------------------------- argumentos

def parse_count(text, low, high):
    """Inteiro ASCII em [low, high]; zeros à esquerda são aceitos, como nas outras linguagens."""
    if not text or any(c not in "0123456789" for c in text):
        return None
    digits = text.lstrip("0") or "0"
    if len(digits) > 9:
        return None
    value = int(digits)
    return value if low <= value <= high else None


def parse_args(args):
    """Mesmas regras das outras linguagens: pares "--nome valor", sem repetição."""
    options = {"warmup": 0, "repetitions": 1, "output": None}
    seen = set()
    for i in range(0, len(args), 2):
        name = args[i]
        if i + 1 >= len(args):
            raise Failure(EXIT_USAGE, f"falta o valor de {name}", True)
        value = args[i + 1]
        if name in seen or name not in ("--kernel", "--input", "--output", "--warmup", "--repetitions"):
            raise Failure(EXIT_USAGE, f"opção desconhecida ou repetida: {name}", True)
        seen.add(name)
        if name == "--kernel":
            if value not in KERNELS:
                raise Failure(EXIT_USAGE, "--kernel deve ser classic ou fixed", True)
            options["kernel"] = value
        elif name in ("--input", "--output"):
            options[name[2:]] = value
        elif name == "--warmup":
            options["warmup"] = parse_count(value, 0, MAX_REPEAT)
            if options["warmup"] is None:
                raise Failure(EXIT_USAGE, f"--warmup deve ser inteiro em [0, {MAX_REPEAT}]", True)
        else:
            options["repetitions"] = parse_count(value, 1, MAX_REPEAT)
            if options["repetitions"] is None:
                raise Failure(EXIT_USAGE, f"--repetitions deve ser inteiro em [1, {MAX_REPEAT}]", True)
    if "kernel" not in options or "input" not in options:
        raise Failure(EXIT_USAGE, "--kernel e --input são obrigatórios", True)
    return options


# ---------------------------------------------------------------- execução

def emit(line):
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def run(options):
    original = load_input(options["input"])
    n = len(original)
    oracle = sorted(original)  # oráculo: fora da medição
    kernel = KERNELS[options["kernel"]]
    warmup, repetitions = options["warmup"], options["repetitions"]
    clock = time.perf_counter_ns
    any_invalid = False

    emit("phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status")
    for r in range(warmup + repetitions):
        warm = r < warmup
        rep = r + 1 if warm else r - warmup + 1

        a0 = clock()  # 1. alocação
        work = [0] * n
        a1 = clock()

        i0 = clock()  # 2. inicialização: cópia nova da mesma entrada
        work[:] = original
        i1 = clock()

        s0 = clock()  # 3. ordenação: única região do protocolo
        kernel(work)
        s1 = clock()

        v0 = clock()  # 4. validação do vetor inteiro
        valid = work == oracle
        v1 = clock()
        any_invalid = any_invalid or not valid

        if not warm and rep == repetitions and options["output"] is not None:
            write_output(options["output"], work)  # fora de todas as fases

        f0 = clock()  # 5. liberação (contagem de referências do CPython)
        del work
        f1 = clock()

        emit(f"{'warmup' if warm else 'measure'},{rep},{a1 - a0},{i1 - i0},{s1 - s0},"
             f"{v1 - v0},{f1 - f0},{'ok' if valid else 'invalid'}")
    return EXIT_INVALID_RESULT if any_invalid else 0


# --------------------------------------------------------------- self-test

def self_test():
    """Mesma enumeração das outras linguagens (15122 vetores por kernel)."""
    plan = (((-1, 0, 1), range(0, 8)),
            ((MIN_VALUE, -1, 0, 1, MAX_VALUE), range(0, 6)),
            ((0, 1), range(8, 13)))
    count = 0
    for alphabet, lengths in plan:
        for length in lengths:
            for values in itertools.product(alphabet, repeat=length):
                expected = sorted(values)
                for kernel in (classic, fixed):
                    a = list(values)
                    kernel(a)
                    if a != expected:
                        print(f"erro: self-test falhou para um vetor de tamanho {length}", file=sys.stderr)
                        return EXIT_INVALID_RESULT
                count += 1
    emit(f"self-test ok: {count} vetores por kernel")
    return 0


# -------------------------------------------------------------------- info

def print_info():
    clock = time.get_clock_info("perf_counter")
    emit(json.dumps({
        "contract": CONTRACT,
        "language": "Python",
        "value_type": "int (precisão arbitrária)",
        "index_type": "int",
        "timer": "time.perf_counter_ns",
        "timer_resolution_ns": round(clock.resolution * 1e9, 3),
        "timer_implementation": clock.implementation,
        "timer_monotonic": clock.monotonic,
        "implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "optimize_flag": sys.flags.optimize,
        "optimized": None,
    }, ensure_ascii=False, separators=(",", ":")))
    return 0


def main(args):
    try:
        if args == ["--info"]:
            return print_info()
        if args == ["--self-test"]:
            return self_test()
        if not args:
            raise Failure(EXIT_USAGE, "nenhum argumento", True)
        return run(parse_args(args))
    except Failure as failure:
        print(f"erro: {failure}", file=sys.stderr)
        if failure.show_usage:
            print(USAGE, file=sys.stderr)
        return failure.code
    except MemoryError:
        print("erro: memória insuficiente", file=sys.stderr)
        return EXIT_IO


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
