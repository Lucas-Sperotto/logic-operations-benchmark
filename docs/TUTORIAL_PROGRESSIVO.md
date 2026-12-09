# Tutorial progressivo — do papel ao piloto

Dez exemplos curtos, do mais simples ao mais completo. Faça um por vez, na raiz
do repositório, em Linux ou WSL. Cada exemplo diz **o que o comando faz**, **o
que observar** e traz **uma pergunta para pensar**. Responda às perguntas no seu
`docs/DIAGNOSTICO.md`: é isso que transforma execução em compreensão.

> Os tempos que aparecerem na sua tela são do seu computador, naquele momento.
> Não são resultados científicos e não devem ser comparados com os de outra pessoa.

## 0. Conferir as ferramentas

```bash
git --version        # controle de versão
python3 --version    # precisa ser 3.10 ou mais novo
gcc --version        # compilador C
g++ --version        # compilador C++
javac -version       # compilador Java (JDK 11 ou mais novo)
java -version        # máquina virtual Java
```

Se algum comando responder `command not found`, instale com (Ubuntu/WSL):

```bash
sudo apt update
sudo apt install -y build-essential default-jdk python3
```

`sudo` executa como administrador e pede a sua senha; `apt` é o gerenciador de
pacotes do Ubuntu; `build-essential` traz gcc, g++ e make. Opcionais: `valgrind`
(exemplo 10) e `python3-matplotlib` (gráficos do exemplo 9).

## 1. O Bubble Sort no papel

Pegue o vetor `[3, 1, 2]` e execute à mão o pseudocódigo de `operacoes.md`:

| passe i | par j | antes | compara | troca? | depois |
|---|---|---|---|---|---|
| 0 | 0 | [3, 1, 2] | 3 > 1 | sim | [1, 3, 2] |
| 0 | 1 | [1, 3, 2] | 3 > 2 | sim | [1, 2, 3] |
| 1 | 0 | [1, 2, 3] | 1 > 2 | não | [1, 2, 3] |

São C = 3·2/2 = 3 comparações e S = 2 trocas, que é o número de **inversões**
de `[3, 1, 2]`: os pares (3, 1) e (3, 2). Agora confira com o programa:

```bash
printf '3\n3\n1\n2\n' > /tmp/exemplo1.txt   # cria o arquivo: N=3 e os valores
python3 -m bench.counts --input /tmp/exemplo1.txt
```

`printf` escreve texto em um arquivo (`>` redireciona a saída); `\n` é quebra de
linha. O segundo comando imprime a tabela de operações **do código-fonte** para
CLASSIC e FIXED.

**Observe:** o FIXED faz 6 escritas (2 por par), mesmo nos pares que já estavam
em ordem. **Pense:** quantas escritas o CLASSIC faria com `[1, 2, 3]`? E com `[3, 2, 1]`?

## 2. Primeira execução (Python)

```bash
python3 src/python/bubble_bench.py --kernel classic --input /tmp/exemplo1.txt \
    --warmup 1 --repetitions 3 --output /tmp/ordenado.txt
cat /tmp/ordenado.txt
```

O `\` no fim da linha só continua o comando na linha seguinte. A saída é um CSV:
uma linha de aquecimento (`warmup`) e três medidas (`measure`). A coluna
`sort_ns` é o tempo do núcleo em nanossegundos; as outras colunas são as fases
auxiliares descritas em `docs/CONTRATO.md`. `cat` mostra o arquivo ordenado.

**Pense:** por que o primeiro tempo costuma ser maior que os outros?

## 3. Compilar e executar em C

```bash
python3 -m bench.build --profiles c-O0,c-O3
build/c-O3/bubble_bench --info
build/c-O3/bubble_bench --kernel fixed --input /tmp/exemplo1.txt --output /tmp/ordenado_c.txt
cmp /tmp/ordenado.txt /tmp/ordenado_c.txt && echo "saídas idênticas"
```

`bench.build` compila (os comandos exatos estão em `bench/profiles.py`), confere
se o binário `-O0` realmente saiu sem otimização e o `-O3` com otimização, e roda
o self-test. `cmp` compara dois arquivos byte a byte; `&&` só executa o `echo`
se o `cmp` der certo.

**Observe** no `--info` o campo `"optimized"`. **Pense:** o que muda entre `-O0` e `-O3`?

## 4. As outras linguagens

```bash
python3 -m bench.build                       # perfis padrão: C, C++, Java e Python
build/cpp-O3/bubble_bench --kernel classic --input /tmp/exemplo1.txt
java -cp build/java BubbleBench --kernel classic --input /tmp/exemplo1.txt
```

**Observe:** em Java, a coluna `free_ns` fica vazia. **Pense:** por quê? (Dica:
`docs/CONTRATO.md`, seção 5.)

## 5. O contrato recusa entradas erradas

```bash
printf '2\n1\n' > /tmp/ruim.txt                # anuncia 2 valores, mas só traz 1
build/c-O3/bubble_bench --kernel fixed --input /tmp/ruim.txt
echo "código de saída: $?"
```

`$?` guarda o código de saída do último comando. Deve aparecer `erro: esperados 2
valores, encontrados 1` e o código 2. Teste também `printf '1\n+5\n'` e
`printf '1\n1000001\n'`.

**Pense:** por que é melhor falhar com erro claro do que "consertar" a entrada?

## 6. Os testes automatizados

```bash
python3 -m unittest discover -s tests -v
```

`unittest` é a biblioteca de testes do Python; `discover -s tests` procura
arquivos `test_*.py` na pasta `tests`; `-v` mostra o nome de cada teste. Leva
cerca de meio minuto, porque compila e executa todas as linguagens. Perfis cujo
compilador não está instalado aparecem como aviso.

Leia `tests/test_counts.py`: ele confere as fórmulas de `operacoes.md` em todos os
vetores pequenos e aplica o princípio 0-1.

**Pense:** por que comparar o vetor inteiro com o oráculo, e não só verificar se
está em ordem crescente?

## 7. Entradas reproduzíveis

```bash
python3 -m bench.inputs generate --out-dir out/entradas-teste --sizes 10 --seeds 42
cat out/entradas-teste/manifest.json
sha256sum out/entradas-teste/random-n10-s42.txt
python3 -m bench.inputs verify out/entradas-teste
```

O manifesto guarda semente, SHA-256 e número de inversões de cada arquivo.
`sha256sum` calcula o mesmo hash, por outro caminho. A pasta `out/` não vai para o
Git (está no `.gitignore`).

**Pense:** por que o projeto implementa o próprio gerador (`bench/prng.py`) em vez
de usar `random.randint`?

## 8. Planejar um piloto sem executar nada

```bash
python3 -m bench.runner --machine-label meu-notebook --dry-run
```

Mostra quantos processos seriam executados, a ordem da primeira sessão e o total
de comparações por perfil. Use um rótulo sem dados pessoais (não use o nome do
computador).

## 9. Um mini piloto (poucos minutos)

```bash
python3 -m bench.runner --machine-label meu-notebook --run-id mini-teste \
    --sizes 100,300 --profiles c-O3,python --sessions 1 --warmup 1 --repetitions 3
python3 -m bench.validate out/mini-teste
python3 -m bench.analysis out/mini-teste
python3 -m bench.plots out/mini-teste          # requer matplotlib
```

Abra `out/mini-teste/raw.csv`, `out/mini-teste/derived/summary.md` e as figuras
em `out/mini-teste/derived/figures/`. Todas trazem o aviso **PILOTO**. Feche
outros programas durante a execução e anote isso com `--notes`.

A análise e as figuras rodam o validador de novo: se ele reprovar a execução,
nada é gerado. Execução interrompida (Ctrl+C) só é analisada com
`--allow-partial`, e o resumo sai marcado **PARCIAL**.

**Pense:** o que é `ns_per_comparison` e por que ele **não** é o tempo de uma
comparação isolada?

## 10. Do código-fonte às instruções de máquina

```bash
python3 -m bench.instructions              # assembly gerado pelo gcc em -O0 e -O3
python3 -m bench.instructions --callgrind  # + instruções executadas (requer valgrind)
```

A primeira tabela conta, no assembly de cada núcleo, desvios condicionais
(`jcc`), movimentos condicionais (`cmov`) e multiplicações (`imul`). Os arquivos
`.s` ficam em `build/inspect/` para leitura.

**Pense:** o FIXED tem uma multiplicação no código-fonte. Ela aparece no assembly
com `-O3`? O que isso diz sobre "contar operações no fonte"?

## Depois do tutorial

Escolha uma tarefa em `docs/BACKLOG_ESTUDANTE.md`, registre o que fez em
`docs/DIAGNOSTICO.md` e abra um pull request seguindo `docs/GIT_E_IA.md`. Se algo
der errado, consulte `docs/DIAGNOSTICO_DE_ERROS.md`.
