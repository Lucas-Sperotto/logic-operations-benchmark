/*
 * bubble_bench (C11 + POSIX) — implementação C do contrato lob-bench/1.
 *
 * Uso (docs/CONTRATO.md):
 *   bubble_bench --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]
 *   bubble_bench --info
 *   bubble_bench --self-test
 *
 * Compilação (exemplo; perfis oficiais em bench/profiles.py):
 *   gcc -std=c11 -O3 -Wall -Wextra -Wpedantic -o build/c-O3/bubble_bench src/c/bench.c src/c/kernels.c
 *
 * Cada repetição passa por fases separadas, cada uma cronometrada à parte:
 *   alocação (malloc) -> inicialização (memcpy do original) -> ORDENAÇÃO (núcleo)
 *   -> validação (memcmp com o oráculo) -> liberação (free).
 * Somente sort_ns é a métrica do protocolo; as demais são auxiliares.
 *
 * Plataformas: Linux, WSL e demais sistemas POSIX com clock_gettime. Windows
 * nativo não é suportado nesta versão (use WSL).
 */
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "kernels.h"

#define CONTRACT_VERSION "lob-bench/1"
#define EXIT_INVALID_RESULT 1
#define EXIT_USAGE 2
#define EXIT_IO 3
#define MAX_REPEAT 1000L

/*
 * Barreira de compilador: obriga o vetor a existir na memória neste ponto e
 * impede que o compilador mova cópia/validação para dentro da região medida.
 * Técnica usada por bibliotecas de benchmark (ex.: Google Benchmark).
 */
#if defined(__GNUC__) || defined(__clang__)
#define LOB_ESCAPE(ptr) __asm__ __volatile__("" : : "r"(ptr) : "memory")
#else
#define LOB_ESCAPE(ptr) ((void)(ptr))
#endif

typedef void (*kernel_fn)(int32_t *, size_t);

typedef struct {
    const char *kernel;
    const char *input;
    const char *output;
    long warmup;
    long repetitions;
} options;

/* ---------------------------------------------------------------- relógio */

static int64_t now_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        fprintf(stderr, "erro: clock_gettime falhou: %s\n", strerror(errno));
        exit(EXIT_IO);
    }
    return (int64_t)ts.tv_sec * INT64_C(1000000000) + (int64_t)ts.tv_nsec;
}

/* ------------------------------------------------------- leitura estrita */

static int is_space(int c)
{
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
}

enum token_result { TOKEN_OK, TOKEN_EOF, TOKEN_BAD, TOKEN_RANGE };

/*
 * Lê o próximo token ([-]dígitos). Zeros à esquerda são aceitos; o valor é
 * acumulado em 64 bits e marcado como fora do intervalo assim que passa de
 * limit, sem risco de estouro mesmo com milhares de dígitos.
 */
static enum token_result read_token(FILE *f, int allow_negative, int32_t limit, int32_t *value)
{
    int c;
    do {
        c = getc(f);
    } while (c != EOF && is_space(c));
    if (c == EOF) {
        return TOKEN_EOF;
    }
    int negative = 0;
    if (c == '-' && allow_negative) {
        negative = 1;
        c = getc(f);
    }
    if (c == EOF || c < '0' || c > '9') {
        return TOKEN_BAD;
    }
    int64_t v = 0;
    int too_big = 0;
    while (c != EOF && !is_space(c)) {
        if (c < '0' || c > '9') {
            return TOKEN_BAD;
        }
        if (!too_big) {
            v = v * 10 + (c - '0');
            too_big = v > limit;
        }
        c = getc(f);
    }
    if (too_big) {
        return TOKEN_RANGE;
    }
    *value = (int32_t)(negative ? -v : v);
    return TOKEN_OK;
}

/*
 * Carrega o vetor; devolve 0 ou um código de saída (EXIT_USAGE / EXIT_IO).
 * "goto done" é o padrão usual em C para liberar recursos em um único ponto.
 */
static int load_input(const char *path, int32_t **values, size_t *count)
{
    FILE *f = fopen(path, "rb");
    if (f == NULL) {
        fprintf(stderr, "erro: não foi possível abrir %s: %s\n", path, strerror(errno));
        return EXIT_IO;
    }
    int rc = 0;
    int32_t *data = NULL;
    int32_t n32 = 0;
    enum token_result r = read_token(f, 0, LOB_MAX_N, &n32);
    if (r != TOKEN_OK) {
        fprintf(stderr, "erro: %s\n", r == TOKEN_EOF ? "arquivo vazio: N ausente"
                                       : r == TOKEN_BAD ? "N inválido"
                                                        : "N fora do intervalo [0, 1000000]");
        rc = EXIT_USAGE;
        goto done;
    }
    size_t n = (size_t)n32;
    data = malloc((n > 0 ? n : 1) * sizeof *data);
    if (data == NULL) {
        fprintf(stderr, "erro: memória insuficiente para %zu valores\n", n);
        rc = EXIT_IO;
        goto done;
    }
    for (size_t k = 0; k < n; k++) {
        r = read_token(f, 1, LOB_MAX_VALUE, &data[k]);
        if (r == TOKEN_EOF) {
            fprintf(stderr, "erro: esperados %zu valores, encontrados %zu\n", n, k);
        } else if (r == TOKEN_BAD) {
            fprintf(stderr, "erro: valor inválido na posição %zu\n", k + 1);
        } else if (r == TOKEN_RANGE) {
            fprintf(stderr, "erro: valor fora do intervalo [-1000000, 1000000] na posição %zu\n", k + 1);
        }
        if (r != TOKEN_OK) {
            rc = EXIT_USAGE;
            goto done;
        }
    }
    int32_t extra;
    if (read_token(f, 1, LOB_MAX_VALUE, &extra) != TOKEN_EOF) {
        fprintf(stderr, "erro: valores excedentes: esperados %zu\n", n);
        rc = EXIT_USAGE;
        goto done;
    }
    if (ferror(f)) {
        fprintf(stderr, "erro: falha de leitura em %s\n", path);
        rc = EXIT_IO;
        goto done;
    }
    *values = data;
    *count = n;
    data = NULL;
done:
    free(data);
    fclose(f);
    return rc;
}

static int write_output(const char *path, const int32_t *a, size_t n)
{
    FILE *f = fopen(path, "wb");
    if (f == NULL) {
        fprintf(stderr, "erro: não foi possível criar %s: %s\n", path, strerror(errno));
        return EXIT_IO;
    }
    int ok = fprintf(f, "%zu\n", n) > 0;
    for (size_t k = 0; ok && k < n; k++) {
        ok = fprintf(f, "%" PRId32 "\n", a[k]) > 0;
    }
    if (fclose(f) != 0 || !ok) {
        fprintf(stderr, "erro: falha ao gravar %s\n", path);
        return EXIT_IO;
    }
    return 0;
}

/* ------------------------------------------------------------- argumentos */

static void usage(void)
{
    fprintf(stderr,
            "uso: bubble_bench --kernel classic|fixed --input ARQ [--warmup W] "
            "[--repetitions R] [--output ARQ]\n"
            "     bubble_bench --info\n"
            "     bubble_bench --self-test\n");
}

/* Aceita somente dígitos ASCII e valores em [min, max]. */
static int parse_count(const char *text, long min, long max, long *out)
{
    long v = 0;
    if (*text == '\0') {
        return 0;
    }
    for (const char *p = text; *p != '\0'; p++) {
        if (*p < '0' || *p > '9') {
            return 0;
        }
        v = v * 10 + (*p - '0');
        if (v > max) {
            return 0;
        }
    }
    if (v < min) {
        return 0;
    }
    *out = v;
    return 1;
}

static int parse_args(int argc, char **argv, options *opt)
{
    int seen_warmup = 0, seen_reps = 0;
    opt->kernel = opt->input = opt->output = NULL;
    opt->warmup = 0;
    opt->repetitions = 1;
    for (int i = 1; i < argc; i += 2) {
        const char *name = argv[i];
        if (i + 1 >= argc) {
            fprintf(stderr, "erro: falta o valor de %s\n", name);
            return EXIT_USAGE;
        }
        const char *value = argv[i + 1];
        if (strcmp(name, "--kernel") == 0 && opt->kernel == NULL) {
            if (strcmp(value, "classic") != 0 && strcmp(value, "fixed") != 0) {
                fprintf(stderr, "erro: --kernel deve ser classic ou fixed\n");
                return EXIT_USAGE;
            }
            opt->kernel = value;
        } else if (strcmp(name, "--input") == 0 && opt->input == NULL) {
            opt->input = value;
        } else if (strcmp(name, "--output") == 0 && opt->output == NULL) {
            opt->output = value;
        } else if (strcmp(name, "--warmup") == 0 && !seen_warmup) {
            if (!parse_count(value, 0, MAX_REPEAT, &opt->warmup)) {
                fprintf(stderr, "erro: --warmup deve ser inteiro em [0, %ld]\n", MAX_REPEAT);
                return EXIT_USAGE;
            }
            seen_warmup = 1;
        } else if (strcmp(name, "--repetitions") == 0 && !seen_reps) {
            if (!parse_count(value, 1, MAX_REPEAT, &opt->repetitions)) {
                fprintf(stderr, "erro: --repetitions deve ser inteiro em [1, %ld]\n", MAX_REPEAT);
                return EXIT_USAGE;
            }
            seen_reps = 1;
        } else {
            fprintf(stderr, "erro: opção desconhecida ou repetida: %s\n", name);
            return EXIT_USAGE;
        }
    }
    if (opt->kernel == NULL || opt->input == NULL) {
        fprintf(stderr, "erro: --kernel e --input são obrigatórios\n");
        return EXIT_USAGE;
    }
    return 0;
}

/* ---------------------------------------------------------------- oráculo */

static int compare_int32(const void *pa, const void *pb)
{
    int32_t a = *(const int32_t *)pa;
    int32_t b = *(const int32_t *)pb;
    return (a > b) - (a < b); /* evita a - b, que poderia estourar */
}

/* --------------------------------------------------------------- execução */

static int run(const options *opt)
{
    int32_t *original = NULL;
    size_t n = 0;
    int rc = load_input(opt->input, &original, &n);
    if (rc != 0) {
        return rc;
    }
    size_t bytes = n * sizeof *original;
    int32_t *oracle = malloc(bytes > 0 ? bytes : 1);
    if (oracle == NULL) {
        fprintf(stderr, "erro: memória insuficiente para o oráculo\n");
        free(original);
        return EXIT_IO;
    }
    memcpy(oracle, original, bytes);
    qsort(oracle, n, sizeof *oracle, compare_int32); /* oráculo: fora da medição */

    kernel_fn kernel = strcmp(opt->kernel, "fixed") == 0 ? bubble_fixed : bubble_classic;
    long total = opt->warmup + opt->repetitions;
    int any_invalid = 0;

    printf("phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status\n");
    fflush(stdout);
    for (long r = 0; r < total && rc == 0; r++) {
        int warm = r < opt->warmup;
        long rep = warm ? r + 1 : r - opt->warmup + 1;

        int64_t a0 = now_ns(); /* 1. alocação */
        int32_t *work = malloc(bytes > 0 ? bytes : 1);
        int64_t a1 = now_ns();
        if (work == NULL) {
            fprintf(stderr, "erro: memória insuficiente na repetição %ld\n", rep);
            rc = EXIT_IO;
            break;
        }
        int64_t i0 = now_ns(); /* 2. inicialização: cópia nova da mesma entrada */
        memcpy(work, original, bytes);
        int64_t i1 = now_ns();
        LOB_ESCAPE(work);

        int64_t s0 = now_ns(); /* 3. ordenação: única região do protocolo */
        kernel(work, n);
        int64_t s1 = now_ns();
        LOB_ESCAPE(work);

        int64_t v0 = now_ns(); /* 4. validação do vetor inteiro contra o oráculo */
        int valid = memcmp(work, oracle, bytes) == 0;
        int64_t v1 = now_ns();
        any_invalid |= !valid;

        if (!warm && rep == opt->repetitions && opt->output != NULL) {
            rc = write_output(opt->output, work, n); /* fora de todas as fases */
            if (rc != 0) {
                free(work);
                break;
            }
        }

        int64_t f0 = now_ns(); /* 5. liberação */
        free(work);
        int64_t f1 = now_ns();

        printf("%s,%ld,%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 ",%" PRId64 ",%s\n",
               warm ? "warmup" : "measure", rep, a1 - a0, i1 - i0, s1 - s0, v1 - v0, f1 - f0,
               valid ? "ok" : "invalid");
        fflush(stdout); /* o runner recupera linhas já emitidas mesmo após timeout */
    }
    free(oracle);
    free(original);
    if (rc != 0) {
        return rc;
    }
    return any_invalid ? EXIT_INVALID_RESULT : 0;
}

/* -------------------------------------------------------------- self-test */

/* Ordena v com os dois núcleos e compara com o oráculo (qsort). */
static int check_vector(const int32_t *v, size_t n)
{
    int32_t expected[16], a[16], b[16];
    memcpy(expected, v, n * sizeof *v);
    qsort(expected, n, sizeof *v, compare_int32);
    memcpy(a, v, n * sizeof *v);
    memcpy(b, v, n * sizeof *v);
    bubble_classic(a, n);
    bubble_fixed(b, n);
    return memcmp(a, expected, n * sizeof *v) == 0 && memcmp(b, expected, n * sizeof *v) == 0;
}

/* Todos os vetores com comprimento em [min_len, max_len] sobre o alfabeto dado. */
static int enumerate(const int32_t *alphabet, size_t k, size_t min_len, size_t max_len, long *count)
{
    int32_t v[16];
    size_t digit[16];
    for (size_t len = min_len; len <= max_len; len++) {
        memset(digit, 0, sizeof digit);
        for (;;) {
            for (size_t p = 0; p < len; p++) {
                v[p] = alphabet[digit[p]];
            }
            if (!check_vector(v, len)) {
                fprintf(stderr, "erro: self-test falhou para um vetor de tamanho %zu\n", len);
                return 0;
            }
            (*count)++;
            size_t p = 0; /* incrementa o "odômetro" na base k */
            while (p < len && ++digit[p] == k) {
                digit[p++] = 0;
            }
            if (p == len) {
                break;
            }
        }
    }
    return 1;
}

static int self_test(void)
{
    static const int32_t small[] = {-1, 0, 1};
    static const int32_t extremes[] = {LOB_MIN_VALUE, -1, 0, 1, LOB_MAX_VALUE};
    static const int32_t binary[] = {0, 1};
    long count = 0;
    if (!enumerate(small, 3, 0, 7, &count) || !enumerate(extremes, 5, 0, 5, &count)
        || !enumerate(binary, 2, 8, 12, &count)) {
        return EXIT_INVALID_RESULT;
    }
    printf("self-test ok: %ld vetores por kernel\n", count);
    return 0;
}

/* ------------------------------------------------------------------- info */

static void print_json_string(const char *s)
{
    putchar('"');
    for (; *s != '\0'; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') {
            printf("\\%c", c);
        } else if (c < 0x20) {
            printf("\\u%04x", c);
        } else {
            putchar(c);
        }
    }
    putchar('"');
}

static int print_info(void)
{
    struct timespec res;
    long long resolution = -1;
    if (clock_getres(CLOCK_MONOTONIC, &res) == 0) {
        resolution = (long long)res.tv_sec * 1000000000LL + (long long)res.tv_nsec;
    }
#if defined(__clang__)
    const char *family = "clang";
#elif defined(__GNUC__)
    const char *family = "gcc";
#else
    const char *family = "desconhecido";
#endif
#if defined(__VERSION__)
    const char *version = __VERSION__;
#else
    const char *version = "desconhecida";
#endif
#if defined(__OPTIMIZE__)
    const char *optimized = "true";
#else
    const char *optimized = "false";
#endif
    printf("{\"contract\":\"%s\",\"language\":\"C\",\"value_type\":\"int32_t\","
           "\"index_type\":\"size_t\",\"timer\":\"clock_gettime(CLOCK_MONOTONIC)\","
           "\"timer_resolution_ns\":%lld,\"compiler_family\":\"%s\",\"compiler_version\":",
           CONTRACT_VERSION, resolution, family);
    print_json_string(version);
    printf(",\"c_standard\":%ld,\"optimized\":%s}\n", (long)__STDC_VERSION__, optimized);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--info") == 0) {
        return print_info();
    }
    if (argc == 2 && strcmp(argv[1], "--self-test") == 0) {
        return self_test();
    }
    if (argc < 2) {
        usage();
        return EXIT_USAGE;
    }
    options opt;
    int rc = parse_args(argc, argv, &opt);
    if (rc != 0) {
        usage();
        return rc;
    }
    return run(&opt);
}
