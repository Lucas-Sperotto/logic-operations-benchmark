# Matriz de rastreabilidade

Requisito → documentação → implementação → teste → evidência → status, na data da
auditoria (2026-12-09, branch `audit/claude-engineering`). Fontes dos requisitos:
`AGENTS.md`, `docs/PROJETO.md`, `docs/METODOLOGIA.md`, `operacoes.md`,
`docs/PROMPTS.md` (seção A) e o pedido do orientador.

Status: **C** = conforme; **P** = parcial; **NC** = não conforme; **D** = pendente
de decisão ou de etapa futura. "Evidência" aponta o comando efetivamente executado
na auditoria (detalhes em `docs/audits/CLAUDE_ENGINEERING.md`).

Atualizada na revisão de publicação (2026-12-09, commits `1e2839c` a `8ac115b`;
relatório, seção 16): R17, R21, R23, R29, R30 e R37 revistos; R42 a R45 novos.

| ID | Requisito (fonte) | Documentação | Implementação | Teste | Evidência | Status |
|---|---|---|---|---|---|---|
| R01 | CLASSIC sem parada antecipada (operacoes) | operacoes.md; CONTRATO §5 | `src/*/kernels*`, `starter/kernels.py` | `test_counts`, `test_cross_language`, `--self-test` | 7 perfis × 15122 vetores; saídas idênticas | C |
| R02 | FIXED com 2 escritas e aritmética por par (operacoes) | idem | idem | idem | idem | C |
| R03 | Equivalência CLASSIC/FIXED; prova de ordenação (PROMPTS A.2) | operacoes.md (seção da auditoria) | `bench/counts.py` (`trace`) | `test_classic_and_fixed_identical_after_every_comparator`, `test_zero_one_principle_up_to_14` | testes OK | C |
| R04 | C = N(N-1)/2; S = inversões; tabela de operações (operacoes) | operacoes.md | `bench/counts.py` | `test_instrumented_counts_match_formulas_exhaustively` | todos os vetores até N = 6 sobre {-1,0,1} | C |
| R05 | Estouro: domínio seguro em int32; contadores de 64 bits (operacoes) | operacoes.md; CONTRATO §2 | domínio no parser; contagens em Python | `OverflowTests`; UBSan | controle negativo: UBSan acusa estouro fora do domínio | C |
| R06 | Controle de laços e indexação separados (PROMPTS A.2) | operacoes.md | `loop_counts`, `instrumented` | `test_loop_counts_edge_cases`, teste exaustivo | testes OK | C |
| R07 | Implementações equivalentes em C, C++, Java, Python (PROJETO 3) | CONTRATO; EXPLICANDO_O_CODIGO | `src/c`, `src/cpp`, `src/java`, `src/python` | `test_cross_language` | 17 entradas × 2 núcleos × perfis, bytes idênticos | C |
| R08 | Rust e Elixir como extensões opcionais (pedido) | EXTENSOES.md | `src/rust` (experimental) | `test_cross_language` (rust-O3) | Rust OK; Elixir sem ambiente | P (D-01) |
| R09 | Sem sort nativo no núcleo; oráculo fora da medição (AGENTS) | CONTRATO §5 | harness de cada linguagem | revisão + testes | — | C |
| R10 | Contrato de entrada: N + N inteiros, domínio, N ≤ 10⁶ (METODOLOGIA) | CONTRATO §2 | `bench/contract.py` + 5 leitores | `test_contract`, `test_invalid_inputs_exit_2` | 22 inválidas → código 2 em todos os perfis | C |
| R11 | Entradas geradas uma vez, sementes explícitas, SHA-256, mesmos bytes (METODOLOGIA) | CONTRATO §6 | `bench/inputs.py`, `bench/prng.py` | `test_inputs` | SplitMix64 = `SplittableRandom` (Java 21); hashes-ouro | C |
| R12 | Relógios monotônicos por linguagem (METODOLOGIA) | CONTRATO §5; REFERENCIAS | harnesses | `--info` | resolução reportada (1 ns no ambiente) | C |
| R13 | Separar alocação, inicialização, ordenação, validação e liberação (pedido) | CONTRATO §5 | harnesses; `aux.csv` | `check_csv` nos testes cruzados | `free_ns` vazio só em Java | C (D-06) |
| R14 | Cópia nova por repetição; nada além do núcleo na região medida (METODOLOGIA) | EXPLICANDO_O_CODIGO | barreiras, unidade separada | revisão; `bench.instructions` | assembly inspecionado | C |
| R15 | Validação integral: ordem e multiconjunto (METODOLOGIA) | CONTRATO | `memcmp`/`equals`/`==` com oráculo | testes cruzados | — | C |
| R16 | C/C++: avisos e sanitizers separados da medição (AGENTS) | DIAGNOSTICO_DE_ERROS | `scripts/check_c_cpp.sh` | o próprio script | gcc/g++ ASan+UBSan OK; clang sem bibliotecas de sanitizer no ambiente | P (clang não verificado) |
| R17 | Testes: vazio, iguais, negativos, limites, duplicados, inválidos, exaustivos, cruzados (AGENTS, PROMPTS A.3) | — | `tests/` | 84 testes (65 na auditoria + 19 da revisão de publicação) | clone limpo de `8ac115b`: `Ran 84 tests ... OK` (3.13.18); 3.12.3 e 3.11.18 OK com 2 pulados (NumPy e matplotlib ausentes) | C |
| R18 | Perfis -O0/-O3, JVM e Python registrados (METODOLOGIA) | profiles.py | `bench/profiles.py`, `bench/build.py` | `test_info` | `optimized` conferido | C (D-02) |
| R19 | 5 aquecimentos, 10 repetições, ≥ 3 sessões (METODOLOGIA) | METODOLOGIA (notas) | padrões do runner | `test_runner` | — | C |
| R20 | Piloto N = 100…3000; expansão só após avaliação (METODOLOGIA) | METODOLOGIA (notas) | limite + `--allow-large` | `test_refusals` | — | C |
| R21 | Orçamento de tempo ("30 s por repetição e 10 min por configuração"); timeout registrado, não tratado como tempo (METODOLOGIA) | CONTRATO §6.1; DECISOES D-08 | `execute`, `result_rows`; `over_rep_budget` | `test_timeout_keeps_partial_rows`; `test_repetitions_over_budget_are_counted_and_warned` | timeout real de 2 s preserva linha já emitida; o limite é por processo, e repetição acima de 30 s só é contada e acusada | P (D-08: não há limite individual por repetição) |
| R22 | Ordem dos perfis variada em blocos, com semente (METODOLOGIA) | METODOLOGIA (notas) | `session_order` | `OrderTests` | — | C |
| R23 | CSV bruto exatamente nas colunas do protocolo; status; `sort_ns` vazio (METODOLOGIA) | CONTRATO §6 | `RAW_FIELDS`; `bench/validate.py` (ver R42) | `test_small_real_run...`; `tests/test_validate.py` | execução ponta a ponta + adulteração detectada | C |
| R24 | `expected_writes`: 2 × inversões (CLASSIC) e N(N-1) (FIXED) (METODOLOGIA) | CONTRATO §6 | runner + validador | e2e | conferido contra inversões do arquivo | C |
| R25 | `out/<run_id>/` com raw, system_info, manifest, logs e derivados (METODOLOGIA) | CONTRATO §6 | runner | e2e | execução de fumaça (224 processos) validada | C |
| R26 | Manifesto: commit, versões, comandos, hashes, política, ordem, máquina, data (METODOLOGIA) | CONTRATO §6 | runner + build | e2e | — | C |
| R27 | Sem hostname, usuário ou caminhos pessoais (AGENTS) | sysinfo.py | `bench/sysinfo.py`, logs saneados | `test_sysinfo_has_no_personal_identifiers` | conferido no ambiente | C |
| R28 | Contadores em versão instrumentada separada (METODOLOGIA) | operacoes.md | `bench/counts.py` | `test_counts` | — | C (versão em C: backlog X3) |
| R29 | Mediana, IQR, mín./máx., n, ns/comparação, comparações/s, razões, estratificação (METODOLOGIA, APRESENTACAO_DADOS) | APRESENTACAO_DADOS | `bench/analysis.py` (só dados validados e compatíveis: R43) | `test_analysis` (inclui comparação com NumPy) | — | C (IC: backlog X4) |
| R30 | Gráficos de dados reais, unidades, metadados, falhas (APRESENTACAO_DADOS) | APRESENTACAO_DADOS | `bench/plots.py` (mesmas proteções da análise: R43) | e2e e `test_plots_also_refuse_unvalidated_runs` (se matplotlib) | figuras da execução de fumaça inspecionadas; 28 figuras na fumaça da revisão de publicação | C |
| R31 | Não inventar resultados; separar demo de experimento (AGENTS) | README; relatório | aviso PILOTO; nenhum tempo versionado | — | nenhum CSV de tempo no Git | C |
| R32 | Documentação para quem retoma a programação, glossário, exemplos progressivos (pedido) | GUIA_INICIAL, TUTORIAL_PROGRESSIVO, GLOSSARIO, EXPLICANDO_O_CODIGO, DIAGNOSTICO_DE_ERROS | — | comandos do tutorial executados na auditoria | — | C (revisão pedagógica do orientador: D) |
| R33 | Git, branches, commits, PRs e trabalho com IA; registro de uso de IA (pedido, AGENTS) | GIT_E_IA | — | — | registro no relatório | C |
| R34 | Matriz de rastreabilidade, P0/P1/P2, GO/NO-GO (pedido) | este documento; relatório | — | — | — | C |
| R35 | Uso futuro do Stargate sem acesso agora (pedido) | STARGATE.md | `--cpu-affinity`, `--machine-label`, `--notes` | — | nenhum acesso ao cluster | C (plano) |
| R36 | Preservar legado, autoria e licença MIT (AGENTS) | README | arquivos históricos intocados | `git diff main -- bubble_sort_benchmark.*` vazio | — | C |
| R37 | Branch própria, commits pequenos e PR para `main` (PROMPTS A) | — | branch `audit/claude-engineering` | — | publicação autorizada pelo orientador em 2026-12-09; branch publicada sem force push, com os 16 commits originais preservados; PR #4 aberta para `main` (https://github.com/Lucas-Sperotto/logic-operations-benchmark/pull/4), sem merge | C (falta a revisão humana) |
| R38 | Fontes verificáveis com DOI/URL e data (AGENTS) | REFERENCIAS.md | — | — | DOIs e URLs conferidos em 2026-12-09 | P (revisão do estudante: I4) |
| R39 | CI apenas com testes rápidos, se sugerida (PROMPTS A.4) | DECISOES D-12 | não adicionada | — | — | D |
| R40 | Hipóteses do PROJETO testadas | PROJETO | infraestrutura pronta | — | nenhuma coleta realizada | D (piloto) |
| R41 | Aprovação do orientador antes da coleta definitiva (METODOLOGIA) | METODOLOGIA | trava `--allow-large`; aviso PILOTO | — | — | D |
| R42 | Correspondência exata entre planejado e executado: sessões, ordem, posições, configurações, entradas, SHA-256 e repetições (pedido de publicação, item 4) | CONTRATO §6.2 | `bench/validate.py` (`expected_order`, `validate_run`) | `tests/test_validate.py` (10 testes) | com o validador de `f3e283a`, 9 dos 10 testes falham e 5 adulterações passam sem erro; com o novo, os 10 passam | C |
| R43 | Análise sem `run_id` duplicado, sem mistura de conjuntos incompatíveis e só com dados validados (pedido de publicação, item 5) | CONTRATO §6.2; APRESENTACAO_DADOS | `bench/analysis.py` (`load_runs`, `compatibility_signature`); `bench/plots.py` | `tests/test_analysis_guards.py` (7 testes) | em `f3e283a`, a mesma execução informada 2× gerava 4 amostras por núcleo em vez de 2; agora a análise recusa, com código 2 (também pela linha de comando) | C |
| R44 | Documentação do timeout coerente com a implementação: limite por processo, não por repetição (pedido de publicação, item 6) | CONTRATO §6.1; DECISOES D-08; GLOSSARIO; DIAGNOSTICO_DE_ERROS; EXPLICANDO_O_CODIGO; METODOLOGIA (notas); AMEACAS_VALIDADE | docstring, `--help` e plano impresso pelo runner | revisão; R21 | `--dry-run` imprime "limite do processo inteiro 460 s (não é limite por repetição)" | C |
| R45 | Falhas e interrupções registradas sem corromper os dados (PROMPTS A.4: testar falhas e limites) | CONTRATO §6; EXPLICANDO_O_CODIGO | `defer_interrupt`; status `interrupted` | `InterruptTests` (2 testes) | controle negativo: sem o adiamento, o Ctrl+C corta o bloco de gravação; execução interrompida validada como prefixo | C |

## Adendo — revisão integrada de entrega

| Verificação adicional | Evidência | Status |
|---|---|---|
| CSV com campos ausentes/excedentes; aux fora de faixa; contagens vazias | bench/validate.py e novos cenários em tests/test_validate.py | implementado; reexecução integral pendente |
| Núcleos equivalentes nos seis perfis padrão | revisão estática e 72 verificações locais no patch original; hashes dos núcleos conferidos | verificado no escopo registrado |
| Entrada progressiva e dependências opcionais | docs/COMECE_AQUI.md, requirements-analysis.txt | documentado; instalação limpa pendente |
| Auditoria independente Gemini | metadados, sem leitura de código, testes ou fontes externas | parcial conceitual |
| Gate de coleta definitiva | docs/REVISAO (ver docs/audits/REVISAO_INTEGRADA_20261209.md), DECISOES.md | NO-GO |
