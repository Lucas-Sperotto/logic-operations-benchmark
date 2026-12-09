# Diagnóstico de erros comuns

Procure a mensagem (ou parte dela) nesta página. Se não encontrar, copie o
comando e a mensagem completos para o seu registro antes de pedir ajuda (sem
senhas, tokens ou dados pessoais).

## Ambiente

| Mensagem | Causa provável | O que fazer |
|---|---|---|
| `command not found: gcc` (ou `g++`, `javac`, `java`) | ferramenta não instalada | `sudo apt install -y build-essential default-jdk` |
| `python3: command not found` ou versão < 3.10 | Python ausente ou antigo | Ubuntu 22.04+ já traz 3.10+; em Windows use WSL |
| `No module named bench` / `No module named starter` | comando executado fora da raiz do repositório | `cd` até a pasta do repositório (onde está o `README.md`) |
| `Picked up JAVA_TOOL_OPTIONS: ...` | variável de ambiente que altera a JVM | não é erro, mas altera a JVM: o runner registra a variável no `system_info.json`; prefira medir sem ela |
| `bash\r: No such file or directory` | script salvo com fim de linha do Windows (CRLF) | `git config --global core.autocrlf input` e clone de novo, ou `sed -i 's/\r$//' script.sh` |
| `Permission denied` ao rodar `scripts/check_c_cpp.sh` | arquivo sem permissão de execução | rode com `bash scripts/check_c_cpp.sh` |

## Programas de benchmark (códigos de saída)

| Código | Significado | Exemplos de mensagem |
|---:|---|---|
| 1 | alguma repetição deu resultado diferente do oráculo | `status` = `invalid` no CSV: há um defeito no núcleo; rode `--self-test` |
| 2 | argumento ou arquivo fora do contrato | `erro: esperados 3 valores, encontrados 2`; `erro: valor inválido na posição 1`; `erro: opção desconhecida ou repetida: --kernel=fixed` |
| 3 | E/S ou memória | `erro: não foi possível abrir ...`; `erro: memória insuficiente` |

Dicas: `echo $?` mostra o código do último comando; `docs/CONTRATO.md` explica o
formato aceito; o self-test (`--self-test`) deve imprimir exatamente
`self-test ok: 15122 vetores por kernel`.

## Build (`python3 -m bench.build`)

| Mensagem | Causa | O que fazer |
|---|---|---|
| `ferramenta ausente: javac` | JDK não instalado (só o JRE) | instale `default-jdk` |
| `binário com otimização inesperada` | o compilador não respeitou `-O0`/`-O3` (ex.: um "compilador" que é outro programa) | confira `--cc`/`--cxx` e `gcc --version`; não meça até resolver |
| `self-test falhou` | núcleo com defeito (ex.: depois de uma edição) | rode o programa com `--self-test` e revise o diff |
| `compilação falhou` + mensagem do compilador | erro de sintaxe ou de tipos | leia a **primeira** mensagem do compilador; as outras costumam ser consequência |

## Runner (`python3 -m bench.runner`)

| Mensagem | Causa | O que fazer |
|---|---|---|
| `N > 3000 exige --allow-large` | proteção do piloto | só use `--allow-large` com aprovação, depois de avaliar os tempos do piloto |
| `... já existe; escolha outro --run-id` | o runner nunca sobrescreve uma execução | use outro `--run-id` ou mova a pasta antiga |
| `--machine-label aceita ...` | rótulo com espaço, acento ou símbolo | use letras, dígitos, `.`, `_` ou `-` (ex.: `notebook-ana`) |
| linhas `TIMEOUT` no progresso | o processo daquela configuração passou do limite (o limite é do processo inteiro, não de cada repetição) | normal para N grandes em Python; as repetições não emitidas ficam como `timeout` (sem tempo). Não aumente limites sem registrar |
| `N acima do orçamento por repetição` no progresso | repetição válida com `sort_ns` acima de `--rep-budget` | não é erro nem timeout: o dado fica, contado em `over_rep_budget`; discuta com o orientador (D-08) |
| `entrada alterada durante a execução` | arquivo em `inputs/` modificado | descarte a execução e rode de novo |
| `interrompido pelo usuário` | Ctrl+C | as linhas já gravadas ficam; o manifesto registra `interrupted` |

## Validação e análise

| Mensagem | Significado |
|---|---|
| `aviso: execução de PILOTO` | lembrete: resultados de piloto não são conclusões |
| `aviso: código com alterações não commitadas (git dirty)` | você mediu código que não está em nenhum commit; faça commit e repita antes de usar os dados |
| `erro: cabeçalho do raw.csv difere do protocolo` | arquivo editado à mão ou de outra versão; não edite `raw.csv` |
| `erro: expected_writes deveria ser ...` | dado adulterado ou defeito no runner: investigue antes de analisar |
| `erro: a ordem registrada no manifesto não é a gerada...` | manifesto alterado, ou validação com versão do código diferente da que executou (veja o commit no manifesto) |
| `erro: ... configuração(ões) planejada(s) sem dados` / `não é um prefixo do plano` | execução incompleta ou arquivos misturados: não analise; repita a execução |
| `erro: validação reprovada` (em `bench.analysis`/`bench.plots`) | a análise só aceita execuções aprovadas: rode `python3 -m bench.validate` e corrija a causa |
| `erro: run_id duplicado` / `diretório informado mais de uma vez` | a mesma execução entraria duas vezes (amostras em dobro) |
| `erro: conjuntos incompatíveis: ... difere ... em: ...` | execuções com protocolo, commit ou parâmetros diferentes não são analisadas juntas; analise separadamente |
| `erro: ... use --allow-partial` | execução interrompida: só analise com `--allow-partial`, sabendo que o resumo sai marcado PARCIAL |
| `matplotlib não está instalado` | gráficos são opcionais: `sudo apt install python3-matplotlib` (ou `python3 -m pip install matplotlib` em um ambiente virtual) |

## Git

| Mensagem | O que fazer |
|---|---|
| `rejected ... (fetch first)` no push | `git fetch origin` e `git rebase origin/sua-branch`, ou peça ajuda antes de forçar qualquer coisa |
| `Please tell me who you are` | configure `user.name` e `user.email` (`docs/GIT_E_IA.md`) |
| `Authentication failed` | o GitHub não aceita senha no terminal: use token pessoal ou SSH; **nunca** cole o token em conversas com IA |
| conflito de merge (`<<<<<<<`) | edite o arquivo mantendo a versão correta, `git add` e conclua; se houver dúvida, pare e peça revisão |
