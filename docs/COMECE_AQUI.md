# Comece aqui — primeira semana

Você não precisa conhecer as cinco linguagens nem ler todos os documentos para começar. O primeiro objetivo é explicar o problema, rodar um exemplo pequeno e fazer uma contribuição própria.

1. Faça o fork e siga as seções 1–4 de [GUIA_INICIAL.md](GUIA_INICIAL.md). Comece só com Git e Python 3.10+ (Linux/WSL recomendado).
2. Na raiz, execute `python3 -m unittest discover -s tests -p test_starter.py -v` e `python3 -m starter.demo --n 10 --repetitions 2`. Não é necessário compilador nem pacote externo nessa etapa.
3. Leia [PROJETO.md](PROJETO.md) e a definição dos dois algoritmos em [operacoes.md](../operacoes.md). Faça à mão [3,1,2] e [2,2,1]. Explique C=N(N−1)/2 e a diferença entre trocas efetivas e escritas.
4. Escreva um novo teste pequeno em uma branch própria, explique o resultado antes de executá-lo e revise a saída. Use IA para tirar dúvidas; registre as contribuições e as decisões.
5. Preencha [MODELO_DIAGNOSTICO.md](MODELO_DIAGNOSTICO.md) em docs/DIAGNOSTICO.md e abra sua primeira PR. Não publique dados pessoais nem resultados de tempo como ciência.

Depois da primeira PR, avance pelo [tutorial progressivo](TUTORIAL_PROGRESSIVO.md), prepare os compiladores e faça as tarefas E1–E5 de [BACKLOG_ESTUDANTE.md](BACKLOG_ESTUDANTE.md). Consulte [GIT_E_IA.md](GIT_E_IA.md) quando trabalhar com agentes.

## Mapa de autoridade
- **Pergunta e escopo:** PROJETO.md.
- **Matemática:** operacoes.md (modelo de fonte, não instruções).
- **Interface executável:** CONTRATO.md; decisões do piloto em DECISOES.md; método científico em METODOLOGIA.md.
- **Auditorias:** docs/audits/ — evidências históricas e limitações, não ordens para executar experimentos.
- **Legado:** os três bubble_sort_benchmark.* da raiz são registros históricos; não execute.

O código atual é uma base de ensino e preparação, não um TCC concluído. Piloto em máquina física ociosa somente após as verificações locais e autorização do orientador. Coleta definitiva bloqueada até revisão e congelamento do protocolo.
