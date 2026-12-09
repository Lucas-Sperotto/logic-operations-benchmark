#!/usr/bin/env bash
# Verificação de qualidade de C e C++ — SEPARADA da medição (AGENTS.md).
#
# Uso (na raiz do repositório):
#   bash scripts/check_c_cpp.sh            # resultados em build/checks/
#
# O que faz:
#   1. compila com avisos extras tratados como erro (-Werror), em gcc e clang;
#   2. compila com AddressSanitizer + UndefinedBehaviorSanitizer e executa o
#      self-test, entradas válidas (N = 0, 1, 2, 17, 100) e inválidas;
#   3. se o valgrind existir, roda o memcheck nos binários -O0 sem sanitizers.
# Nenhum binário daqui é usado para medir tempo: sanitizers mudam o desempenho.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$ROOT/build/checks}"
cd "$ROOT"
rm -rf "$OUT"
mkdir -p "$OUT"

C_WARN=(-std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow
        -Wstrict-prototypes -Wmissing-prototypes -Wcast-qual -Wformat=2 -Wundef -Werror)
CXX_WARN=(-std=c++17 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow
          -Wold-style-cast -Wcast-qual -Wformat=2 -Wundef -Werror)
SAN=(-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all)

# Códigos de saída próprios dos sanitizers, para não confundir com os do contrato.
export ASAN_OPTIONS="exitcode=99:detect_leaks=1"
export UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1:exitcode=98"

failures=0
note() { printf '== %s\n' "$*"; }
fail() { printf 'FALHOU: %s\n' "$*"; failures=$((failures + 1)); }
have() { command -v "$1" >/dev/null 2>&1; }

# Entradas de teste geradas pelo gerador oficial e arquivos inválidos.
python3 -m bench.inputs generate --out-dir "$OUT/inputs" --sizes 0,1,2,17,100 --seeds 42 >/dev/null
printf '' > "$OUT/inputs/bad-empty.txt"
printf '2\n1\n' > "$OUT/inputs/bad-short.txt"
printf '1\n1000001\n' > "$OUT/inputs/bad-range.txt"
printf '1\n+5\n' > "$OUT/inputs/bad-plus.txt"
printf '3\n1 x 2\n' > "$OUT/inputs/bad-token.txt"

# Executa um binário e confere o código de saída esperado e a ausência de relatórios.
expect() { # expect <código> <log> <comando...>
  local want="$1" log="$2"; shift 2
  local got=0
  "$@" >"$log.out" 2>"$log.err" || got=$?
  if [[ "$got" != "$want" ]] || grep -qE 'runtime error|AddressSanitizer|LeakSanitizer' "$log.err"; then
    fail "$(basename "$log"): esperado $want, obtido $got (ver $log.err)"
  fi
}

# Alguns sistemas têm o compilador, mas não as bibliotecas dos sanitizers
# (ex.: clang sem o pacote libclang-rt-dev). Isso é limitação do ambiente,
# não falha do código: a verificação é pulada com aviso.
can_sanitize() { # can_sanitize <compilador> <extensão>
  local probe="$OUT/probe.$2"
  printf 'int main(void){return 0;}\n' > "$probe"
  "$1" "${SAN[@]}" -o "$OUT/probe-$1" "$probe" >/dev/null 2>&1
}

exercise() { # exercise <rótulo> <binário>
  local label="$1" bin="$2" input base kernel
  expect 0 "$OUT/$label-selftest" "$bin" --self-test
  for input in "$OUT"/inputs/*-n*.txt; do
    base="$(basename "$input" .txt)"
    for kernel in classic fixed; do
      expect 0 "$OUT/$label-$base-$kernel" "$bin" --kernel "$kernel" --input "$input" \
        --warmup 1 --repetitions 2 --output "$OUT/$label-$base-$kernel.sorted"
    done
  done
  for input in "$OUT"/inputs/bad-*.txt; do
    expect 2 "$OUT/$label-$(basename "$input" .txt)" "$bin" --kernel fixed --input "$input"
  done
}

for cc in gcc clang; do
  if have "$cc"; then
    note "$cc: C com avisos como erro"
    "$cc" "${C_WARN[@]}" -o "$OUT/c-warn-$cc" src/c/bench.c src/c/kernels.c || fail "$cc avisos (C)"
    if ! can_sanitize "$cc" c; then
      note "AVISO: $cc não consegue ligar ASan/UBSan neste sistema: pulado"
    elif note "$cc: C com ASan + UBSan" && "$cc" -std=c11 "${SAN[@]}" -o "$OUT/c-san-$cc" src/c/bench.c src/c/kernels.c; then
      exercise "c-san-$cc" "$OUT/c-san-$cc"
    else
      fail "$cc sanitizers (C)"
    fi
  else
    note "$cc ausente: pulado"
  fi
done

for cxx in g++ clang++; do
  if have "$cxx"; then
    note "$cxx: C++ com avisos como erro"
    "$cxx" "${CXX_WARN[@]}" -o "$OUT/cpp-warn-$cxx" src/cpp/bench.cpp src/cpp/kernels.cpp || fail "$cxx avisos (C++)"
    if ! can_sanitize "$cxx" cpp; then
      note "AVISO: $cxx não consegue ligar ASan/UBSan neste sistema: pulado"
    elif note "$cxx: C++ com ASan + UBSan" && "$cxx" -std=c++17 "${SAN[@]}" -o "$OUT/cpp-san-$cxx" src/cpp/bench.cpp src/cpp/kernels.cpp; then
      exercise "cpp-san-$cxx" "$OUT/cpp-san-$cxx"
    else
      fail "$cxx sanitizers (C++)"
    fi
  else
    note "$cxx ausente: pulado"
  fi
done

if have valgrind && have gcc && have g++; then
  note "valgrind memcheck (-O0, sem sanitizers)"
  gcc -std=c11 -O0 -g -o "$OUT/c-O0-vg" src/c/bench.c src/c/kernels.c
  g++ -std=c++17 -O0 -g -o "$OUT/cpp-O0-vg" src/cpp/bench.cpp src/cpp/kernels.cpp
  for bin in c-O0-vg cpp-O0-vg; do
    for input in random-n100-s42 ascending-n0 bad-token; do
      want=0; [[ "$input" == bad-* ]] && want=2
      expect "$want" "$OUT/vg-$bin-$input" valgrind --quiet --error-exitcode=97 --leak-check=full \
        "$OUT/$bin" --kernel fixed --input "$OUT/inputs/$input.txt" --repetitions 2
    done
  done
else
  note "valgrind indisponível: pulado"
fi

if [[ "$failures" -eq 0 ]]; then
  echo "RESULTADO: todas as verificações passaram (registros em ${OUT#"$ROOT"/})"
else
  echo "RESULTADO: $failures verificação(ões) falharam (registros em ${OUT#"$ROOT"/})"
  exit 1
fi
