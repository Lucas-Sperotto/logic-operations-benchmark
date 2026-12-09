# Auditoria de engenharia — agente Claude

## 0. Identificação

| Item | Valor |
|---|---|
| Data | 2026-12-09 (America/Sao_Paulo) |
| Repositório | `Lucas-Sperotto/logic-operations-benchmark` |
| Commit-base auditado | `5e6415ff6c9214c4daae89af82041d4a29ce7d86` (`main`, "feat: prepara base didática e auditorias assistidas por IA") |
| Branch de trabalho | `audit/claude-engineering` (nome livre no remoto na data) |
| Commits da auditoria | 16 sobre o commit-base (15 de código e documentação + este relatório); último anterior ao relatório: `4459e5f` (lista na seção 8). Depois, commits da revisão de publicação, sem reescrever os anteriores (seção 16) |
| Repositórios lidos (somente leitura) | `matrix-multiplication-benchmark` @ `d51dcb9`; `sorting-algorithms-c` @ `687f8c5`; documentação do repositório do cluster Stargate, sem acesso a servidores e sem copiar dados internos |
| Agente | Claude Code com o modelo Claude Opus 5.5 (Anthropic), em máquina virtual de nuvem |
| Prompt executado | pedido do orientador + `AGENTS.md` + `docs/PROMPTS.md`, seção A |
| Acesso ao GitHub | leitura (clone público). **Escrita negada pelo controle de permissões da sessão**: a PR não pôde ser aberta; a entrega segue o que a seção A prevê para esse caso (patch, bundle e este relatório). **Atualização (seção 16):** com autorização explícita do orientador, a escrita foi liberada, a branch foi publicada e a PR #4 foi aberta para `main`, sem merge |

## 1. Resumo executivo

- **Ponto de partida.** Documentação científica coerente e matematicamente correta
  (`operacoes.md`, `METODOLOGIA.md`), demonstração Python correta e testada, mas
  nenhuma implementação do protocolo em C, C++ ou Java, nenhum runner, gerador de
  entradas, coleta de ambiente ou validador. O código histórico (2024) mede de
  forma incompatível com o protocolo e não foi executado.
- **Entregue nesta branch.**
  - Implementações de um mesmo contrato (`docs/CONTRATO.md`) em C11, C++17,
    Java 11+ e Python 3.10+, mais Rust experimental. Todas têm fases separadas,
    oráculo fora da medição, `--info` e `--self-test`.
  - Pacote `bench/` só com a biblioteca padrão: entradas reproduzíveis com
    SHA-256, contagens instrumentadas, build verificado, runner de piloto,
    validação, análise e gráficos.
  - 65 testes automatizados (84 depois da revisão de publicação, seção 16),
    inclusive testes cruzados byte a byte entre 7 perfis, e uma verificação de
    C/C++ com sanitizers.
  - 14 documentos didáticos e de conformidade.
- **Achado técnico central.** Operações no código-fonte não são instruções. Com
  gcc 13.3 `-O3`, a multiplicação do FIXED desaparece: o compilador gera
  `min`/`max` com `cmov`. O FIXED executa 11,07 instruções por comparação em
  qualquer entrada; o CLASSIC executa de 7,06 a 9,06, segundo o modelo
  ≈ 7C + 2S, confirmado com as inversões reais.
- **Veredictos (seção 12).**
  - Uso didático: **GO condicionado** à revisão pedagógica do orientador.
  - Piloto: **GO condicionado**, em máquina física dedicada e com as decisões
    D-02 a D-09 aceitas ou ajustadas.
  - Coleta científica definitiva: **NO-GO** até o piloto e a aprovação do
    protocolo.

## 2. Escopo e método

**Lido integralmente:**

- os 22 arquivos versionados do commit-base;
- o histórico completo, com 9 commits, as branches `docs/research-bootstrap-20261209`
  (PR #1) e `feat/research-starter-20261209` (PR #3, com a mesma árvore da `main`);
- o README histórico (`1b1fc86`);
- os repositórios complementares, para manter a continuidade metodológica (no
  caso da matriz: estrutura `out/<run_id>/`, `system_info`, manifesto e
  validador).

**Executado:**

- os testes existentes, a demonstração e o sumarizador;
- compilação estrita, sanitizers e valgrind;
- testes exaustivos e cruzados;
- inspeção de assembly e contagem de instruções com callgrind;
- execuções de fumaça do runner, com N ≤ 300 e duração de segundos.

**Não executado, por instrução ou por limite:**

- os programas históricos;
- qualquer piloto em máquina representativa, coleta ou experimento longo;
- qualquer acesso ao Stargate;
- push e PR.

## 3. Ambiente da auditoria

| Componente | Versão / característica |
|---|---|
| Máquina | VM KVM em contêiner, 2 vCPUs Intel Xeon, 8 GB, sem governador cpufreq visível, relógio `tsc` |
| Sistema | Ubuntu 24.04.5 LTS, kernel 6.18.44 |
| Compiladores | gcc/g++ 13.3.0, clang/clang++ 18.1.3, rustc 1.97.0, javac 21.0.13.1 |
| Runtimes | OpenJDK 21.0.13.1, CPython 3.13.18 (também 3.11 e 3.12) |
| Ferramentas | valgrind 3.22.0; sem Elixir, sem `perf`, sem rede para instalar pacotes |
| Particularidade | `JAVA_TOOL_OPTIONS` e `_JAVA_OPTIONS` definidas pelo ambiente (alteram a JVM; registradas e saneadas) |

Ambiente **inadequado para medir desempenho** (virtualizado e compartilhado). Foi
usado apenas para verificar correção. Nenhum tempo medido aqui é resultado.

## 4. Inventário no commit-base

| Arquivo(s) | Papel | Situação encontrada |
|---|---|---|
| `bubble_sort_benchmark.{c,cpp,py}` | legado de 2024 | preservado; defeitos na seção 5 |
| `starter/` | referência didática (CLASSIC/FIXED em Python, demo, sumarizador) | correta; 3 problemas de usabilidade (corrigidos) |
| `tests/test_starter.py`, `tests/fixtures/cases.json` | 4 testes, 8 casos | corretos; passam em 3.11, 3.12 e 3.13 |
| `README.md`, `AGENTS.md`, `operacoes.md`, `docs/*.md` | proposta científica e guias | coerentes; claims de `VALIDACAO_INICIAL.md` conferidos (hashes dos blobs batem com a árvore; 3280 vetores; 4 testes) |
| `LICENSE` | MIT, 2024 | mantida; novos arquivos sob a mesma licença |
| `.gitignore` | ignora `build/`, `out/`, caches, `.env` | adequado; nenhum segredo no histórico (busca por tokens e chaves) |

Os arquivos Java, Rust e Elixir citados no README antigo **nunca existiram** no
histórico (`git log --all --name-only`).

## 5. Achados de engenharia

Criticidade: **P0** impede uso seguro ou invalida resultados; **P1** compromete
validade ou qualidade e precisa de tratamento antes do piloto/coleta; **P2**
melhoria ou risco baixo.

| ID | Crit. | Local | Achado e evidência | Situação |
|---|---|---|---|---|
| E01 | P0 | `.c:11`, `.cpp:14`, `.py:17` | Tamanhos padrão até 10⁷: só N = 10⁷ exige 49.999.995.000.000 comparações (teste `test_comparisons_examples_from_operacoes_md`); executar significa dias (C) a anos (Python) | não executado; aviso no README; mover para `legacy/` (D-11) |
| E02 | P1 | `.c:31–64`, `.cpp:30–60`, `.py:28–50` | `clock()` mede tempo de CPU do processo; `time.time()` não é monotônico | substituído por relógios monotônicos em `src/` |
| E03 | P1 | `.c:99–106`, `.cpp:91–98`, `.py:13–14` | validação só de monotonicidade; não prova a preservação do multiconjunto | substituído por comparação integral com o oráculo |
| E04 | P1 | `.c:41–43`, `.cpp:36–38`, `.py:29` | só entrada decrescente, uma repetição, sem aquecimento | substituído (4 distribuições, aquecimento, repetições, sessões) |
| E05 | P1 | `.cpp:58` | "Tempo_Liberacao" mede `vector::clear()`, que não libera memória (verificado: `size=0 capacity=1000000`) | substituído (`unique_ptr::reset`) |
| E06 | P2 | `.cpp:92` | `arr.size() - 1` com vetor vazio dá a volta: UBSan "load of null pointer" e ASan SEGV em `legacy.cpp:93` (harness isolado). Inalcançável com os tamanhos do legado | registrado; o novo código usa `i + 1 < n` |
| E07 | P2 | `.c:68`, `.py:54`, `.cpp:63`; `.c:15`, `.cpp:17`, `.py:20` | 4 casas decimais em segundos truncam tempos curtos; C++ usa outra formatação; arquivos de resultado sobrescritos no diretório corrente | substituído (ns inteiros, `out/<run_id>/` nunca sobrescrito) |
| E08 | P2 | `.c:9,17,34`, `.cpp:48,80` | `int main()` sem `void`; erros em stdout; `fp` não fechado em falha de malloc; `std::string` sem `<string>`; `int n = arr.size()` | registrado (legado preservado) |
| E09 | P2 | `.py:17–60` | sem `if __name__ == "__main__"`: importar o módulo dispara o benchmark | registrado |
| E10 | P2 | `starter/demo.py:54,57` (base) | `choices=range(...)` gerava mensagem de erro com 7.107 caracteres | **corrigido** (5840034) + teste |
| E11 | P2 | `starter/demo.py:61`, `starter/summarize.py:12–13` (base) | traceback com pipe fechado; sumarizador quebrava com `sort_ns` vazio ou coluna ausente | **corrigido** (5840034, 4b3a50d) + testes que falham no código antigo |
| E12 | P2 | `starter/demo.py:48` | a demo imprime semente também em entradas determinísticas (o protocolo pede vazio) | mantido: a demo não é o protocolo; registrado |
| E13 | P1 | estrutura | organização `src/…`, runner, gerador, coleta e validação existiam só como proposta | **implementado** nesta branch |
| E14 | P1 | ambiente | variáveis como `JAVA_TOOL_OPTIONS` alteram a JVM silenciosamente (observado aqui) | registradas e saneadas em `system_info.json`, `--info` e logs |
| E15 | P2 | método | gerar entradas com `random.randint` não é reprodutível entre versões do Python (documentação oficial) | SplitMix64 próprio, conferido contra `java.util.SplittableRandom` |
| E16 | P2 | portabilidade | o novo C é POSIX (sem Windows nativo); Python testado em 3.11–3.13, não em 3.10 | documentado (WSL recomendado) |
| E17 | P2 | `src/python`, `src/rust` (desta branch) | encontrado na revisão final: Python e Rust recusavam `--repetitions 0000000000002` (limite pelo número de dígitos), enquanto C, C++ e Java aceitavam (valor 2) | **corrigido** (4459e5f) + teste cruzado que falha na versão anterior |

## 6. Auditoria matemática e algorítmica

| Afirmação (operacoes.md e METODOLOGIA) | Verificação | Resultado |
|---|---|---|
| C(N) = N(N−1)/2, inclusive N = 0 e N = 1; N−1 passes para N ≥ 1 | fórmulas e contagem instrumentada, exaustiva até N = 6 | correta |
| S = inversões; 0 ≤ S ≤ C; S = C no decrescente distinto; S = 0 no crescente | demonstração (cada troca remove uma inversão) + testes; decrescente com repetidos dá S < C | correta |
| Leituras 2C e escritas 2S (CLASSIC); 2C e 2C (FIXED); 2C subtrações, C adições, C multiplicações e C conversões (FIXED); tabela de exemplos | contagem instrumentada exaustiva; exemplos recalculados (19.800, 1.998.000, 199.980.000, 1.999.998.000.000) | correta |
| O comparador FIXED produz (min, max) e a rede ordena | prova por invariante, princípio 0-1 até N = 14, self-test em 7 perfis | correta |
| CLASSIC e FIXED equivalentes | estados idênticos após **cada** comparador (exaustivo, N ≤ 6) | correta (mais forte que o enunciado) |
| [−10⁶, 10⁶] mantém intermediários em int32 | y − x ∈ [−2·10⁶, 2·10⁶]; limite exato é \|v\| ≤ 2³⁰ − 1; UBSan acusa estouro fora do domínio; com aritmética que dá a volta (Java), o comparador continua correto para todo int32 | correta e conservadora; complementos adicionados |
| Controle de laços e indexação separados | fórmulas: testes externos max(N,1), testes internos C+N−1, incrementos C; avaliações de `j+1`: C+S (CLASSIC) e 2C (FIXED) | acrescentado a `operacoes.md` |
| Contar bool→int à parte | não existe em C (x > y já é int); implícita em C++; condicional em Java; chamada `int()` em Python | coluna mantida como artefato de linguagem (D-04, D-13) |
| "Não inferir instruções, ciclos ou tempo constante" | evidência real abaixo | confirmada |

**Fonte × instruções executadas.** As contagens são de `bench.instructions
--callgrind`, com N = 200, instruções do núcleo por comparação, no valgrind. Não
são tempos.

| Compilador e opção | CLASSIC (cresc. / decresc. / aleat. / repet.) | FIXED (todas) | Assembly do FIXED |
|---|---|---|---|
| gcc 13.3 -O0 | 23,13 / 36,13 / 29,43 / 28,92 | 46,13 | 1 `imul`, 1 `setcc` |
| gcc 13.3 -O3 | 7,06 / 9,06 / 8,03 / 7,95 | 11,07 | 0 `imul`, 2 `cmov` |
| clang 18 -O0 | 22,16 / 30,16 / 26,04 / 25,72 | 38,16 | 1 `imul`, 1 `setcc` |
| clang 18 -O3 | 7,12 / 8,11 / 7,60 / 7,56 | 12,12 | 0 `imul`, 1 `cmov` |

Com gcc -O3, o CLASSIC segue ≈ 7C + 2S. O modelo previu 8,029 e 7,951 para as
entradas aleatória e repetida, com S = 9.639 e 8.862 inversões reais; os valores
medidos foram 8,03 e 7,95.

O FIXED faz uma leitura de memória por comparação, porque o compilador mantém o
máximo em registrador, e não duas como no modelo do fonte.

Conclusão para o projeto: o FIXED tem quantidade **constante** de instruções, mas
**não** "faz a aritmética do fonte" em C/C++ otimizado (decisão D-03).

## 7. Alterações realizadas

| Área | Arquivos | Conteúdo |
|---|---|---|
| Correções | `starter/demo.py`, `starter/summarize.py` | mensagens de limite curtas, pipe fechado, CSV inválido |
| Contrato e dados | `bench/contract.py`, `bench/prng.py`, `bench/inputs.py`, `bench/counts.py` | parser estrito, SplitMix64, entradas com SHA-256, fórmulas e versão instrumentada |
| Implementações | `src/c`, `src/cpp`, `src/java`, `src/python`, `src/rust` | contrato `lob-bench/1`, fases separadas, `--info`, `--self-test`, códigos 0/1/2/3 |
| Build e qualidade | `bench/profiles.py`, `bench/build.py`, `scripts/check_c_cpp.sh`, `bench/instructions.py` | perfis verificados (`optimized`, self-test), sanitizers, valgrind, assembly e callgrind |
| Experimento | `bench/sysinfo.py`, `bench/runner.py`, `bench/validate.py`, `bench/analysis.py`, `bench/plots.py`, `bench/cli.py` | coleta sem dados pessoais, runner serial com timeout e manifesto, validação, estatística descritiva e figuras |
| Testes | `tests/test_contract.py`, `test_inputs.py`, `test_counts.py`, `test_cross_language.py`, `test_instructions.py`, `test_runner.py`, `test_analysis.py` (+3 em `test_starter.py`) | 65 testes no total; 84 depois da seção 16 (`test_validate.py`, `test_analysis_guards.py` e testes de interrupção em `test_runner.py`) |
| Documentação | 14 novos documentos em `docs/` + atualizações de README, ROTEIRO, GUIA_INICIAL, METODOLOGIA (notas, sem alterar o protocolo), APRESENTACAO_DADOS, VALIDACAO_INICIAL e `operacoes.md` (complementos, texto original preservado) | — |
| **Não alterados** | `bubble_sort_benchmark.*`, `LICENSE`, `AGENTS.md`, `docs/PROMPTS.md`, `docs/PROJETO.md` | diff vazio em relação à base |

Estatística: 55 arquivos, 7.116 linhas acrescentadas e 34 removidas (antes deste
relatório).

## 8. Commits (do mais antigo ao mais novo)

`5840034` fix(starter) · `e6afc32` feat(bench) contrato/entradas/contagens ·
`41c20c7` feat(c) · `2be1460` feat(cpp) · `147b6b9` feat(java) · `c534999`
feat(python) · `588ca3e` feat(rust) · `46c84de` build + testes cruzados · `5ce55b4`
verificações C/C++ e instruções · `e9a617c` runner, ambiente, validação, análise e
gráficos · `4b3a50d` fix(bench) pipe · `61d047a`, `2ab4a07`, `1be1536` docs ·
`4459e5f` fix (argumentos com zeros à esquerda; `out/` absoluto) · commit deste relatório.

## 9. Testes efetivamente realizados (comandos e saídas resumidas)

| # | Comando | Resultado real |
|---|---|---|
| T1 | `python3 -m unittest discover -s tests -v` no commit-base (3.13.18, 3.12, 3.11) | 4 testes OK |
| T2 | `python3 -m starter.demo --n 100 --distribution descending --repetitions 5` + `starter.summarize` (base) | 11 linhas; 5 amostras por núcleo |
| T3 | `starter.demo --n 1` / `... \| head` / summarize com `sort_ns` vazio (base) | mensagem de 7.107 caracteres; `BrokenPipeError`; `ValueError`/`KeyError` com traceback |
| T4 | `python3 -m unittest discover -s tests -v` na branch | **Ran 65 tests, OK** (≈16 s, 3.13.18); em 3.11.18 e 3.12.3: OK, 1 teste pulado (NumPy ausente nesses interpretadores) |
| T5 | testes cruzados (dentro de T4) | 7 perfis × (17 entradas × 2 núcleos com saída idêntica ao oráculo; 10 formatos válidos; 22 inválidas → código 2; 13 argumentos inválidos → 2; contagens com zeros à esquerda aceitas; arquivo ausente → 3; `--info`; `--self-test` = 15122 vetores) |
| T6 | gcc/clang `-std=c11 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow ... -Werror`; idem g++/clang++ com `-Wold-style-cast`; `javac -Xlint:all -Werror`; `rustc -D warnings`; `clippy` padrão | sem avisos |
| T7 | `bash scripts/check_c_cpp.sh` | "todas as verificações passaram": gcc/g++ ASan+UBSan em self-test, 20 entradas válidas (N = 0, 1, 2, 17, 100 × 4 distribuições) × 2 núcleos e 5 inválidas; valgrind memcheck sem erros; clang sem as bibliotecas dos sanitizers no ambiente (pulado com aviso) |
| T8 | controles negativos | leitura fora do vetor injetada → ASan `heap-buffer-overflow` (código 99); FIXED com (INT32_MAX, INT32_MIN) → UBSan `signed integer overflow: -2147483648 - 2147483647` (código 98) |
| T9 | `SplittableRandom(seed).nextLong()` (Java 21) × `bench/prng.py` | sementes 0, 42 e 2026, 5 saídas cada: idênticas; 1ª saída da semente 0 = `0xe220a8397b1dcdaf` |
| T10 | `python3 -m bench.instructions --callgrind` (gcc e `--cc clang`) | tabelas da seção 6 |
| T11 | runner de fumaça: 7 perfis, N = 20 e 40, 4 distribuições, 2 sessões | 224 processos, 672 repetições `ok`; `bench.validate` aprovado (avisos: git dirty, PILOTO); `bench.analysis` e 28 figuras geradas e inspecionadas visualmente |
| T12 | todos os comandos de `docs/TUTORIAL_PROGRESSIVO.md` | executados com sucesso (mini piloto: 64 processos, 192 `ok`) |

Os tempos produzidos em T11 e T12 **não são resultados**: ambiente virtualizado,
N pequenos, código com alterações não commitadas. Nenhum CSV de tempo foi
versionado.

## 10. Limitações

- (Superada em 2026-12-09; seção 16.) Sem permissão de escrita no GitHub nesta
  sessão: branch, commits, patch e bundle existem, mas a PR depende do orientador
  (ou de nova autorização).
- Elixir não instalado: avaliado, não implementado (`docs/EXTENSOES.md`).
- Sanitizers do clang indisponíveis no ambiente: verificação só com gcc/g++.
- Windows nativo e macOS não testados; Python 3.10 não testado (3.11–3.13 sim).
- Sem `perf` e sem máquina física dedicada: nenhuma medição de desempenho foi
  feita nem poderia ser defendida aqui.
- A revisão bibliográfica não foi feita (as referências usadas estão em
  `docs/REFERENCIAS.md`, com DOIs conferidos); livros foram conferidos por fontes
  secundárias.
- A eficácia didática dos documentos não foi testada com o estudante.

## 11. Pendências classificadas

| ID | Crit. | Pendência | Critério de aceite |
|---|---|---|---|
| PD1 | P0 | Revisão humana desta branch (PR #4, aberta em 2026-12-09; seção 16) | orientador revisa o diff e os testes rodam na máquina dele |
| PD2 | P1 | Decisões D-02 a D-09 (opções de compilação, FIXED em -O3, Python `int()`, JVM, fases auxiliares, medições curtas, timeouts, ordem) | registro em `docs/DECISOES.md` com data |
| PD3 | P1 | Piloto em máquina física dedicada (backlog P1–P3) | `bench.validate` aprovado; condições anotadas; análise apresentada sem ranking |
| PD4 | P1 | Estabilização da JVM e número de aquecimentos (I2) | análise do `aux.csv` e proposta aprovada |
| PD5 | P1 | Mover o legado para `legacy/` (D-11) | `git mv` em PR próprio; `git log --follow` preserva o histórico |
| PD6 | P2 | Revisão bibliográfica do estudante (I4) | 5+ fontes primárias verificadas |
| PD7 | P2 | Sanitizers com clang em ambiente com `libclang-rt` | `scripts/check_c_cpp.sh` sem avisos de pulo |
| PD8 | P2 | CI só com testes rápidos (D-12) | decisão; se aprovada, workflow do exemplo |
| PD9 | P2 | Testar Python 3.10 e Windows/WSL do estudante | registro no diagnóstico |
| PD10 | P2 | Elixir e JMH (X1, X2), versão instrumentada em C (X3), bootstrap (X4) | conforme backlog |

## 12. Veredictos

| Uso | Veredicto | Justificativa e condições |
|---|---|---|
| **Material didático** | **GO condicionado** | Código testado e documentado, tutorial executado de ponta a ponta. Condição: revisão pedagógica do orientador (linguagem, extensão, ordem dos documentos). |
| **Experimentos piloto** | **GO condicionado** | Infraestrutura completa e validada em execuções de fumaça. Condições: (1) máquina física ociosa, nunca esta VM; (2) aceitar ou ajustar D-02 a D-09; (3) commit limpo antes de medir (o validador avisa se não estiver); (4) N ≤ 3000. |
| **Coleta científica definitiva** | **NO-GO** | Faltam: o piloto, a análise de estabilização e de dispersão, o protocolo congelado (versão e decisões registradas), a revisão independente (Gemini, `docs/PROMPTS.md` seção B) e a aprovação do orientador. |

## 13. Recomendações

1. Revisar e integrar esta branch por PR; depois pedir a auditoria científica
   independente sobre o mesmo commit (prompt B), informando o SHA.
2. Antes do piloto, decidir D-03 e D-04. Elas mudam a interpretação do FIXED: em
   C/C++ otimizado, o compilador transforma o FIXED; em Python, `int()` tem custo
   próprio.
3. Rodar o piloto em uma máquina física e com o runner padrão, preservando a pasta
   `out/<run_id>/` inteira (manifesto e logs são a evidência).
4. Anexar o assembly (`bench.instructions`) de cada máquina e versão de compilador
   aos resultados de C/C++.
5. Formular conclusões por perfil (linguagem + compilador + opções + runtime),
   nunca pela "linguagem" isolada.

## 14. Registro do uso de IA (conforme AGENTS.md)

| Item | Registro |
|---|---|
| Ferramenta | Claude Code, modelo Claude Opus 5.5 (Anthropic) |
| Tarefas | auditoria do repositório e do histórico; demonstrações matemáticas; implementação em C, C++, Java, Python e Rust; ferramentas Python; testes; documentação; este relatório; revisão de publicação, publicação da branch e abertura da PR (seção 16) |
| Decisões humanas pendentes | todas as de `docs/DECISOES.md`; integração da branch (revisão da PR #4); autorização de piloto e coleta |
| Verificação | todos os números deste relatório vêm de comandos executados na sessão (seção 9); referências conferidas em fontes primárias ou oficiais em 2026-12-09 |
| O que não foi feito pela IA | nenhum resultado experimental, conclusão de TCC, merge, force push, alteração de permissões ou de políticas do repositório, acesso ao Stargate ou execução do legado. O push da branch e a abertura da PR só foram feitos depois da autorização explícita do orientador (seção 16) |

## 15. Como integrar sem PR aberta

(Histórico: instruções para o pacote entregue antes da autorização. A branch já
foi publicada e a PR #4 está aberta; ver seção 16.)

Com os arquivos entregues (`audit-claude-engineering.bundle` e o patch), em um
clone do repositório:

```bash
git fetch ../audit-claude-engineering.bundle audit/claude-engineering:audit/claude-engineering
git switch audit/claude-engineering
python3 -m unittest discover -s tests -v
git push -u origin audit/claude-engineering     # depois, abrir a PR para main
```

Alternativa: `git switch -c audit/claude-engineering 5e6415f` e
`git am audit-claude-engineering.patch`.

## 16. Adendo: revisão de publicação (2026-12-09)

Depois da entrega, o orientador autorizou publicar a branch e abrir a PR, pedindo
antes uma revisão em nove itens. Esta seção registra o que foi verificado, o que
foi corrigido e as evidências. Os 16 commits originais (`5840034` … `f3e283a`)
foram preservados. As correções vieram em commits adicionais, sem force push.

### 16.1 Verificações antes da publicação (itens 1 a 3)

| Verificação | Resultado |
|---|---|
| `main` remota | `5e6415f`, igual ao commit-base; nenhuma branch `audit/*` no remoto |
| Bundle entregue | `git bundle verify`: íntegro; contém `f3e283a` e exige `5e6415f` |
| Ancestralidade e árvore | `f3e283a` é ancestral da branch; histórico linear; árvore de trabalho limpa |
| Conflitos | `git merge-tree` com `main`: nenhum |
| Credenciais e dados pessoais | busca por chaves, tokens, e-mails, IPs e caminhos de usuário nos diffs: só um e-mail de exemplo (`docs/GIT_E_IA.md`) e um caminho e um IP fictícios usados nos testes de saneamento |
| Binários e resultados | nenhum binário; nenhum resultado experimental versionado; o único arquivo de dados é `tests/fixtures/cases.json` (casos de teste) |
| Clone limpo de `f3e283a` | 65 testes OK (17,1 s); `check_c_cpp.sh` sem falhas |

### 16.2 Defeitos encontrados e correções (itens 4 a 7)

| ID | Crit. | Defeito em `f3e283a` | Correção | Commits |
|---|---|---|---|---|
| E18 | P0 | O validador conferia o plano por contagens e pelo manifesto de entradas. Não reconstruía a ordem nem conferia posições, sessões planejadas ou o prefixo de uma execução interrompida | correspondência exata: ordem reconstruída a partir dos parâmetros e da semente; cada linha pertence a uma configuração planejada na sua sessão; posições pelos nomes dos logs; entradas e SHA-256; repetições 1..R; coerência com `aux.csv`; execução incompleta só se for prefixo do plano | `770349a` |
| E19 | P0 | A análise não validava os dados; indexava os manifestos por `run_id` e somava as linhas de todas as pastas informadas | validação obrigatória; recusa de diretório ou `run_id` repetido e de execuções incompatíveis (protocolo, contrato, gerador, modo, commit, parâmetros de repetição e de tempo, entradas); execução interrompida só com `--allow-partial`, marcada PARCIAL (coluna `run_status`); as figuras usam as mesmas proteções | `78c5962`, `8ac115b` |
| E20 | P1 | A documentação dizia que o runner implementava "30 s por repetição"; o limite é do processo inteiro | semântica documentada (CONTRATO 6.1); a nota da METODOLOGIA marca o requisito como parcial; D-08 com opções; repetições acima do orçamento contadas em `over_rep_budget` e acusadas pelo validador | `1e2839c`, `3bf98bd` |
| E21 | P1 | Um Ctrl+C entre a gravação das linhas e a do log deixava a pasta incoerente (linhas sem log), e o validador novo a reprovaria | cada bloco é gravado com o SIGINT adiado (`defer_interrupt`) | `1e2839c`, `19160df` |
| E22 | P2 | A mensagem de diretório repetido mostrava o caminho absoluto, que pode conter o nome do usuário (AGENTS.md) | a mensagem mostra o caminho como foi digitado | `8ac115b` |

Validador antigo × novo nos cenários dos 10 testes novos (quantidade de erros
encontrados; em negrito, adulterações aceitas sem erro pelo antigo):

| Cenário | Antigo | Novo |
|---|---|---|
| execução íntegra | 0 | 0 |
| configuração planejada sem dados | 1 (só a contagem: "23 de 24") | 1 |
| linhas de uma configuração movidas para outra sessão | 3 (duplicatas e contagem) | 7 |
| semente, perfil e repetição fora do plano | 8 | 16 |
| ordem do manifesto trocada | **0** | 1 |
| semente da ordem alterada | **0** | 1 |
| log em posição diferente da planejada | **0** | 1 |
| entrada retirada do plano | 8 | 9 |
| SHA-256 adulterado em uma linha | 1 | 1 |
| tempo divergente entre `aux.csv` e `raw.csv` | 1 | 1 |
| aquecimento faltando no `aux.csv` | **0** | 1 |
| interrompida, prefixo do plano (válida) | 0 | 0 |
| interrompida, configuração faltando no meio | **0** | 1 |
| `over_rep_budget` divergente (campo novo) | 0 | 1 |
| repetição acima do orçamento, manifesto coerente | 0 | 0 (com aviso) |

Com o validador antigo, 9 dos 10 testes falham: onde ele também reprova, a mensagem
aponta um sintoma (contagem, entrada sem registro), não a causa. Com o novo, os 10
passam.

### 16.3 Timeout: o que o runner garante (item 6)

- Há um único limite por processo (uma configuração em uma sessão):
  `min(--timeout, (W + R) × --rep-budget + 10 s)`, contado desde o início do
  processo. Com os padrões, 460 s.
- Não existe limite individual por repetição. Uma repetição pode passar de 30 s
  sem ser interrompida, ou ser interrompida antes de 30 s se as anteriores
  consumiram o limite.
- O "30 s por repetição" da METODOLOGIA fica **parcialmente atendido** (R21 = P).
  As repetições acima do orçamento são contadas e acusadas, sem reclassificação; a
  D-08 traz as opções (a) manter, (b) reclassificar depois e (c) limitar dentro
  dos programas, com contrato `lob-bench/2`.

### 16.4 Testes efetivamente realizados na revisão

| # | Comando | Resultado real |
|---|---|---|
| T13 | suíte completa e `check_c_cpp.sh` em clone limpo de `f3e283a` | 65 testes OK (17,1 s); verificações sem falhas |
| T14 | `tests/test_validate.py` com o validador de `f3e283a` e com o novo | antigo: 9 de 10 falham; novo: 10 de 10 OK (tabela da seção 16.2) |
| T15 | mesma execução (1 sessão, 2 repetições por núcleo) informada duas vezes à análise de `f3e283a` | `samples = 4` por núcleo, sem aviso; a nova análise recusa |
| T16 | SIGINT enviado dentro de `defer_interrupt`; controle negativo sem o adiamento | com adiamento, o bloco termina e o `KeyboardInterrupt` vem depois; sem, o bloco é cortado |
| T17 | suíte completa em clone limpo de `8ac115b` (último commit de código), Python 3.13.18, 3.12.3 e 3.11.18 | 84 testes OK (18,7 s em 3.13.18); 3.12.3 e 3.11.18: OK com 2 pulados (NumPy e matplotlib ausentes); árvore limpa depois |
| T18 | `bash scripts/check_c_cpp.sh` no mesmo clone | todas as verificações passaram; sanitizers do clang pulados com aviso (bibliotecas ausentes no ambiente) |
| T19 | fumaça no mesmo clone: 6 perfis padrão, N = 20 e 40, 4 distribuições, semente 42, 2 sessões, W = 1, R = 2 | 192 processos, 384 repetições `ok`; validação aprovada (aviso: PILOTO); análise e 28 figuras |
| T20 | mini piloto do tutorial (`c-O3` e `python`, N = 100 e 300) com validação, análise e figuras; depois, a mesma execução 2× e a combinação com T19 | 64 processos, 192 `ok`, tudo aprovado; as duas combinações recusadas com código 2 ("diretório informado mais de uma vez: out/mini-teste"; "conjuntos incompatíveis: ... parâmetro repetitions") |
| T21 | `python3 -m bench.runner --machine-label doc-check --dry-run` | "limite do processo inteiro 460 s (não é limite por repetição)" |

Os tempos de T19 e T20 **não são resultados**: ambiente virtualizado e N
pequenos. Nada foi versionado.

### 16.5 Publicação (item 8)

- Push sem force: `git push -u origin audit/claude-engineering` criou a branch no
  remoto em `8ac115b`.
- PR #4 aberta para `main` pela API REST do GitHub: https://github.com/Lucas-Sperotto/logic-operations-benchmark/pull/4
- Não houve merge. Nenhum revisor, rótulo ou política do repositório foi
  alterado.
- Este adendo e a matriz de rastreabilidade entram no commit seguinte ao da
  abertura da PR.

### 16.6 Pendências e veredictos

- A PD1 passa a ser a revisão humana da PR #4 (P0).
- A D-08 ganhou as opções (a), (b) e (c); a escolha entra na PD2.
- Os veredictos da seção 12 não mudam. As correções reforçam a integridade dos
  dados para o piloto, porque a análise agora só aceita execuções validadas.

### 16.7 Registro do uso de IA nesta etapa

Mesma ferramenta e modelo da seção 14.

- **Tarefas:** verificações antes da publicação; correções do validador, da
  análise e da documentação do timeout; testes; publicação da branch e abertura
  da PR.
- **Decisão humana:** o orientador autorizou explicitamente publicar a branch e
  abrir a PR.
- **Não foi feito:** merge, force push, alteração de políticas ou permissões,
  coleta científica ou acesso ao Stargate.
