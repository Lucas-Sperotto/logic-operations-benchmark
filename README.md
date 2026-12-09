# Logic Operations Benchmark

Benchmark de ordenação em diferentes linguagens de programação — continuidade da linha de pesquisa de desempenho computacional do [Matrix Multiplication Benchmark](https://github.com/Lucas-Sperotto/matrix-multiplication-benchmark).

**Estado:** retomada de pesquisa; documentação inicial e casos de referência publicados. Implementações históricas preservadas; novo protocolo ainda será implementado, validado e aprovado. Não há resultados comparativos novos.

## Comece aqui
- [Projeto de pesquisa](docs/PROJETO.md): problema, objetivos, hipóteses e escopo.
- [Modelo de operações](operacoes.md): Bubble Sort clássico e variante de carga fixa.
- [Metodologia experimental](docs/METODOLOGIA.md): contrato de entrada, medição, validação e análise.
- [Roteiro de desenvolvimento](docs/ROTEIRO.md): fork, primeira entrega, etapas e critérios de aceite.
- [Casos de teste iniciais](tests/fixtures/cases.json): entradas, saídas esperadas e contagens teóricas.

## Algoritmos e motivação
A multiplicação de matrizes enfatiza aritmética; a ordenação combina comparações, movimentação de dados, controle e, na variante proposta, aritmética. O Bubble Sort sem parada antecipada realiza N(N-1)/2 comparações para qualquer ordem inicial. O núcleo CLASSIC troca condicionalmente; o núcleo FIXED proposto faz duas escritas explícitas por par e uma quantidade fixa de operações aritméticas no fonte. O código de máquina e o tempo não são necessariamente fixos. Os dois núcleos serão comparados separadamente.

## Código histórico
Fontes existentes confirmadas: `bubble_sort_benchmark.c`, `bubble_sort_benchmark.cpp`, `bubble_sort_benchmark.py`. O README anterior citava Java, Rust e Elixir, cujos caminhos documentados não foram encontrados; o inventário completo integra a primeira tarefa. C/C++/Java/Python são o escopo inicial proposto; Rust/Elixir opcionais.

**Atenção:** os programas históricos não implementam o novo protocolo. Têm tamanhos padrão até dez milhões de elementos (quase 50 trilhões de comparações em uma execução), timers e medições de alocação diferentes. A validação de monotonicidade não prova preservação do multiconjunto. Não execute esses programas sem reduzir previamente os tamanhos em uma branch de trabalho. Não use os resultados históricos como evidência comparativa definitiva.

## Contribuição
Faça fork, crie branch de trabalho e abra pull request conforme o roteiro. Preserve o legado durante a migração. Resultados brutos, versões, parâmetros, hashes, falhas e condições experimentais deverão ser registrados. A coleta definitiva depende de aprovação do protocolo após testes e piloto.

## Licença
[MIT](LICENSE). Consulte também [sorting-algorithms-c](https://github.com/Lucas-Sperotto/sorting-algorithms-c) para referência algorítmica.
