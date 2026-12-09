# Contrato das implementações — `lob-bench/1`

Este documento é a especificação comum de todos os programas de benchmark
(`src/c`, `src/cpp`, `src/java`, `src/python` e, como extensão experimental,
`src/rust`). Cada linguagem reimplementa as mesmas regras de forma
independente; `tests/test_cross_language.py` confere que todas aceitam,
rejeitam e produzem exatamente as mesmas coisas. A referência em Python das
regras de entrada está em `bench/contract.py`.

## 1. Linha de comando

```text
bubble_bench --kernel classic|fixed --input ARQ [--warmup W] [--repetitions R] [--output ARQ]
bubble_bench --info
bubble_bench --self-test
```

| Opção | Obrigatória | Regra |
|---|---|---|
| `--kernel` | sim | `classic` ou `fixed` (minúsculas) |
| `--input` | sim | caminho de um arquivo de vetor (seção 2) |
| `--warmup` | não (padrão 0) | inteiro em [0, 1000]; repetições de aquecimento, também validadas |
| `--repetitions` | não (padrão 1) | inteiro em [1, 1000]; repetições medidas |
| `--output` | não | grava o vetor ordenado da última repetição medida, na forma canônica |
| `--info` | sozinha | imprime um objeto JSON com linguagem, tipos, relógio e compilador/runtime |
| `--self-test` | sozinha | testa os dois núcleos em 15122 vetores e imprime `self-test ok: 15122 vetores por kernel` |

Opções vêm sempre como dois argumentos separados (`--kernel fixed`, nunca
`--kernel=fixed`); opção desconhecida ou repetida é erro. Como executar cada
linguagem: `run_prefix` em `bench/profiles.py` (ex.: Java usa
`java -cp build/java BubbleBench ...`).

## 2. Arquivo de vetor

```text
5
3
-1
2
2
1000000
```

- Texto ASCII. O primeiro token é **N**, só dígitos, com `0 <= N <= 1.000.000`.
- Seguem **exatamente N** inteiros: `-` opcional e dígitos ASCII, no domínio
  **[-1.000.000, 1.000.000]**. Zeros à esquerda são aceitos (`007` = 7; `-0` = 0).
- Separadores: espaço, tabulação, `\n`, `\r`, `\v`, `\f` (aceita CRLF do Windows).
- Rejeitados (código 2): arquivo vazio, `+5`, `1.0`, `1e3`, `0x10`, `--1`, `-`,
  `5-`, vírgula, valores fora do domínio, N incompatível com a quantidade de
  valores, BOM UTF-8, dígitos não ASCII, byte nulo. A lista completa usada nos
  testes está em `tests/test_contract.py`.
- **Forma canônica** (escrita por `--output` e pelo gerador): N na primeira linha e
  um valor por linha, sem zeros à esquerda, com `\n` final. Para N = 0: `0\n`.

Por que o domínio [-10⁶, 10⁶]? No FIXED, `y - x` fica em [-2·10⁶, 2·10⁶], muito
abaixo do limite de `int32`. O limite exato para inteiros de 32 bits seria
|v| ≤ 2³⁰ − 1 (ver `operacoes.md`); o domínio menor é uma escolha conservadora
do projeto.

## 3. Saída padrão (modo de execução)

CSV com cabeçalho fixo e uma linha por repetição, esvaziando o buffer a cada
linha (assim o runner recupera o que já foi medido mesmo após um timeout):

```csv
phase,repetition,alloc_ns,init_ns,sort_ns,validate_ns,free_ns,status
warmup,1,159,52,127,55,58,ok
measure,1,40,34,64,36,49,ok
```

| Campo | Significado |
|---|---|
| `phase` | `warmup` (aquecimento) ou `measure` (repetição medida) |
| `repetition` | 1, 2, ... dentro de cada fase |
| `sort_ns` | **métrica do protocolo**: tempo somente do núcleo, em ns, relógio monotônico |
| `alloc_ns`, `init_ns`, `validate_ns`, `free_ns` | fases auxiliares (seção 5); vazio quando não se aplicam |
| `status` | `ok` (vetor igual ao oráculo) ou `invalid` |

Mensagens de erro vão para a saída de erro e começam com `erro:`.

## 4. Códigos de saída

| Código | Significado |
|---:|---|
| 0 | execução concluída, todas as repetições válidas (ou `--info`/`--self-test` ok) |
| 1 | alguma repetição falhou na validação, ou o self-test falhou |
| 2 | argumentos inválidos ou arquivo de entrada fora do contrato |
| 3 | erro de E/S ou de recurso (arquivo inexistente, falta de memória, falha ao gravar) |

## 5. Fases de cada repetição e limitações por linguagem

Cada repetição segue a mesma sequência. Só a fase 3 é cronometrada para o
protocolo; as outras são medidas à parte, apenas como informação auxiliar
(`aux.csv`), e não entram na análise principal.

| Fase | C | C++ | Java | Python | Rust (experimental) |
|---|---|---|---|---|---|
| 1. alocação | `malloc` (sem zerar) | `new (nothrow) int32_t[n]` (sem zerar) | `new int[n]` (a JVM **sempre zera**) | `[0] * n` | `Vec::with_capacity` |
| 2. inicialização | `memcpy` do original | `std::copy` | `System.arraycopy` | `work[:] = original` | `extend_from_slice` |
| 3. **ordenação** | núcleo em `kernels.c` | núcleo em `kernels.cpp` | `Kernels.classic/fixed` | `classic/fixed` | `bubble_*` com `#[inline(never)]` |
| 4. validação | `memcmp` com oráculo `qsort` | `std::equal` / `std::sort` | `Arrays.equals` / `Arrays.sort` | `==` / `sorted` | `==` / `sort_unstable` |
| 5. liberação | `free` | `unique_ptr::reset` | **não existe** (coletor de lixo): `free_ns` vazio | `del` (contagem de referências do CPython) | `drop` |
| relógio | `clock_gettime(CLOCK_MONOTONIC)` | `steady_clock` | `System.nanoTime` | `time.perf_counter_ns` | `Instant` |
| tipo dos valores | `int32_t` | `std::int32_t` | `int` (32 bits) | `int` de precisão arbitrária | `i32` |
| verificação de limites | não | não | sim (o JIT pode eliminar) | sim | sim (o compilador pode eliminar) |

Consequências: alocação e liberação **não são comparáveis** entre linguagens
(zerar, coletor de lixo, contagem de referências); a representação dos inteiros
em Python é outra; Java e Rust verificam índices. Essas diferenças fazem parte do
que se mede e devem ser discutidas, não escondidas.

Outras garantias da implementação:

- o original é carregado e validado **antes** de qualquer medição; o oráculo
  (sort nativo) é calculado fora do tempo e **nunca substitui o núcleo**;
- cada repetição ordena uma **cópia nova** da mesma entrada;
- C/C++: núcleo em unidade de tradução separada (sem LTO) e barreira de compilador
  antes e depois da região medida; Rust: `std::hint::black_box`;
- o vetor inteiro é comparado com o oráculo (ordem **e** multiconjunto).

## 6. Arquivos produzidos pelo runner (`out/<run_id>/`)

| Arquivo | Conteúdo |
|---|---|
| `raw.csv` | **formato exato da METODOLOGIA**: `run_id,session,language,profile,kernel,n,distribution,seed,input_sha256,repetition,sort_ns,comparisons,expected_writes,status` — uma linha por repetição medida |
| `aux.csv` | todas as linhas emitidas (aquecimento e medidas) com as fases auxiliares |
| `run_manifest.json` | parâmetros, commit, ordem planejada de execução, perfis (comandos, SHA-256 dos binários, `--info`, self-test), status e contagens |
| `system_info.json` | ambiente (sem hostname, usuário, rede ou caminhos pessoais) |
| `inputs/` | entradas geradas e `manifest.json` (SHA-256, semente, inversões) |
| `logs/` | um log por processo: comando, código de saída, duração, stdout e stderr saneado |
| `derived/` | criado por `bench.analysis` e `bench.plots` (resumos e figuras) |

Regras de `raw.csv`: `status` ∈ {`ok`, `invalid`, `timeout`, `error`}; `sort_ns`
vazio quando o status não é `ok` (tempo zero nunca substitui dado ausente);
`seed` vazio para `ascending`/`descending`; `comparisons = N(N-1)/2`;
`expected_writes = 2 × inversões` (CLASSIC, calculado fora do cronômetro) ou
`N(N-1)` (FIXED). `kernel` aparece em maiúsculas (`CLASSIC`, `FIXED`).

Como os status são atribuídos: linha emitida com `ok` → `ok`; com `invalid` →
`invalid`; repetição que não chegou a ser emitida → `timeout`, se o processo foi
encerrado por tempo, ou `error`, nos demais casos (falha, saída malformada).

## 7. Versionamento

Qualquer mudança neste contrato (formato, domínio, códigos, colunas) exige nova
versão (`lob-bench/2`), atualização de todas as linguagens e dos testes e
aprovação do orientador, como prevê a METODOLOGIA.
