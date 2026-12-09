# Como o código funciona

Este guia explica a organização do repositório e as decisões de código, para que
você consiga ler, modificar e defender cada parte. Leia junto com os arquivos.

## Mapa do repositório

```text
bubble_sort_benchmark.{c,cpp,py}   código histórico (2024), preservado e NÃO usado
starter/                           referência didática em Python (demonstração)
src/c, src/cpp, src/java,
src/python, src/rust               implementações do contrato lob-bench/1
bench/                             ferramentas em Python (somente biblioteca padrão)
scripts/check_c_cpp.sh             avisos, sanitizers e valgrind (fora da medição)
tests/                             testes automatizados (unittest)
docs/                              documentação; docs/audits/ guarda as auditorias
build/  out/                       gerados localmente; ignorados pelo Git
```

Separação de responsabilidades exigida em `AGENTS.md`:

| Responsabilidade | Onde fica |
|---|---|
| núcleo cronometrado | `src/*/kernels.*`, `Kernels.java`, funções `classic`/`fixed` |
| instrumentação (contagens) | `bench/counts.py` — nunca cronometrado |
| oráculo | sort nativo de cada linguagem, fora da medição |
| entrada | `bench/contract.py` (regras), `bench/inputs.py` (geração) e o leitor de cada linguagem |
| saída | CSV de cada programa; `raw.csv`/`aux.csv` gravados pelo runner |
| análise | `bench/analysis.py` e `bench/plots.py` |

## Os dois núcleos, lado a lado (C)

```c
/* CLASSIC */                          /* FIXED */
int32_t x = a[j];                      int32_t x = a[j];
int32_t y = a[j + 1];                  int32_t y = a[j + 1];
if (x > y) {                           int32_t b = (int32_t)(x > y);  /* 0 ou 1 */
    a[j] = y;                          int32_t d = (y - x) * b;
    a[j + 1] = x;                      a[j] = x + d;                  /* min(x, y) */
}                                      a[j + 1] = y - d;              /* max(x, y) */
```

Os dois produzem `(min, max)` em cada par; por isso, depois de **cada**
comparador, o vetor é idêntico nos dois núcleos (testado em
`tests/test_counts.py`). A diferença está em **como** chegam lá: o CLASSIC só
escreve quando troca; o FIXED sempre escreve, usando aritmética.

### Por que `i + 1 < n` e não `i < n - 1`?

Em C/C++ o tamanho é `size_t`, um inteiro **sem sinal**. Se `n == 0`, `n - 1`
"dá a volta" e vira o maior valor possível; o laço tentaria ler memória que não
existe. O código histórico em C++ tem exatamente esse defeito em `isSorted` com
vetor vazio. Escrever `i + 1 < n` evita a subtração.

## Uma repetição, fase por fase (`src/c/bench.c`)

```c
int64_t a0 = now_ns();  work = malloc(bytes);            int64_t a1 = now_ns(); /* 1 */
int64_t i0 = now_ns();  memcpy(work, original, bytes);   int64_t i1 = now_ns(); /* 2 */
LOB_ESCAPE(work);
int64_t s0 = now_ns();  kernel(work, n);                 int64_t s1 = now_ns(); /* 3 */
LOB_ESCAPE(work);
int64_t v0 = now_ns();  valid = memcmp(work, oracle, bytes) == 0;  int64_t v1 = now_ns(); /* 4 */
int64_t f0 = now_ns();  free(work);                      int64_t f1 = now_ns(); /* 5 */
```

- **Só a fase 3 é a métrica do protocolo** (`sort_ns`). As demais existem para
  mostrar a separação de fases e as limitações de cada linguagem.
- `now_ns()` usa `clock_gettime(CLOCK_MONOTONIC)`: um relógio que nunca volta
  para trás. O código histórico usava `clock()`, que mede tempo de CPU do
  processo, não o tempo decorrido.
- `LOB_ESCAPE` é uma barreira de compilador: impede que a cópia (fase 2) ou a
  validação (fase 4) sejam movidas para dentro da região medida.
- O núcleo fica em `kernels.c`, compilado como unidade separada. Sem LTO, o
  compilador não pode "fundir" o núcleo com o código de medição, nem eliminar a
  ordenação por achar que o resultado não é usado (ele é usado na validação).
- Cada repetição recebe uma cópia **nova** do original: nunca se mede a ordenação
  de um vetor que já foi ordenado.

As outras linguagens seguem a mesma sequência; a tabela da seção 5 de
`docs/CONTRATO.md` resume as diferenças (Java zera a memória ao alocar e não tem
liberação explícita; Python usa inteiros de precisão arbitrária etc.).

## Leitura estrita da entrada

Todas as linguagens leem o arquivo token a token: N primeiro, depois exatamente N
valores, cada um `[-]dígitos`, acumulando o número e parando assim que ele passa
do limite. Por isso `+5`, `1e3` ou um número com 40 dígitos são recusados da
mesma forma em todas as linguagens, sem estourar variáveis. O erro sai na saída
de erro, começando com `erro:`, com código 2.

## Self-test

`--self-test` percorre, como um odômetro, todos os vetores:

1. de tamanho 0 a 7 com valores {-1, 0, 1} (3280 vetores);
2. de tamanho 0 a 5 com {-10⁶, -1, 0, 1, 10⁶} (3906), para testar os extremos do domínio;
3. de tamanho 8 a 12 com {0, 1} (7936), pelo princípio 0-1.

São 15122 vetores, ordenados pelos dois núcleos e comparados com o oráculo. O
número impresso é igual em todas as linguagens, e os testes conferem isso.

## O runner, em ordem

1. Valida parâmetros e recusa N > 3000 sem `--allow-large`.
2. Monta o plano: perfis × núcleos × entradas, repetido por sessão. Dentro de
   cada sessão, a ordem dos blocos e dos perfis em cada bloco é embaralhada com
   `SplitMix64` e uma semente registrada.
3. Cria `out/<run_id>/`, gera as entradas com SHA-256, coleta o ambiente e
   compila os perfis, exigindo `--info` e `--self-test` corretos.
4. Para cada item do plano, abre **um processo novo**, com um limite de tempo
   para o processo inteiro (não para cada repetição; ver `docs/CONTRATO.md` 6.1),
   e lê o CSV que o programa emite. Linhas que faltarem viram `timeout` ou
   `error`, com `sort_ns` vazio; repetições válidas acima do orçamento por
   repetição são só contadas (`over_rep_budget`).
5. Grava `raw.csv` (formato da METODOLOGIA), `aux.csv`, um log por processo e o
   manifesto. Ctrl+C interrompe com segurança e preserva o que já foi gravado
   (a gravação de cada bloco não é cortada pela metade).

Depois do runner, `bench.validate` confere a correspondência exata com o plano, e
`bench.analysis`/`bench.plots` só trabalham com execuções aprovadas, sem
duplicatas e compatíveis entre si (`docs/CONTRATO.md` 6.2).

## Contagens: fonte versus máquina

`bench/counts.py` conta operações **do pseudocódigo**. `bench/instructions.py`
mostra o que o compilador realmente gerou. Com gcc 13.3 e `-O3`, por exemplo, o
FIXED **não tem multiplicação** no assembly: o compilador reconheceu que
`x + (y - x)·b` é `min(x, y)` e usou duas instruções `cmov`. Ou seja: "operações
no fonte" é um modelo útil para explicar o algoritmo, não uma medida do trabalho
do processador.

## Como estender

- **Nova linguagem:** implemente o contrato (`docs/CONTRATO.md`), inclusive
  `--info` e `--self-test`; adicione um perfil em `bench/profiles.py`; os testes
  cruzados passam a cobri-la automaticamente.
- **Nova distribuição de entrada:** acrescente em `bench/inputs.py`, incremente
  `GENERATOR_VERSION` e atualize os testes de hash.
- **Nova métrica derivada:** acrescente em `bench/analysis.py`, com teste em
  `tests/test_analysis.py` usando dados sintéticos rotulados como tal.

Qualquer mudança de metodologia passa pelo orientador antes de virar código.
