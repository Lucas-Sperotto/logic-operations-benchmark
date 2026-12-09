# Decisões de pesquisa — preparação do piloto

Questões científicas ou de escopo que a auditoria de 2026-12-09 **não decidiu
sozinha**. Para cada uma: o estado atual do código, as alternativas e uma
recomendação. O status só muda com decisão registrada do orientador (data e PR).

| ID | Questão | Estado atual no código | Alternativas | Recomendação da auditoria |
|---|---|---|---|---|
| D-01 | Linguagens no escopo | C, C++, Java, Python nos perfis padrão; Rust implementado como `rust-O3` experimental, fora do padrão; Elixir apenas avaliado (`docs/EXTENSOES.md`) | (a) manter assim; (b) incluir Rust no protocolo; (c) remover Rust | (a) até o piloto das quatro linguagens estar aprovado |
| D-02 | Opções de compilação | `-O0` e `-O3`, sem `-march=native`, sem LTO, gcc/g++ | acrescentar `-O2`; perfil `-march=native` separado; comparar gcc × clang | manter; estudar `-march=native` como perfil separado só se a pergunta de pesquisa pedir |
| D-03 | FIXED em C/C++ `-O3` vira `min/max` com `cmov` (sem multiplicação) — evidência na auditoria | aceito e documentado; `bench.instructions` mostra o assembly | (a) aceitar e anexar o assembly a cada execução; (b) proibir a transformação com opções do compilador (muda o que se mede); (c) usar só `-O0` para "aritmética fiel" | (a): é o comportamento real dos compiladores; registrar o assembly como artefato do experimento |
| D-04 | Python FIXED: `int(x > y)` (chamada de função) ou `(x > y)` (bool já é int) | `int(x > y)`, como em `operacoes.md` | manter; trocar; medir os dois como perfis distintos | decidir após o estudo I3 do backlog; a escolha muda o custo por comparação em Python |
| D-05 | JVM | opções padrão, `javac --release 11`, 5 aquecimentos, um processo novo por configuração | registrar GC (`-Xlog:gc`); fixar heap; validar com JMH | manter padrão no piloto e analisar a estabilização no `aux.csv` (estudo I2) |
| D-06 | Fases auxiliares (alocação, cópia, validação, liberação) | medidas e gravadas em `aux.csv`, separadas do `raw.csv` do protocolo | aprovar como dado auxiliar; remover | aprovar como auxiliar, sem uso em comparações entre linguagens |
| D-07 | Medições curtas | apenas marcadas (`short_measurement` se mediana < 100 µs) | lotes de cópias novas por amostra (muda a métrica); excluir N pequenos; só marcar | só marcar no piloto; decidir com os dados do piloto e o estudo I5 |
| D-08 | Limites de tempo | um limite **por processo** = min(`--timeout` 600 s, (aquecimentos + repetições) × 30 s + 10 s); **não** há limite individual por repetição. Repetições válidas acima de 30 s são contadas (`over_rep_budget`) e acusadas pelo validador, sem reclassificação (`docs/CONTRATO.md` 6.1) | (a) manter assim; (b) reclassificar como `timeout`, depois da execução, as repetições acima do orçamento (descarta medições concluídas); (c) limite por repetição dentro dos programas, que abandonam o processo ao estourar (exige contrato `lob-bench/2`) | (a) no piloto, que só cumpre de fato o "10 min por configuração"; decidir entre (a), (b) e (c) com os tempos do piloto. O "30 s por repetição" da METODOLOGIA fica atendido só como sinalização |
| D-09 | Ordem de execução | `blocked`: blocos (N, entrada, núcleo) em ordem aleatória e perfis embaralhados dentro do bloco; semente 2026 | `shuffle` (permutação completa); ordem fixa | `blocked`, como pede a METODOLOGIA |
| D-10 | Domínio dos valores | [-10⁶, 10⁶] | domínio máximo seguro em int32: [-(2³⁰−1), 2³⁰−1] | manter o domínio atual (folga e continuidade) |
| D-11 | Código histórico na raiz | preservado sem alterações | mover com `git mv` para `legacy/` com aviso | mover em PR próprio, após revisão, preservando o histórico (`git log --follow`) |
| D-12 | CI | nenhuma (nada foi adicionado em `.github/`) | CI de testes rápidos (exemplo abaixo) | adotar só testes rápidos, se o orientador aceitar o consumo de recursos do GitHub |
| D-13 | Conversão bool→int na tabela de operações | coluna mantida como "comparação materializada como 0/1" | remover; fundir com a comparação | manter, com a nota de que em C ela não existe (x > y já é int) e em Java é uma expressão condicional |
| D-14 | Sessões independentes | 3 sessões no mesmo processo de execução do runner | sessões em dias ou reinicializações diferentes | ao menos 3 sessões em momentos distintos na coleta definitiva |
| D-15 | Sementes e distribuições | `random` e `repeated` com sementes 42, 43, 44; `repeated` em [-8, 8] | outras sementes; outras distribuições (quase ordenada) | manter no piloto |

## Disposição provisória para a versão de entrada (2026-12-09)

O orientador solicitou integração para iniciar o trabalho. A revisão integrada adota as seguintes opções **provisórias de engenharia**, sem declarar protocolo científico congelado nem aprovação individual do orientador para coleta:

| ID | Disposição para estudo e preparação |
|---|---|
| D-01 | C, C++, Java, Python padrão; Rust experimental |
| D-02 | -O0/-O3 sem LTO ou -march=native |
| D-03 | Permitir otimizações; registrar assembly quando investigado |
| D-04 | Manter int(x > y) por enquanto; estudo comparativo I3 antes da coleta |
| D-05 | JVM padrão; analisar warm-up e GC no piloto |
| D-06 | Fases auxiliares separadas, sem comparação direta entre linguagens |
| D-07 | Sinalizar mediana abaixo de 100 µs, decidir no piloto |
| D-08 | Opção (a): limite por processo, sinalizar 30 s sem reclassificar; reavaliar com piloto |
| D-09 | Blocos aleatorizados |
| D-10 | Domínio conservador [-10^6, 10^6] |
| D-11 | Sinalizar legado; mover em PR própria para evitar quebra de caminhos históricos |
| D-12 | CI rápida como proposta; não ativada nesta integração |
| D-13 | Materialização 0/1 separada e explicada por linguagem |
| D-14 | Sessões em processos novos, em momentos distintos para coleta; não pressupor independência |
| D-15 | Manter sementes e distribuições inicialmente |

O aluno deve discutir D-04, D-05, D-07, D-08 e D-14 com base no piloto. Registrar deliberação humana e versão congelada antes da coleta.

## Exemplo de CI apenas com testes rápidos (D-12)

Proposta, **não adicionada** ao repositório:

```yaml
# .github/workflows/smoke.yml
name: smoke
on: [pull_request]
jobs:
  testes:
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - run: python3 -m unittest discover -s tests -v
      - run: bash scripts/check_c_cpp.sh
```

Nenhuma medição de desempenho deve rodar em CI: as máquinas são compartilhadas e
variáveis.
