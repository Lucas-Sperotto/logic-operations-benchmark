# Apresentação e análise de resultados

A demonstração Python gera CSV didático; não corresponde ao contrato completo da metodologia. Nenhuma tabela de exemplo é resultado medido. Não use demonstração como conclusão científica.

## Planejar a coleta
Uma linha por repetição, unidade ns; manifesto da máquina/commit/flags; entradas idênticas e hashes; guardar falhas e timeouts. Comparar perfis no mesmo kernel, N, distribuição, entrada e máquina. Separar resultados de CLASSIC e FIXED. Não misturar medidas por relógio de CPU e relógio de parede.

## Tabelas propostas
- Caracterização do ambiente: CPU, RAM, SO, compilador/runtime, flags, energia e afinidade, dados faltantes.
- Contagem teórica: N, comparações, escritas, aritmética e hipótese de contagem.
- Desempenho: linguagem/perfil, kernel, N, distribuição, número de amostras válidas e falhas, mediana, IQR, min/max.
- Razões: tempo do perfil / tempo do baseline definido no mesmo grupo; deixar indefinido quando baseline indisponível. Vazão = C/(tempo em segundos); ns/comparação = tempo_ns/C. Não calcular para C=0 ou tempo inválido.

## Figuras propostas
1. Tempo versus N: eixos identificados e unidades, curvas por perfil e painéis por kernel/distribuição; escala log-log quando útil, sem zeros.
2. Dispersão: pontos brutos ou boxplots por configuração, incluindo amostras e definição das barras.
3. ns/comparação versus N: investigar efeitos de memória, runtime e otimização; não chamar de latência isolada de uma comparação.
4. Razões de desempenho: baseline identificado, mesmos grupos; incluir variabilidade e não juntar máquinas.
5. Efeito da distribuição: comparar crescente, decrescente, aleatória e repetidos dentro de cada perfil.

Usar dados brutos imutáveis e scripts versionados; tabelas/figuras reproduzíveis, legendas acessíveis, sem 3D ou seleção conveniente de resultados. Não desenhar gráficos fictícios sem rótulo explícito de simulação. Usar estatística descritiva inicialmente; inferência exige unidades independentes e análise de autocorrelação. Com apenas três sessões, IC bootstrap pode ser instável. Discutir ameaças à validade interna, externa, de construto e de conclusão.

## Como gerar as tabelas e figuras (implementado em 2026-12-09)

```bash
python3 -m bench.validate out/<run_id>      # primeiro: o diretório está íntegro?
python3 -m bench.analysis out/<run_id>      # derived/summary.csv e derived/summary.md
python3 -m bench.plots out/<run_id>         # derived/figures/*.png (requer matplotlib)
```

- `summary.csv` traz, por configuração: amostras por status, mediana, Q1, Q3, IQR,
  IQR relativo, mínimo, máximo, faixa das medianas por sessão, ns por comparação,
  comparações por segundo e razão para o perfil de referência (`--baseline`,
  padrão `c-O3`, no mesmo núcleo, N, distribuição, semente e execução).
- Figuras: tempo × N (log-log, barras = IQR), ns por comparação × N, razão × N,
  efeito da distribuição dentro de cada perfil e dispersão de todas as amostras no
  maior N. Cores fixas por perfil (paleta validada para daltonismo) e marcadores
  diferentes, para não depender só de cor; a tabela `summary.csv` é a versão em texto.
- Execuções de piloto levam o aviso **PILOTO** no título de toda figura e no
  `summary.md`. Nas figuras, as sementes de `random`/`repeated` são agregadas; a
  tabela mantém cada semente separada.
- Proteções: só entram execuções aprovadas pelo validador; diretório ou `run_id`
  repetido é recusado (evita amostras em dobro); várias execuções só são
  analisadas juntas se forem compatíveis (mesmo protocolo, commit, parâmetros de
  repetição e de tempo, entradas) — máquinas diferentes podem ser combinadas, e
  cada linha do resumo continua identificada por `run_id` e `machine_label`;
  execução interrompida exige `--allow-partial` e sai marcada PARCIAL
  (coluna `run_status`).

## Interpretação científica antes da coleta

As medidas dentro de uma sessão são repetidas, não necessariamente independentes. Os resumos atuais são descritivos e não implementam inferência de equivalência. Estudar a dispersão entre sessões e a ordem temporal; decidir tamanho amostral pela precisão pretendida. IC que contém zero (diferença) ou um (razão) não prova equivalência. Se houver hipótese de equivalência, fixar margem prática antes da coleta e usar teste/IC apropriado por sessão. Não agregar razões de células heterogêneas; se houver uma síntese multiplicativa futura, justificar pesos, pareamento e média geométrica. Reportar contagens de instruções separadamente de tempos e nunca deduzir a taxa de falhas de predição a partir da proporção de trocas. A diferença entre perfis inclui compilador, runtime e representação, não só linguagem.
