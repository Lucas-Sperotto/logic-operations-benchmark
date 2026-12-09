# Ameaças à validade experimental

Lista de trabalho para o projeto e o relatório final. Para cada ameaça: o que a
infraestrutura já faz e o que continua dependendo do protocolo, do orientador ou
da discussão no texto. Nada aqui é resultado: são riscos a controlar e discutir.

## Validade interna — o tempo medido é mesmo do núcleo?

| Ameaça | Mitigação implementada | Risco residual / ação |
|---|---|---|
| Relógio inadequado (tempo de CPU, relógio de parede ajustável) | relógios monotônicos em todas as linguagens (`docs/CONTRATO.md`); resolução registrada em `--info` e `system_info.json` | medir a resolução prática (backlog I5) |
| Cópia, validação ou E/S dentro da região medida | fases separadas; barreira de compilador em C/C++, `black_box` em Rust; núcleo em unidade de tradução separada | revisar o assembly ao mudar opções de compilação |
| Eliminação do trabalho pelo otimizador | o resultado é validado integralmente depois; chamada opaca ao núcleo | — |
| Ordenar vetor já ordenado | cópia nova da mesma entrada a cada repetição | — |
| Aquecimento e JIT (Java) | 5 aquecimentos por padrão; aquecimentos gravados em `aux.csv` | JIT nem sempre estabiliza (Barrett et al., 2017): analisar a estabilização (backlog I2, decisão D-05) |
| Coletor de lixo e alocação em Java | o núcleo não aloca; alocação é fase separada | GC concorrente ainda pode ocorrer; considerar `-Xlog:gc` (D-05) |
| Interferência de outros processos, energia, temperatura | execução serial, um processo por configuração; carga média registrada no início e no fim; afinidade opcional (`--cpu-affinity`) | não há controle de governador/turbo pelo runner (exigiria privilégios): registrar e, se possível, fixar manualmente com autorização |
| Efeitos de ordem (aquecimento térmico, cache do sistema) | ordem em blocos embaralhada com semente registrada; várias sessões | sessões em momentos diferentes na coleta definitiva (D-14) |
| Viés de medição por detalhes "inócuos" (tamanho do ambiente, ordem de ligação, alinhamento) | ambiente registrado; mesmo binário em todas as repetições | Mytkowicz et al. (2009) mostram que isso pode inverter conclusões: discutir e, se possível, variar o arranjo experimental |
| Medições muito curtas (N pequeno) | marcação `short_measurement` na análise | decisão D-07 |
| Limite de tempo por processo, não por repetição | `over_rep_budget` no manifesto e aviso do validador | uma repetição lenta pode entrar nos dados sem interrupção; decisão D-08 |
| Variáveis de ambiente que alteram runtimes (`JAVA_TOOL_OPTIONS` etc.) | registradas e saneadas no `system_info.json` | medir sem elas sempre que possível |

## Validade de construto — medimos o que dizemos medir?

| Ameaça | Situação |
|---|---|
| "Operações no fonte" não são instruções de máquina | evidência na auditoria: com gcc 13.3 `-O3`, o FIXED não tem multiplicação (vira `cmov`) e executa ~11 instruções por comparação, contra ~7–9 do CLASSIC. Nunca inferir instruções, ciclos ou acessos físicos a partir de `operacoes.md` |
| FIXED "de carga fixa" | a quantidade de operações é fixa **no fonte**; tempo, instruções e acessos físicos não são garantidos constantes. Determinismo ≠ tempo constante |
| `ns por comparação` como "custo de uma comparação" | é uma média que inclui laços, acessos à memória, previsão de desvios; não é latência de uma comparação |
| Representação dos dados | Python usa inteiros de precisão arbitrária e listas de ponteiros; Java e Rust verificam limites de índice; Java zera memória ao alocar: as linguagens não fazem "a mesma coisa" na máquina, mesmo com o mesmo algoritmo |
| Conversão bool→int | não existe em C; é implícita em C++; expressão condicional em Java; chamada `int()` em Python (D-04, D-13) |
| Comparar linguagens ou "implementações + compilador + runtime + opções"? | o objeto medido é sempre o conjunto (perfil); conclusões devem ser formuladas por perfil, não por linguagem isolada |

## Validade externa — até onde os resultados se generalizam?

| Limitação | Comentário |
|---|---|
| Uma máquina por vez | resultados valem para aquela CPU, sistema e versões; não misturar máquinas sem estratificar (o `machine_label` existe para isso) |
| Um algoritmo quadrático simples, inteiros, execução serial | não representa aplicações reais, nem paralelismo, nem outros tipos de dados |
| Faixa de N | tamanhos pequenos cabem em cache; N grandes mudam o regime de memória. Escolher os tamanhos considerando os caches registrados |
| Versões de compiladores e runtimes | o comportamento do otimizador muda entre versões (ex.: gcc × clang já diferem no assembly do CLASSIC) |
| Ambiente virtualizado/WSL/contêiner | registrado (`virtualization` no `system_info.json`); a auditoria rodou em VM KVM com 2 vCPUs, inadequada para medição |

## Validade de conclusão — as inferências se sustentam?

| Ameaça | Mitigação / ação |
|---|---|
| Pseudorreplicação: repetições no mesmo processo não são independentes | análise por sessão (faixa das medianas por sessão); unidades independentes = processos/sessões (Kalibera e Jones, 2013) |
| Poucas sessões para intervalos de confiança | com 3 sessões, bootstrap é instável (`docs/APRESENTACAO_DADOS.md`); preferir estatística descritiva no piloto |
| Valores atípicos removidos por conveniência | nenhuma amostra é removida automaticamente; falhas e timeouts ficam registrados com status próprio |
| Dados duplicados, incompletos ou de protocolos diferentes misturados na análise | validação obrigatória com correspondência exata ao plano; recusa de `run_id` repetido e de execuções incompatíveis; dados parciais só com marcação explícita |
| Comparações múltiplas e escolha seletiva de resultados | apresentar todas as configurações planejadas; plano de análise antes da coleta definitiva |
| Razões entre medianas sem incerteza | reportar a dispersão de cada perfil junto da razão; considerar intervalos para a razão (Kalibera e Jones, 2013) na coleta definitiva |
| Atribuir causa à "linguagem" | diferenças podem vir do compilador, das opções, do runtime, da representação ou do hardware: formular hipóteses e não conclusões causais |

## Referências (verificadas em 2026-12-09)

- MYTKOWICZ, T.; DIWAN, A.; HAUSWIRTH, M.; SWEENEY, P. F. Producing wrong data
  without doing anything obviously wrong! In: ASPLOS '09. ACM, 2009. p. 265–276.
  DOI: 10.1145/1508244.1508275.
- GEORGES, A.; BUYTAERT, D.; EECKHOUT, L. Statistically rigorous Java performance
  evaluation. In: OOPSLA '07. ACM, 2007. p. 57–76. DOI: 10.1145/1297027.1297033.
- KALIBERA, T.; JONES, R. Rigorous benchmarking in reasonable time. In: ISMM '13.
  ACM, 2013. p. 63–74. DOI: 10.1145/2464157.2464160.
- BARRETT, E.; BOLZ-TEREICK, C. F.; KILLICK, R.; MOUNT, S.; TRATT, L. Virtual
  machine warmup blows hot and cold. Proceedings of the ACM on Programming
  Languages, v. 1, n. OOPSLA, artigo 52, 2017. DOI: 10.1145/3133876.

A lista completa está em `docs/REFERENCIAS.md`. A revisão bibliográfica do
trabalho é tarefa do estudante (backlog I4).
