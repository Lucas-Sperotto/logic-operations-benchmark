# Logic Operations Benchmark

Benchmark de ordenação em diferentes linguagens de programação — continuidade da linha de pesquisa de desempenho computacional do [Matrix Multiplication Benchmark](https://github.com/Lucas-Sperotto/matrix-multiplication-benchmark).

**Estado (2026-12-09):** infraestrutura de pesquisa implementada e testada — núcleos CLASSIC e FIXED em C, C++, Java e Python (Rust experimental), contrato comum de entrada e saída, gerador reproduzível de entradas, runner de piloto, validação, análise e gráficos. **Não há resultados comparativos novos**: nenhum piloto ou coleta foi executado, e a coleta definitiva depende da aprovação do protocolo pelo orientador. Auditoria completa em [docs/audits/CLAUDE_ENGINEERING.md](docs/audits/CLAUDE_ENGINEERING.md).

## Comece aqui
**Primeira semana:** siga apenas [COMECE_AQUI.md](docs/COMECE_AQUI.md). Comece com Python e um vetor pequeno; não tente ler toda a documentação de uma vez.

**Liberação:** fork, estudo e testes locais autorizados; piloto condicionado à validação local e aprovação; coleta científica definitiva não autorizada. Consulte a [revisão integrada](docs/audits/REVISAO_INTEGRADA_20261209.md) para evidências e limitações.

### Referências para as etapas seguintes
- [Guia inicial passo a passo](docs/GUIA_INICIAL.md) e [tutorial progressivo](docs/TUTORIAL_PROGRESSIVO.md): ambiente, fork, testes e primeiros experimentos.
- [Como o código funciona](docs/EXPLICANDO_O_CODIGO.md), [contrato das implementações](docs/CONTRATO.md) e [glossário](docs/GLOSSARIO.md).
- [Git, pull requests e agentes de IA](docs/GIT_E_IA.md) e [diagnóstico de erros comuns](docs/DIAGNOSTICO_DE_ERROS.md).
- [Orientações para agentes de IA](AGENTS.md) e [prompts de auditoria e tutoria](docs/PROMPTS.md).
- [Projeto de pesquisa](docs/PROJETO.md), [modelo de operações](operacoes.md) e [metodologia experimental](docs/METODOLOGIA.md).
- [Apresentação de dados](docs/APRESENTACAO_DADOS.md) e [ameaças à validade](docs/AMEACAS_VALIDADE.md).
- [Roteiro](docs/ROTEIRO.md), [backlog do estudante](docs/BACKLOG_ESTUDANTE.md), [decisões pendentes](docs/DECISOES.md) e [matriz de rastreabilidade](docs/RASTREABILIDADE.md).
- [Extensões Rust e Elixir](docs/EXTENSOES.md), [uso futuro do Stargate](docs/STARGATE.md) e [referências verificadas](docs/REFERENCIAS.md).

## Uso rápido (Linux/WSL, Python 3.10+, gcc/g++, JDK 11+)

Na raiz do repositório:

```bash
python3 -m unittest discover -s tests -v          # testes (compila e confere todas as linguagens)
python3 -m bench.build                            # compila os perfis padrão em build/
python3 -m bench.runner --machine-label meu-pc --dry-run   # mostra o plano do piloto, sem executar
```

O núcleo, runner e testes básicos usam a biblioteca padrão Python. Para gráficos e verificações estatísticas opcionais, crie um ambiente virtual e instale `python3 -m pip install -r requirements-analysis.txt` (veja o guia). Para executar um piloto, validar e analisar, siga o [tutorial](docs/TUTORIAL_PROGRESSIVO.md). A demonstração didática original continua disponível:

```bash
python3 -m starter.demo --n 100 --distribution descending --repetitions 3
```

Seu CSV é didático, não o contrato completo nem resultado científico.

## Implementações

| Linguagem | Fonte | Perfis | Situação |
|---|---|---|---|
| C (C11) | `src/c/` | `c-O0`, `c-O3` | implementada e testada |
| C++ (C++17) | `src/cpp/` | `cpp-O0`, `cpp-O3` | implementada e testada |
| Java (11+) | `src/java/` | `java` | implementada e testada |
| Python (3.10+) | `src/python/` | `python` | implementada e testada |
| Rust | `src/rust/` | `rust-O3` | experimental, fora dos perfis padrão |
| Elixir | — | — | avaliada, não implementada ([motivo](docs/EXTENSOES.md)) |

Todas seguem o mesmo [contrato](docs/CONTRATO.md); os testes cruzados conferem que as saídas são idênticas byte a byte.

## Algoritmos e motivação
A multiplicação de matrizes enfatiza aritmética; a ordenação combina comparações, movimentação de dados, controle e, na variante proposta, aritmética. O Bubble Sort sem parada antecipada realiza N(N-1)/2 comparações para qualquer ordem inicial. O núcleo CLASSIC troca condicionalmente; o núcleo FIXED proposto faz duas escritas explícitas por par e uma quantidade fixa de operações aritméticas no fonte. O código de máquina e o tempo não são necessariamente fixos: com gcc `-O3`, por exemplo, a multiplicação do FIXED desaparece do código gerado (ver [operacoes.md](operacoes.md)). Os dois núcleos serão comparados separadamente.

## Código histórico
Fontes de 2024 preservadas sem alteração: `bubble_sort_benchmark.c`, `bubble_sort_benchmark.cpp`, `bubble_sort_benchmark.py`. O README anterior citava Java, Rust e Elixir, cujos arquivos nunca existiram no histórico do Git (conferido na auditoria).

**Atenção:** os programas históricos não implementam o protocolo. Têm tamanhos padrão até dez milhões de elementos (quase 50 trilhões de comparações em uma execução), medem tempo de CPU (`clock()`) ou relógio não monotônico (`time.time()`), e a validação de monotonicidade não prova preservação do multiconjunto. Não execute esses programas e não use os resultados históricos como evidência comparativa. Defeitos encontrados estão listados na auditoria.

## Contribuição
Faça fork, crie branch de trabalho e abra pull request conforme o [roteiro](docs/ROTEIRO.md) e o guia de [Git e IA](docs/GIT_E_IA.md). O legado está sinalizado na raiz e deve permanecer intacto até uma migração revisada. Resultados brutos, versões, parâmetros, hashes, falhas e condições experimentais são registrados automaticamente pelo runner em `out/<run_id>/`. A coleta definitiva depende de aprovação do protocolo após testes e piloto.

## Licença
[MIT](LICENSE). Consulte também [sorting-algorithms-c](https://github.com/Lucas-Sperotto/sorting-algorithms-c) para referência algorítmica.
