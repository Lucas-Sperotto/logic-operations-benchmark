# Projeto de pesquisa — benchmark de ordenação

**Proposta inicial para discussão com o orientador.** Continuação da linha de pesquisa em desempenho de linguagens de programação. O trabalho anterior investigou multiplicação de matrizes; este investiga um núcleo de ordenação com contagem de operações conhecida.

## Título provisório
Avaliação experimental do desempenho de linguagens de programação em operações de comparação, aritmética e movimentação de dados utilizando o algoritmo Bubble Sort.

## Problema
Como variam o tempo de execução e a vazão de um mesmo núcleo de ordenação entre implementações de linguagens e ambientes de execução distintos, quando o tamanho, os dados, a sequência de comparações e o protocolo de medição são controlados?

## Objetivo geral
Desenvolver e validar um benchmark reprodutível de ordenação, com carga algorítmica explícita, para comparar implementações de linguagens de programação em condições experimentais controladas.

## Objetivos específicos
1. Revisar ordenação, complexidade, benchmarking, compilação, interpretação, JIT e arquitetura de computadores.
2. Formalizar o Bubble Sort clássico sem parada antecipada e sua variante de comparação-troca com aritmética e escritas fixas.
3. Implementar os dois núcleos de maneira equivalente em C, C++, Java e Python; Rust e Elixir são extensões opcionais.
4. Definir contrato de entrada, oráculo de correção, contadores teóricos e instrumentação separada da cronometragem.
5. Automatizar experimentos, registrar ambiente e resultados brutos, gerar gráficos e analisar incerteza.
6. Discutir limitações, especialmente representação de inteiros, memória, otimização e efeitos de hardware. Comparar qualitativamente com a metodologia do trabalho de matrizes, sem tratar operações distintas como equivalentes.

## Hipóteses (a testar, não conclusões)
- O tempo cresce aproximadamente de forma quadrática para o mesmo núcleo, em regimes estáveis.
- A ordem inicial altera o desempenho da versão condicional, mesmo com o mesmo número de comparações.
- A versão de carga fixa no código-fonte reduz a variação da quantidade de operações explícitas, mas não garante tempo, instruções de máquina ou tráfego de memória constantes.
- Compiladores, runtimes e representações de dados contribuem para diferenças observadas.

## Escopo e contribuição
CPU, execução serial e inteiros inicialmente. Não é competição de algoritmos nem prova de que uma linguagem é universalmente mais rápida. Não usar bibliotecas de ordenação como núcleo medido; são permitidas como oráculo fora da medição. GPU, paralelismo e novas linguagens somente após aprovação do protocolo básico.

## Produtos
Código aberto, testes, runner, manifesto de ambiente, dados brutos, gráficos, relatório técnico e texto acadêmico. O aluno deverá justificar decisões e interpretar resultados, não apenas executar scripts.

## Trabalhos relacionados do grupo
- [Multiplicação de matrizes](https://github.com/Lucas-Sperotto/matrix-multiplication-benchmark): referência de organização, execução e coleta.
- [Algoritmos de ordenação em C](https://github.com/Lucas-Sperotto/sorting-algorithms-c): referência de implementação.
- [Stargate](https://github.com/Lucas-Sperotto/cluster-stargate): infraestrutura, mediante autorização e agendamento.

A revisão bibliográfica com fontes primárias verificadas é tarefa inicial; não há resultados experimentais novos nesta proposta.
