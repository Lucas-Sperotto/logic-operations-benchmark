// bubble_bench (C++17) — implementação C++ do contrato lob-bench/1.
//
// Uso (docs/CONTRATO.md):
//   bubble_bench --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]
//   bubble_bench --info
//   bubble_bench --self-test
//
// Compilação (exemplo; perfis oficiais em bench/profiles.py):
//   g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -o build/cpp-O3/bubble_bench src/cpp/bench.cpp src/cpp/kernels.cpp
//
// Fases de cada repetição: alocação (new[] sem zerar) -> inicialização (cópia)
// -> ORDENAÇÃO (núcleo; métrica do protocolo) -> validação (std::equal com o
// oráculo) -> liberação (unique_ptr::reset). O relógio é std::chrono::steady_clock.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <new>
#include <string>
#include <vector>

#include "kernels.hpp"

namespace {

constexpr const char* kContract = "lob-bench/1";
constexpr int kExitInvalidResult = 1;
constexpr int kExitUsage = 2;
constexpr int kExitIo = 3;
constexpr long kMaxRepeat = 1000;

using Clock = std::chrono::steady_clock;
static_assert(Clock::is_steady, "o relógio precisa ser monotônico");
using KernelFn = void (*)(std::int32_t*, std::size_t);

// Barreira de compilador (ver comentário equivalente em src/c/bench.c).
inline void escape(const void* p) {
#if defined(__GNUC__) || defined(__clang__)
    __asm__ __volatile__("" : : "r"(p) : "memory");
#else
    (void)p;
#endif
}

std::int64_t elapsed_ns(Clock::time_point start, Clock::time_point end) {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(end - start).count();
}

struct Options {
    std::string kernel;
    std::string input;
    std::string output;
    long warmup = 0;
    long repetitions = 1;
};

// Erro com código de saída do contrato.
struct Failure {
    int code;
    std::string message;
};

// ---------------------------------------------------------- leitura estrita

bool is_space(int c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
}

enum class Token { Ok, Eof, Bad, Range };

// Lê o próximo token ([-]dígitos) direto do buffer do arquivo.
Token read_token(std::streambuf& in, bool allow_negative, std::int32_t limit, std::int32_t& value) {
    const int eof = std::char_traits<char>::eof();
    int c;
    do {
        c = in.sbumpc();
    } while (c != eof && is_space(c));
    if (c == eof) return Token::Eof;
    bool negative = false;
    if (c == '-' && allow_negative) {
        negative = true;
        c = in.sbumpc();
    }
    if (c == eof || c < '0' || c > '9') return Token::Bad;
    std::int64_t v = 0;
    bool too_big = false;
    while (c != eof && !is_space(c)) {
        if (c < '0' || c > '9') return Token::Bad;
        if (!too_big) {
            v = v * 10 + (c - '0');
            too_big = v > limit;
        }
        c = in.sbumpc();
    }
    if (too_big) return Token::Range;
    value = static_cast<std::int32_t>(negative ? -v : v);
    return Token::Ok;
}

std::vector<std::int32_t> load_input(const std::string& path) {
    std::ifstream file(path, std::ios::binary);
    if (!file) throw Failure{kExitIo, "não foi possível abrir " + path};
    std::streambuf& in = *file.rdbuf();
    std::int32_t n32 = 0;
    switch (read_token(in, false, lob::kMaxN, n32)) {
        case Token::Ok: break;
        case Token::Eof: throw Failure{kExitUsage, "arquivo vazio: N ausente"};
        case Token::Bad: throw Failure{kExitUsage, "N inválido"};
        case Token::Range: throw Failure{kExitUsage, "N fora do intervalo [0, 1000000]"};
    }
    const auto n = static_cast<std::size_t>(n32);
    std::vector<std::int32_t> values(n);
    for (std::size_t k = 0; k < n; ++k) {
        switch (read_token(in, true, lob::kMaxValue, values[k])) {
            case Token::Ok: break;
            case Token::Eof:
                throw Failure{kExitUsage, "esperados " + std::to_string(n) + " valores, encontrados " +
                                              std::to_string(k)};
            case Token::Bad:
                throw Failure{kExitUsage, "valor inválido na posição " + std::to_string(k + 1)};
            case Token::Range:
                throw Failure{kExitUsage, "valor fora do intervalo [-1000000, 1000000] na posição " +
                                              std::to_string(k + 1)};
        }
    }
    std::int32_t extra = 0;
    if (read_token(in, true, lob::kMaxValue, extra) != Token::Eof) {
        throw Failure{kExitUsage, "valores excedentes: esperados " + std::to_string(n)};
    }
    if (file.bad()) throw Failure{kExitIo, "falha de leitura em " + path};
    return values;
}

void write_output(const std::string& path, const std::int32_t* a, std::size_t n) {
    std::ofstream out(path, std::ios::binary);
    out << n << '\n';
    for (std::size_t k = 0; k < n; ++k) out << a[k] << '\n';
    out.close();
    if (!out) throw Failure{kExitIo, "falha ao gravar " + path};
}

// ---------------------------------------------------------------- argumentos

bool parse_count(const std::string& text, long min, long max, long& out) {
    if (text.empty()) return false;
    long v = 0;
    for (char ch : text) {
        if (ch < '0' || ch > '9') return false;
        v = v * 10 + (ch - '0');
        if (v > max) return false;
    }
    if (v < min) return false;
    out = v;
    return true;
}

Options parse_args(int argc, char** argv) {
    Options opt;
    bool seen_kernel = false, seen_input = false, seen_output = false;
    bool seen_warmup = false, seen_reps = false;
    for (int i = 1; i < argc; i += 2) {
        const std::string name = argv[i];
        if (i + 1 >= argc) throw Failure{kExitUsage, "falta o valor de " + name};
        const std::string value = argv[i + 1];
        if (name == "--kernel" && !seen_kernel) {
            if (value != "classic" && value != "fixed") {
                throw Failure{kExitUsage, "--kernel deve ser classic ou fixed"};
            }
            opt.kernel = value;
            seen_kernel = true;
        } else if (name == "--input" && !seen_input) {
            opt.input = value;
            seen_input = true;
        } else if (name == "--output" && !seen_output) {
            opt.output = value;
            seen_output = true;
        } else if (name == "--warmup" && !seen_warmup) {
            if (!parse_count(value, 0, kMaxRepeat, opt.warmup)) {
                throw Failure{kExitUsage, "--warmup deve ser inteiro em [0, 1000]"};
            }
            seen_warmup = true;
        } else if (name == "--repetitions" && !seen_reps) {
            if (!parse_count(value, 1, kMaxRepeat, opt.repetitions)) {
                throw Failure{kExitUsage, "--repetitions deve ser inteiro em [1, 1000]"};
            }
            seen_reps = true;
        } else {
            throw Failure{kExitUsage, "opção desconhecida ou repetida: " + name};
        }
    }
    if (!seen_kernel || !seen_input) throw Failure{kExitUsage, "--kernel e --input são obrigatórios"};
    return opt;
}

// ------------------------------------------------------------------ execução

int run(const Options& opt) {
    const std::vector<std::int32_t> original = load_input(opt.input);
    const std::size_t n = original.size();
    std::vector<std::int32_t> oracle = original;
    std::sort(oracle.begin(), oracle.end());  // oráculo: fora da medição

    const KernelFn kernel = opt.kernel == "fixed" ? lob::bubble_fixed : lob::bubble_classic;
    const long total = opt.warmup + opt.repetitions;
    bool any_invalid = false;

    std::cout << "phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status\n" << std::flush;
    for (long r = 0; r < total; ++r) {
        const bool warm = r < opt.warmup;
        const long rep = warm ? r + 1 : r - opt.warmup + 1;

        const auto a0 = Clock::now();  // 1. alocação (sem zerar, como malloc)
        std::unique_ptr<std::int32_t[]> work(new (std::nothrow) std::int32_t[n > 0 ? n : 1]);
        const auto a1 = Clock::now();
        if (!work) throw Failure{kExitIo, "memória insuficiente na repetição " + std::to_string(rep)};

        const auto i0 = Clock::now();  // 2. inicialização: cópia nova da mesma entrada
        std::copy(original.begin(), original.end(), work.get());
        const auto i1 = Clock::now();
        escape(work.get());

        const auto s0 = Clock::now();  // 3. ordenação: única região do protocolo
        kernel(work.get(), n);
        const auto s1 = Clock::now();
        escape(work.get());

        const auto v0 = Clock::now();  // 4. validação do vetor inteiro
        const bool valid = std::equal(oracle.begin(), oracle.end(), work.get());
        const auto v1 = Clock::now();
        any_invalid = any_invalid || !valid;

        if (!warm && rep == opt.repetitions && !opt.output.empty()) {
            write_output(opt.output, work.get(), n);  // fora de todas as fases
        }

        const auto f0 = Clock::now();  // 5. liberação
        work.reset();
        const auto f1 = Clock::now();

        std::cout << (warm ? "warmup" : "measure") << ',' << rep << ',' << elapsed_ns(a0, a1) << ','
                  << elapsed_ns(i0, i1) << ',' << elapsed_ns(s0, s1) << ',' << elapsed_ns(v0, v1) << ','
                  << elapsed_ns(f0, f1) << ',' << (valid ? "ok" : "invalid") << '\n'
                  << std::flush;
    }
    return any_invalid ? kExitInvalidResult : 0;
}

// ----------------------------------------------------------------- self-test

bool check_vector(const std::vector<std::int32_t>& v) {
    std::vector<std::int32_t> expected = v, a = v, b = v;
    std::sort(expected.begin(), expected.end());
    lob::bubble_classic(a.data(), a.size());
    lob::bubble_fixed(b.data(), b.size());
    return a == expected && b == expected;
}

bool enumerate(const std::vector<std::int32_t>& alphabet, std::size_t min_len, std::size_t max_len,
               long& count) {
    const std::size_t k = alphabet.size();
    for (std::size_t len = min_len; len <= max_len; ++len) {
        std::vector<std::size_t> digit(len, 0);
        std::vector<std::int32_t> v(len);
        for (;;) {
            for (std::size_t p = 0; p < len; ++p) v[p] = alphabet[digit[p]];
            if (!check_vector(v)) {
                std::cerr << "erro: self-test falhou para um vetor de tamanho " << len << '\n';
                return false;
            }
            ++count;
            std::size_t p = 0;  // incrementa o "odômetro" na base k
            while (p < len && ++digit[p] == k) digit[p++] = 0;
            if (p == len) break;
        }
    }
    return true;
}

int self_test() {
    long count = 0;
    const bool ok = enumerate({-1, 0, 1}, 0, 7, count) &&
                    enumerate({lob::kMinValue, -1, 0, 1, lob::kMaxValue}, 0, 5, count) &&
                    enumerate({0, 1}, 8, 12, count);
    if (!ok) return kExitInvalidResult;
    std::cout << "self-test ok: " << count << " vetores por kernel\n";
    return 0;
}

// ---------------------------------------------------------------------- info

std::string json_string(const std::string& s) {
    std::string out = "\"";
    for (const char ch : s) {
        const auto c = static_cast<unsigned char>(ch);
        if (c == '"' || c == '\\') {
            out += '\\';
            out += static_cast<char>(c);
        } else if (c < 0x20) {
            char buf[8];
            std::snprintf(buf, sizeof buf, "\\u%04x", c);
            out += buf;
        } else {
            out += static_cast<char>(c);
        }
    }
    return out + "\"";
}

int print_info() {
#if defined(__clang__)
    const char* family = "clang";
#elif defined(__GNUC__)
    const char* family = "gcc";
#else
    const char* family = "desconhecido";
#endif
#if defined(__VERSION__)
    const std::string version = __VERSION__;
#else
    const std::string version = "desconhecida";
#endif
#if defined(__OPTIMIZE__)
    const char* optimized = "true";
#else
    const char* optimized = "false";
#endif
    // Período nominal do relógio (resolução declarada, não a medida).
    const double tick_ns = 1e9 * static_cast<double>(Clock::period::num) / static_cast<double>(Clock::period::den);
    std::cout << "{\"contract\":\"" << kContract << "\",\"language\":\"C++\",\"value_type\":\"std::int32_t\","
              << "\"index_type\":\"std::size_t\",\"timer\":\"std::chrono::steady_clock\","
              << "\"timer_resolution_ns\":" << tick_ns << ",\"compiler_family\":\"" << family
              << "\",\"compiler_version\":" << json_string(version) << ",\"cplusplus\":" << __cplusplus
              << ",\"optimized\":" << optimized << "}\n";
    return 0;
}

void usage() {
    std::cerr << "uso: bubble_bench --kernel classic|fixed --input ARQ [--warmup W] "
                 "[--repetitions R] [--output ARQ]\n"
                 "     bubble_bench --info\n"
                 "     bubble_bench --self-test\n";
}

}  // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::strcmp(argv[1], "--info") == 0) return print_info();
    if (argc == 2 && std::strcmp(argv[1], "--self-test") == 0) return self_test();
    if (argc < 2) {
        usage();
        return kExitUsage;
    }
    Options opt;
    try {
        opt = parse_args(argc, argv);
    } catch (const Failure& failure) {
        std::cerr << "erro: " << failure.message << '\n';
        usage();
        return failure.code;
    }
    try {
        return run(opt);
    } catch (const Failure& failure) {
        std::cerr << "erro: " << failure.message << '\n';
        return failure.code;
    } catch (const std::bad_alloc&) {
        std::cerr << "erro: memória insuficiente\n";
        return kExitIo;
    }
}
