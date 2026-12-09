# Protocolo experimental v0.1 — proposta

## Núcleos
- **FIXED** (principal para independência da ordem): Bubble Sort com comparação-troca aritmética e duas escritas incondicionais por par, conforme [operacoes.md](../operacoes.md).
- **CLASSIC** (controle e continuidade): Bubble Sort sem parada antecipada, troca condicional. Cenário decrescente distinto garante todas as trocas. Medir também crescente, aleatório, repetidos.
- Sem paralelismo, bibliotecas de ordenação, redução adaptativa de passes ou alteração do contrato. Documentar representação e opções de compilação.

## Entrada
Vetores de inteiros em [-1000000,1000000], no formato texto UTF-8: primeiro N, depois exatamente N inteiros separados por espaços ou novas linhas; sem cabeçalhos extras. Tamanho 0 válido em testes de correção. Para medições N >= 2. Valores crescentes/decrescentes distintos: 1..N ou N..1; limitar N a 1000000. Gerar aleatórios e repetidos uma única vez com script versionado e sementes explícitas (ex. 42, 43, 44), guardar arquivos/sha256 e reutilizar os mesmos bytes em todas as linguagens. Registrar gerador e versão; não confiar em PRNGs nativos distintos. Casos repetidos usam domínio pequeno, ex. [-8,8]. O manifesto deve registrar distribuição e semente quando aplicável.

## Perfis e controles
C/C++ com -O0 e -O3 como perfis separados; Java com JVM e flags registradas; Python com implementação e versão registradas (CPython inicialmente). Usar tipos assinados de 32 bits quando disponíveis; Python int não é representação equivalente, declarar isso. Mesmo hardware, SO, núcleo e configuração de energia sempre que possível; execução exclusiva serial, afinidade registrada quando viável. Não misturar resultados de máquinas sem estratificação. Registrar CPU, RAM, SO/kernel, compiladores, runtimes, flags, commit e condições de execução. No Stargate usar um nó por comparação, sem trabalhos concorrentes e com autorização. Medições de hardware via perf são opcionais, fora do requisito mínimo; registrar disponibilidade, permissões e limitações.

## Medição
- Usar relógio monotônico de tempo decorrido: clock_gettime(CLOCK_MONOTONIC) em C/Linux; steady_clock em C++; System.nanoTime em Java; perf_counter_ns em Python. Converter para ns.
- Carregar, alocar/copiar vetor original, aquecer, validar e gravar resultados fora do intervalo de ordenação. Cada repetição recebe uma cópia nova da mesma entrada; consumir e validar o resultado fora da região medida para impedir eliminação indevida. Nunca cronometrar ordenação de vetor já modificado por uma execução anterior.
- Executar piloto N=100, 300, 1000, 3000. Expandir para 10000 e acima somente após avaliar tempos; orçamento inicial sugerido de 30 s por repetição e 10 min por configuração. Timeouts registrados, não tratados como tempos concluídos. Não executar automaticamente os tamanhos históricos de milhões.
- Começar com 5 aquecimentos e 10 repetições medidas em cada configuração; para JVM, avaliar estabilização e ajustar de modo documentado antes da coleta definitiva. Repetir em múltiplas sessões/processos independentes (mínimo proposto: 3). Para medidas muito curtas, usar N maior ou lotes de cópias novas, registrar a estratégia; nunca incluir cópia/validação na região medida sem mudar explicitamente a métrica.
- Variar a ordem dos perfis em blocos com semente registrada; guardar todas as amostras. Registrar falhas/timeout e não remover outliers sem justificativa predefinida.
- Contadores de operações: executar versão instrumentada separada, não inserir contadores no núcleo cronometrado. Validar a contagem teórica e a equivalência dos resultados.

## Correção
Comparar todo vetor resultante com uma ordenação de referência do mesmo vetor de entrada (fora da medição). Isso valida ordem e preservação do multiconjunto, não somente monotonicidade. Casos 0, 1, 2, iguais, negativos, repetidos, crescente, decrescente e extremos do domínio; testar exaustivamente permutações pequenas. As entradas e saídas da referência devem ser iguais entre linguagens. Falha implica excluir a amostra da análise de desempenho e registrar causa. Testar C/C++ com warnings e sanitizers em perfil separado.

## Saídas propostas
CSV bruto com uma linha por repetição:
```csv
run_id,session,language,profile,kernel,n,distribution,seed,input_sha256,repetition,sort_ns,comparisons,expected_writes,status
```
status: ok, invalid, timeout, error; sort_ns vazio para execução sem tempo válido; seed vazio para entrada determinística. Contagens teóricas rotuladas como tal. Para CLASSIC, expected_writes = 2 * inversões, obtidas fora do cronômetro (ou vazio se não calculado); FIXED = N(N-1). Não gravar tempo zero como substituto de dado ausente.

`out/<run_id>/`: raw.csv, system_info.json, run_manifest.json, logs, gráficos derivados. Manifesto com commit, versões, comandos/flags, hashes, política de warm-up, repetições, limites, ordem experimental, máquina e data. Separar resultados brutos de derivados; não versionar binários ou arquivos enormes.

## Análise
Mediana, IQR, mínimo/máximo e quantidade de amostras por configuração; apresentar dispersão e, se adequado, IC via bootstrap por sessão. Curvas tempo versus N (linear/log-log), ns/comparação, comparações/s e razões de tempo com baseline explicitado (ex. C -O3), sempre no mesmo kernel, N, entrada e máquina. Comparar distribuições dentro de cada perfil. Usar dados censurados/timeout de forma transparente. Não concluir superioridade universal nem inferir instruções da CPU a partir das contagens do fonte.

## Gate antes da coleta definitiva
Aprovação do orientador: especificação, testes equivalentes, piloto, protocolo congelado e formato de resultados. Qualquer alteração posterior deve ser versionada.
