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
