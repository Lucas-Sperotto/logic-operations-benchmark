# Modelo de operações — Bubble Sort

## Definição comum
Para N >= 0, percorremos todos os pares adjacentes previstos pelos laços triangulares, sem parada antecipada. Para N >= 2, o primeiro passe visita N-1 pares, o segundo N-2, até 1. Para N=0 ou 1 não há pares.

C(N) = N(N-1)/2 comparações entre chaves; N-1 passes para N >= 1; complexidade temporal Θ(N²) e memória auxiliar O(1) para N crescente.

## CLASSIC: comparação e troca condicional
```text
for i = 0 .. N-2:
    for j = 0 .. N-i-2:
        x = a[j]
        y = a[j+1]
        if x > y:
            a[j] = y
            a[j+1] = x
```
O número de trocas S é o número de inversões da entrada (pares p<q tais que a[p]>a[q]). Assim, 0 <= S <= C, e as escritas explícitas no vetor são 2S. As leituras são 2C **neste pseudocódigo**, que carrega os valores uma vez; implementações históricas podem reler elementos. Em ordem decrescente com chaves distintas, S=C; em ordem crescente, S=0. Há uma comparação de chaves por par, não duas: o desvio condicional usa seu resultado.

## FIXED: comparação-troca aritmética
Variante proposta para que a quantidade de operações explícitas no núcleo, inclusive escritas, não varie com a ordem das chaves. Não confundir com a implementação clássica histórica.

```text
for i = 0 .. N-2:
    for j = 0 .. N-i-2:
        x = a[j]
        y = a[j+1]
        b = inteiro(x > y)       # 0 ou 1
        d = (y - x) * b
        a[j] = x + d
        a[j+1] = y - d
```
Quando x <= y, b=0, d=0 e o par é preservado. Quando x>y, b=1, d=y-x, portanto as saídas são y e x. Logo cada comparador produz min(x,y), max(x,y) e a mesma sequência triangular do Bubble Sort ordena o vetor. Valores restritos a [-1000000,1000000] mantêm intermediários em inteiros assinados de 32 bits; fora desse domínio, reavaliar overflow. Em C/C++ a conversão do booleano pode ser explícita, em Java usar x>y ? 1 : 0, em Python int(x>y). Isso não garante ausência de desvios na máquina.

| Operação no modelo do fonte, por N | CLASSIC (pseudocódigo) | FIXED |
|---|---:|---:|
| Comparações entre chaves | C | C |
| Leituras explícitas de elementos | 2C | 2C |
| Escritas explícitas de elementos | 2S | 2C |
| Subtrações sobre valores | 0 | 2C |
| Adições sobre valores | 0 | C |
| Multiplicações sobre valores | 0 | C |
| Conversões de comparação em 0/1 | 0 | C |
| Trocas efetivas de chaves distintas | S | S |

As contagens excluem atribuições locais, indexação e controle dos laços; esses últimos também devem ser descritos separadamente, sem misturar com operações sobre chaves. Conversão de booleano, custo de indexação, interpretação e possíveis desvios dependem da linguagem. Escrita explícita não implica transação de memória física. Compiladores podem transformar ou eliminar operações, runtimes podem especializar e hardware pode ter latências diferentes. Não inferir número de instruções, ciclos, acessos físicos ou tempo constante dessas fórmulas.

## Exemplos
| N | C(N) | Leituras e escritas FIXED (cada) | Operações aritméticas FIXED sobre chaves |
|---:|---:|---:|---:|
| 100 | 4.950 | 9.900 | 19.800 |
| 1.000 | 499.500 | 999.000 | 1.998.000 |
| 10.000 | 49.995.000 | 99.990.000 | 199.980.000 |
| 1.000.000 | 499.999.500.000 | 999.999.000.000 | 1.999.998.000.000 |

Usar contadores de 64 bits (ou inteiros arbitrários) nas ferramentas de validação; não executar tamanhos históricos indiscriminadamente. Contar operações em versão instrumentada separada. Ver [protocolo](docs/METODOLOGIA.md).

## Complementos da auditoria de engenharia (2026-12-09)

As seções abaixo acrescentam demonstrações e evidências; o texto acima não foi
alterado. Verificações automatizadas: `tests/test_counts.py`; ferramenta
didática: `python3 -m bench.counts --n N` ou `--input arquivo`.

### Por que a sequência de comparadores ordena

Cada comparador recebe (x, y) e deixa (min(x, y), max(x, y)); como só troca dois
valores de lugar, o vetor continua sendo uma **permutação** do original
(multiconjunto preservado). No passe i, depois do comparador j, a posição j+1
contém o maior valor de a[0..j+1]; ao fim do passe, a posição N-1-i recebe o maior
valor de a[0..N-1-i]. Por indução nos passes, depois do passe i as posições
N-1-i..N-1 guardam os i+1 maiores valores, em ordem; após N-1 passes, o vetor está
ordenado. A sequência de posições comparadas não depende dos dados: é uma **rede
de ordenação**. Pelo princípio 0-1 (Knuth, TAOCP v. 3, seção 5.3.4), basta que a
rede ordene todas as 2ᴺ entradas binárias para ordenar qualquer entrada de
tamanho N; os testes verificam isso para N ≤ 14 em Python e N ≤ 12 em todas as
linguagens (`--self-test`).

**CLASSIC e FIXED passam pelos mesmos estados.** Os dois comparadores produzem
(min, max), então o vetor é idêntico nos dois núcleos depois de **cada**
comparador (verificado exaustivamente para todos os vetores de tamanho até 6
sobre {-1, 0, 1}). Consequência: o número de comparadores com x > y é o mesmo, S,
nos dois núcleos.

### Inversões e trocas

Trocar vizinhos com a[j] > a[j+1] remove exatamente uma inversão (só a ordem
relativa daquele par muda); comparações sem troca não mudam o vetor; ao final não
há inversões. Logo S = número de inversões da entrada. Como a comparação é
estrita, chaves iguais nunca são trocadas nem contadas. S = C se, e somente se, o
vetor é estritamente decrescente; um vetor decrescente com repetições tem S < C.

### Controle dos laços e indexação (contados à parte)

Para os laços escritos como testes `i < N-1` e `j < N-i-1` (contando o teste
final que encerra cada laço):

| Item do fonte | Quantidade |
|---|---:|
| testes do laço externo | max(N, 1) |
| incrementos do laço externo | max(N − 1, 0) |
| testes do laço interno | C + N − 1 (N ≥ 1); 0 para N = 0 |
| incrementos do laço interno | C |
| avaliações de `j + 1` para acessar a[j+1] | CLASSIC: C + S; FIXED: 2C |

São contagens do texto do programa: compiladores reescrevem laços, reaproveitam
`j + 1` e usam modos de endereçamento, e o código histórico em C relê a[j] e
a[j+1] na troca (2C + 2S leituras no fonte).

### Domínio e estouro: o limite exato

No FIXED, y − x ∈ [−2·10⁶, 2·10⁶]. O maior domínio simétrico em que y − x cabe em
int32 é |v| ≤ 2³⁰ − 1 = 1.073.741.823; o domínio do projeto tem ampla folga. Em
C/C++, estouro com sinal é comportamento indefinido: na auditoria, o UBSan acusou
o estouro de `y - x` com (INT32_MAX, INT32_MIN). Com aritmética que "dá a volta"
(Java; Rust com otimização), x + (y − x) ≡ y (mod 2³²): o comparador FIXED ainda
produz (min, max) para quaisquer int32 (teste
`test_wraparound_fixed_comparator_is_still_min_max`). Python não tem estouro. Nos
contadores, N(N − 1) já não cabe em int32 a partir de N = 46.342.

### A "conversão" bool → int depende da linguagem

| Linguagem | Forma no código | O que realmente acontece |
|---|---|---|
| C | `(int32_t)(x > y)` | `x > y` já é um `int` 0/1: não há conversão |
| C++ | `static_cast<int32_t>(x > y)` | promoção implícita de `bool` |
| Java | `(x > y) ? 1 : 0` | expressão condicional; o JIT escolhe a instrução |
| Python | `int(x > y)` | chamada ao construtor `int`; `bool` já é subclasse de `int` |
| Rust | `(x > y) as i32` | conversão explícita, sem custo próprio em geral |

Por isso a linha "conversões de comparação em 0/1" da tabela é um artefato de
linguagem, não uma operação sobre as chaves (decisões D-04 e D-13 em
`docs/DECISOES.md`).

### Do fonte às instruções: exemplo real

`python3 -m bench.instructions --callgrind` (gcc 13.3.0, x86-64, N = 200,
C = 19.900) contou as instruções executadas dentro do núcleo no valgrind:

| Perfil | Núcleo | crescente | decrescente | aleatória | repetidos |
|---|---|---:|---:|---:|---:|
| -O0 | CLASSIC | 23,13 | 36,13 | 29,43 | 28,92 |
| -O0 | FIXED | 46,13 | 46,13 | 46,13 | 46,13 |
| -O3 | CLASSIC | 7,06 | 9,06 | 8,03 | 7,95 |
| -O3 | FIXED | 11,07 | 11,07 | 11,07 | 11,07 |

(instruções executadas por comparação). No assembly `-O3`, o FIXED não tem
multiplicação: o gcc reconheceu `x + (y − x)·b` e `y − (y − x)·b` como min e max e
usou duas instruções `cmov`, mantendo o máximo em registrador (uma leitura de
memória por comparação, não duas). O CLASSIC manteve o desvio condicional
(≈ 7C + 2S instruções). O número de instruções do FIXED é constante, mas maior que
o do CLASSIC; e nada disso é tempo: ciclos dependem de previsão de desvios,
latências e memória. São contagens deste compilador, destas opções e desta
arquitetura; o clang 18 produziu números diferentes (relatório da auditoria).
