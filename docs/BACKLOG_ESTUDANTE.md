# Backlog do estudante — investigação e extensão

Tarefas pequenas, em ordem sugerida. Cada uma termina com um PR revisável e um
registro no `docs/DIAGNOSTICO.md` (o que fez, comandos, resultados reais,
dúvidas, uso de IA). Itens marcados com **(orientador)** dependem de decisão ou
autorização antes de começar. Nenhuma tarefa pede para escrever conclusões do TCC.

## Etapa 0 — primeira semana

Siga [COMECE_AQUI.md](COMECE_AQUI.md) antes da etapa 1. Escreva um teste próprio simples, preveja manualmente o resultado e explique a diferença entre operação teórica e instrução. Não é necessário conhecer todos os módulos. A primeira PR é o diagnóstico e o teste pequeno.

## Etapa 1 — entender a base

| ID | Tarefa | Critério de aceite |
|---|---|---|
| E1 | Fazer o `docs/TUTORIAL_PROGRESSIVO.md` inteiro e responder às 10 perguntas | respostas no diagnóstico, com as saídas reais resumidas |
| E2 | Reproduzir os testes (`python3 -m unittest discover -s tests -v`) e o `bash scripts/check_c_cpp.sh` na sua máquina | versões das ferramentas e resultados registrados; falhas explicadas |
| E3 | Refazer à mão CLASSIC e FIXED para `[2, 2, 1]` e `[1000000, -1000000]` | estados após cada comparador, contagens e conferência com `python3 -m bench.counts --input` |
| E4 | Explicar, com suas palavras, a prova de correção e o princípio 0-1 (`operacoes.md`) | texto curto + um contraexemplo do que aconteceria sem a validação do multiconjunto |
| E5 | Ler `docs/audits/CLAUDE_ENGINEERING.md` e escolher dois achados para verificar por conta própria | comandos executados e concordância ou discordância justificada |

## Etapa 2 — investigar (pequenos estudos, sem conclusões comparativas)

| ID | Tarefa | Critério de aceite |
|---|---|---|
| I1 | Rodar `python3 -m bench.instructions --callgrind` (e com `--cc clang`) e explicar por que o FIXED em `-O3` não tem `imul` e por que o CLASSIC executa mais instruções no decrescente que no crescente | tabela própria + trecho de assembly comentado |
| I2 | Estabilização do Java: rodar um mini piloto só com `java` e N = 1000, 3000, analisar o `aux.csv` (fase `warmup`) e propor um número de aquecimentos | gráfico ou tabela dos aquecimentos; proposta levada ao orientador **(orientador)** |
| I3 | Python: medir em um mini estudo o custo de `int(x > y)` versus `(x > y)` (bool já é int) no FIXED | protocolo do estudo escrito antes; resultado como subsídio da decisão D-04 em `docs/DECISOES.md` **(orientador)** |
| I4 | Revisão bibliográfica: 5 fontes primárias verificadas sobre ordenação, redes de ordenação e metodologia de benchmarking | autor, título, ano, DOI/URL, data de acesso e 3–5 linhas de relação com o projeto; sem inventar dados |
| I5 | Medir a resolução prática dos relógios (diferenças mínimas entre leituras sucessivas) em C, Java e Python | programa pequeno, saída real e discussão do limiar de "medição curta" (D-07) |
| I6 | Ameaças à validade na sua máquina: governador de CPU, turbo, energia (tomada/bateria), WSL | `system_info.json` comentado e o que você consegue ou não controlar |

## Etapa 3 — piloto (só depois das etapas 1 e 2)

| ID | Tarefa | Critério de aceite |
|---|---|---|
| P1 | Rodar o piloto padrão (`python3 -m bench.runner --machine-label ...`) com o computador ocioso | `bench.validate` aprovado, manifesto e logs preservados, notas sobre as condições |
| P2 | Produzir `bench.analysis` e `bench.plots` do piloto e apresentar ao orientador | figuras com aviso PILOTO; discussão de dispersão, falhas e timeouts, **sem** ranking de linguagens |
| P3 | Propor, com base no piloto, tamanhos, repetições e sessões da coleta definitiva | proposta escrita com justificativa e estimativa de tempo **(orientador)** |

## Extensões opcionais

| ID | Tarefa | Observação |
|---|---|---|
| X1 | Validar o harness Java com JMH (ferramenta oficial de microbenchmark da JVM) em um estudo separado | exige baixar dependências; **(orientador)** |
| X2 | Implementar Elixir seguindo `docs/EXTENSOES.md` (`:atomics`), com `--self-test` e testes cruzados | avaliar se a equivalência algorítmica é defensável **(orientador)** |
| X3 | Versão instrumentada em C (contadores em arquivo separado do núcleo medido) e comparação com `bench/counts.py` | não tocar no núcleo cronometrado |
| X4 | Intervalos de confiança por bootstrap hierárquico (sessões, depois repetições) em `bench/analysis.py` | testes com dados sintéticos rotulados; discutir instabilidade com 3 sessões |
| X5 | Contadores de hardware com `perf stat` (ciclos, instruções, desvios mal previstos) na sua máquina | só se `perf` estiver disponível e permitido; nunca em servidor sem autorização |
| X6 | Proposta de CI mínima (só testes rápidos) a partir do exemplo em `docs/DECISOES.md` | **(orientador)**: CI consome recursos do GitHub |
| X7 | Planejar a execução no Stargate seguindo `docs/STARGATE.md` | somente plano; execução depende de autorização e agendamento **(orientador)** |

## Como escolher

Faça E1–E5 em ordem. Depois, escolha uma tarefa por vez, crie uma branch com o ID
(ex.: `feat/I1-assembly`) e combine com o orientador o que entra no próximo PR.
