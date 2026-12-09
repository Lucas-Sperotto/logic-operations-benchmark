# Glossário técnico

Termos usados no projeto, em ordem alfabética. Quando houver termo em inglês
consagrado, ele aparece entre parênteses.

**Aquecimento (warm-up)** — repetições executadas antes das medidas e descartadas
da análise principal. Servem para carregar código e dados em cache e, em Java,
dar tempo ao compilador JIT. Ficam registradas em `aux.csv` para estudo.

**Assembly** — representação textual das instruções de máquina geradas pelo
compilador. `python3 -m bench.instructions` mostra o assembly dos núcleos em C.

**Barreira de compilador** — instrução vazia (`__asm__ volatile("" ::: "memory")`)
que impede o compilador de mover leituras e escritas de memória através dela.
Usada para manter cópia e validação fora da região medida.

**Benchmark** — programa que mede o desempenho de algo em condições controladas.
Aqui: o tempo do núcleo de ordenação.

**Branch (Git)** — linha de desenvolvimento independente. Trabalhe sempre em uma
branch própria (ex.: `feat/minha-tarefa`), nunca direto na `main`.

**Bubble Sort** — ordenação que compara pares adjacentes e os troca quando estão
fora de ordem. Neste projeto, sem parada antecipada: sempre N(N-1)/2 comparações.

**Cache** — memória pequena e rápida dentro do processador. O tempo de acesso a um
dado depende de ele estar em cache ou não.

**CLASSIC** — núcleo com troca condicional (`if (x > y)` troca). O número de
escritas depende da entrada: 2 × inversões.

**cmov (movimento condicional)** — instrução x86 que copia um valor conforme uma
condição, sem desviar o fluxo. Compiladores podem usá-la no lugar de um `if`.

**Commit** — registro de um conjunto de mudanças no Git, com mensagem explicando o
quê e por quê.

**Comparador** — operação que recebe (x, y) e devolve (min, max). O Bubble Sort é
uma sequência fixa de comparadores sobre posições adjacentes.

**Compilação** — tradução do código-fonte (C, C++, Rust, Java) para código de
máquina ou bytecode. Opções como `-O0`/`-O3` mudam o código gerado.

**Contrato** — regras comuns de entrada, saída e códigos de erro que todas as
implementações obedecem (`docs/CONTRATO.md`).

**CPython** — implementação de referência do Python, escrita em C. É um
interpretador de bytecode (sem JIT por padrão).

**CSV** — texto com valores separados por vírgula; uma linha por registro.

**Desvio condicional (branch)** — instrução que muda o fluxo conforme uma condição
(`jle`, `jne` em x86). O processador tenta prever o resultado; erros de previsão
custam tempo.

**Determinismo** — mesma entrada produz a mesma sequência de operações no fonte e a
mesma saída. **Não** significa tempo constante.

**Distribuição de entrada** — forma do vetor: `ascending` (1..N), `descending`
(N..1), `random` (uniforme no domínio) e `repeated` (valores em [-8, 8]).

**Domínio** — faixa de valores permitida: [-1.000.000, 1.000.000].

**Estouro (overflow)** — resultado que não cabe no tipo inteiro. Em C/C++, estouro
com sinal é comportamento indefinido; em Java, o valor "dá a volta"; em Python, não
há estouro (inteiros de precisão arbitrária).

**FIXED** — núcleo com comparação-troca aritmética: sempre duas escritas por par.
A quantidade de operações **no fonte** não depende da entrada.

**Fork (GitHub)** — cópia de um repositório na sua conta, de onde você abre pull
requests para o original.

**Garbage collector (coletor de lixo)** — mecanismo do Java que libera memória
automaticamente; por isso não há fase de liberação explícita em Java.

**Inversão** — par de posições p < q com a[p] > a[q]. O CLASSIC faz exatamente uma
troca por inversão.

**IQR (intervalo interquartil)** — Q3 − Q1: largura da metade central das amostras.
Medida de dispersão robusta a valores extremos.

**JIT (just-in-time)** — compilação feita durante a execução (Java HotSpot). O
mesmo método pode rodar interpretado e depois compilado: tempos mudam ao longo da
execução.

**Manifesto** — arquivo JSON que descreve uma execução: parâmetros, commit, ordem,
ferramentas, hashes. Permite reproduzir e auditar.

**Mediana** — valor central das amostras ordenadas; menos sensível a valores
extremos que a média.

**Monotônico (relógio)** — relógio que nunca volta para trás, adequado para medir
intervalos (`CLOCK_MONOTONIC`, `steady_clock`, `nanoTime`, `perf_counter_ns`).

**Multiconjunto** — conjunto que admite repetições. Ordenar corretamente exige
preservar o multiconjunto, não apenas deixar o vetor em ordem crescente.

**ns por comparação** — mediana do tempo dividida por C = N(N-1)/2. É uma razão
média; **não** é o custo de uma comparação isolada.

**Oráculo** — resultado de referência usado para validar (aqui, o sort da
biblioteca padrão, executado fora da medição).

**Perfil** — combinação de linguagem e opções (`c-O0`, `c-O3`, `cpp-O0`,
`cpp-O3`, `java`, `python`, `rust-O3`).

**Piloto** — execução pequena para testar o protocolo e estimar tempos. Não produz
resultados definitivos.

**Princípio 0-1** — uma rede de comparadores que ordena todas as 2ᴺ entradas
binárias ordena qualquer entrada de tamanho N (Knuth, TAOCP v. 3, seção 5.3.4).

**Pull request (PR)** — pedido para integrar as mudanças de uma branch em outra,
com revisão humana.

**Quartis (Q1, Q3)** — valores abaixo dos quais estão 25% e 75% das amostras. Aqui
calculados por interpolação linear (tipo 7 de Hyndman e Fan).

**Razão de desempenho** — mediana de um perfil dividida pela mediana do perfil de
referência (padrão: `c-O3`) no mesmo núcleo, N, entrada e máquina.

**Runner** — programa que organiza e executa as medições (`bench/runner.py`).

**Sanitizer** — instrumentação do compilador que detecta erros em tempo de
execução: ASan (memória) e UBSan (comportamento indefinido). Usado só em testes,
nunca em medição.

**Semente (seed)** — número que inicializa o gerador pseudoaleatório; mesma semente,
mesmo vetor.

**Sessão** — rodada completa de todas as configurações; repetir sessões ajuda a
separar variação entre processos da variação dentro de um processo.

**SHA-256** — impressão digital de um arquivo; qualquer byte alterado muda o hash.

**SplitMix64** — gerador pseudoaleatório simples e documentado usado para criar as
entradas (Steele, Lea e Flood, 2014).

**Timeout** — limite de tempo. No runner, vale para o **processo inteiro** (uma
configuração em uma sessão), não para cada repetição: quando estoura, o processo é
encerrado e as repetições que faltaram ficam com status `timeout` e sem tempo.
Repetições lentas que terminam dentro do limite são apenas sinalizadas
(`over_rep_budget`).

**Unidade de tradução** — cada arquivo `.c`/`.cpp` compilado separadamente. Sem LTO,
o compilador não "enxerga" dentro de outra unidade.

**Validade (interna, externa, de construto, de conclusão)** — tipos de ameaça a um
experimento; ver `docs/AMEACAS_VALIDADE.md`.

**Vazão (comparações por segundo)** — C dividido pela mediana do tempo em segundos.

**WSL** — Windows Subsystem for Linux: executa Linux dentro do Windows; ambiente
recomendado para quem usa Windows.
