# Guia de início — pesquisa com apoio de IA

Este projeto permite retomar a prática de programação progressivamente. Não é necessário conhecer todas as linguagens antes de iniciar. O objetivo é entender, reproduzir, questionar e evoluir o benchmark; agentes ajudam na implementação, mas o pesquisador responde por suas decisões.

## 1. Preparação
Instale Git, Python 3.10+ e VS Code. Linux/WSL é o ambiente recomendado inicialmente. Abra terminal e confira:
```bash
git --version
python3 --version
```
No Windows, pode usar WSL ou substituir python3 por py -3 nos exemplos Python, ajustando o shell. Não instale extensões ou execute comandos sugeridos por IA sem entender suas permissões.

## 2. Fork
Abra https://github.com/Lucas-Sperotto/logic-operations-benchmark e clique Fork. Copie a URL HTTPS do seu fork:
```bash
git clone https://github.com/SEU-USUARIO/logic-operations-benchmark.git
cd logic-operations-benchmark
git remote add upstream https://github.com/Lucas-Sperotto/logic-operations-benchmark.git
git remote -v
git switch -c feat/primeiros-testes
```
Substitua SEU-USUARIO pelo login real. Clone cria uma cópia local; upstream aponta para o original; branch isola mudanças. Abra a pasta no VS Code (code . se disponível).

## 3. Primeira execução
```bash
python3 -m unittest discover -s tests -p test_starter.py -v
python3 -m starter.demo
python3 -m starter.demo --n 100 --distribution descending --repetitions 5
```
Não precisa instalar bibliotecas externas para a demonstração. A saída é CSV no terminal. Para salvar:
```bash
mkdir -p out
python3 -m starter.demo --n 100 --distribution descending --repetitions 5 > out/demo.csv
python3 -m starter.summarize out/demo.csv
```
No Windows PowerShell, para garantir UTF-8, use Out-File -Encoding utf8 ou WSL; o leitor aceita BOM UTF-8. Tempos são apenas demonstração local e não resultados científicos. Não compare com o trabalho de matrizes diretamente. Não execute os códigos legados com parâmetros originais.

## 4. Leia o núcleo
Abra starter/kernels.py. Acompanhe um vetor [3,1,2] em papel: compare posições adjacentes e mova o maior para a direita. Explique por que 3 comparações são realizadas. Compare CLASSIC com FIXED; a aritmética da segunda variante sempre escreve duas posições. Teste negativos e duplicados. Leia operacoes.md antes de interpretar resultados.

## 5. Trabalhe com um agente
Cole AGENTS.md e o prompt de tutor em docs/PROMPTS.md na conversa com o agente, ou abra o repositório no agente de programação. Solicite uma tarefa por vez, revise o diff e execute os testes. Peça explicação em vez de aceitar uma solução que não consegue descrever. Nunca entregue senha/token ao agente.

## 6. Registre e envie
```bash
git status
git diff
git add docs/DIAGNOSTICO.md
git diff --cached
git commit -m "docs: diagnóstico inicial do benchmark"
git push -u origin feat/primeiros-testes
```
Crie docs/DIAGNOSTICO.md antes do git add (modelo em docs/MODELO_DIAGNOSTICO.md). Abra PR do fork para main do original. O orientador revisará. Não publique saídas com hostname, nome de usuário ou outras informações sensíveis. Consulte docs/ROTEIRO.md para próximas tarefas.

## 7. Prepare as quatro linguagens
```bash
sudo apt update
sudo apt install -y build-essential default-jdk
gcc --version; g++ --version; javac -version; java -version
python3 -m bench.build
python3 -m unittest discover -s tests -v
```
`build-essential` instala gcc, g++ e make; `default-jdk` instala javac e java. `bench.build` compila os perfis em `build/` (pasta ignorada pelo Git) e confere cada executável com `--info` e `--self-test`. A duração dos testes depende da máquina. Ferramentas ausentes aparecem como aviso; testes passando com perfis pulados não comprovam todas as linguagens. Confira se C/C++/Java/Python foram realmente executados. Rust é opcional (rustc >= 1.66 para black_box estável). Para figuras, instale opcionalmente `python3-venv`, crie `python3 -m venv .venv`, ative com `source .venv/bin/activate` e execute `python3 -m pip install -r requirements-analysis.txt`; registre `python3 -m pip freeze` no diagnóstico (revise caminhos pessoais). As faixas são propostas, não lockfile. Verificação extra de C/C++ (avisos, sanitizers e valgrind, fora da medição): `bash scripts/check_c_cpp.sh`.

## 8. Continue pelo tutorial
Siga [TUTORIAL_PROGRESSIVO.md](TUTORIAL_PROGRESSIVO.md): dez exemplos do papel ao mini piloto. Consulte, quando precisar, [CONTRATO.md](CONTRATO.md) (formato de entrada e saída), [EXPLICANDO_O_CODIGO.md](EXPLICANDO_O_CODIGO.md), [GLOSSARIO.md](GLOSSARIO.md), [GIT_E_IA.md](GIT_E_IA.md) e [DIAGNOSTICO_DE_ERROS.md](DIAGNOSTICO_DE_ERROS.md). Depois, escolha uma tarefa em [BACKLOG_ESTUDANTE.md](BACKLOG_ESTUDANTE.md).
