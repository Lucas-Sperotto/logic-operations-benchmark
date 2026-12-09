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
