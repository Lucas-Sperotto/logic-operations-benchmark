# Roteiro de desenvolvimento — primeira etapa

## Comece aqui
Leia primeiro [GUIA_INICIAL.md](GUIA_INICIAL.md), execute os testes e a demonstração Python; depois estude os dois núcleos e registre o diagnóstico usando [MODELO_DIAGNOSTICO.md](MODELO_DIAGNOSTICO.md). A referência didática não substitui a implementação do protocolo completo. Use [PROMPTS.md](PROMPTS.md) para tutoria com IA.

1. Faça fork deste repositório para sua conta GitHub.
2. Clone o fork e configure o original como upstream:
```bash
git clone https://github.com/SEU-USUARIO/logic-operations-benchmark.git
cd logic-operations-benchmark
git remote add upstream https://github.com/Lucas-Sperotto/logic-operations-benchmark.git
git switch -c feat/diagnostico-inicial
```
3. Leia README, projeto, operações e metodologia. Não execute os benchmarks legados com os tamanhos originais.
4. Crie `docs/DIAGNOSTICO.md` com inventário de arquivos, versões do ambiente, identificação de divergências e propostas. Abra PR para discussão, sem necessidade de executar testes longos.

## Backlog em ordem
- [ ] Diagnóstico do legado: localizar fontes, documentar diferenças, conferir licença, timers, tamanhos, validação e memória.
- [ ] Revisão bibliográfica: livros/artigos sobre ordenação, análise de algoritmos e benchmarking; registrar referência, resumo, relação com a pesquisa e link/DOI verificado.
- [ ] Contrato: gerador de entradas compartilhadas, oráculo e testes; conferir casos em `tests/fixtures/cases.json`.
- [ ] Implementar CLASSIC e FIXED em C; demonstrar correção e contagens sem instrumentar a versão de tempo.
- [ ] Replicar em C++, Java e Python; manter equivalência do algoritmo, não do código de máquina. Rust e Elixir opcionais.
- [ ] Automatizar execução e coleta; criar scripts de ambiente, formato CSV e validador de resultados. Propor CI com casos pequenos.
- [ ] Executar piloto controlado, elaborar gráficos e submeter protocolo ao orientador.
- [ ] Coleta definitiva e análise; redigir relatório/TCC, limitações e instruções de reprodução.

### Situação após a auditoria de engenharia (2026-12-09)
A auditoria entregou a infraestrutura dos itens "Contrato", "Implementar CLASSIC e FIXED em C", "Replicar em C++, Java e Python" e "Automatizar execução e coleta" (ver [auditoria](audits/CLAUDE_ENGINEERING.md)). As caixas acima continuam desmarcadas de propósito: cada item só conta como concluído depois que o aluno revisar, executar, compreender e defender o código. O piloto, a revisão bibliográfica, a coleta e a análise continuam sendo trabalho do aluno; tarefas pequenas em [BACKLOG_ESTUDANTE.md](BACKLOG_ESTUDANTE.md) e decisões em aberto em [DECISOES.md](DECISOES.md).

## Organização (implementada na auditoria de 2026-12-09)
```text
src/c/  src/cpp/  src/java/  src/python/  src/rust/ (experimental)
bench/            ferramentas: contrato, entradas, contagens, build, runner, validação, análise
scripts/          verificações de C/C++ fora da medição
tests/fixtures/
docs/             inclusive docs/audits/
out/<run_id>/     resultados locais (ignorados pelo Git)
```
Preservar os arquivos históricos até que a migração seja revisada (decisão D-11). Não confundir documentação proposta com código já implementado.

## Critérios de aceite da primeira PR
Inventário real, explicação correta da diferença entre comparação, troca e aritmética, descrição das duas variantes, plano de testes e ferramentas disponíveis. Alterações pequenas, revisáveis, sem resultados inventados. O aluno deve compreender e explicar todo código produzido, inclusive com apoio de IA, e registrar o uso dessas ferramentas.

## Planejamento indicativo
Semanas 1–2: diagnóstico, revisão e contrato; 3–4: C e testes; 5–6: demais linguagens; 7–8: runner e piloto; 9–10: coleta após aprovação; 11–12: análise e relatório. Ajustar ao calendário com o orientador.
