# Uso futuro no cluster Stargate — plano (não executado)

**Situação em 2026-12-09:** nada foi executado, acessado ou alterado no Stargate.
Este documento prepara o uso futuro, que depende de **autorização do orientador e
do operador do cluster, agendamento e nó dedicado** (METODOLOGIA: "um nó por
comparação, sem trabalhos concorrentes e com autorização").

## Princípios

1. **Nunca medir no nó mestre.** Ele é plano de controle e hospeda serviços; a
   carga dele contaminaria as medições e poderia afetar outros usuários.
2. **Um nó dedicado por execução**, sem outros trabalhos ao mesmo tempo. Se o
   cluster passar a ter um gerenciador de filas (ex.: Slurm), use alocação
   exclusiva de um nó (`--exclusive`); confirme com o operador como ele está
   configurado — não presuma.
3. **Somente leitura sobre o sistema.** Não instalar pacotes, não alterar
   governador de CPU, serviços, rede ou permissões. Se algo precisar mudar
   (ex.: instalar um JDK), peça ao operador.
4. **Nós podem ser diferentes entre si.** Trate cada nó como uma máquina:
   um `--machine-label` por nó e nenhuma mistura de resultados sem estratificação.
5. **Nada de dados sensíveis no repositório público:** não publique endereços,
   nomes internos, usuários ou logs do sistema. Use rótulos neutros
   (ex.: `stargate-w1`) e guarde o mapeamento rótulo → nó em registro privado.

## Checklist antes de executar (comandos somente de leitura)

```bash
lscpu                      # modelo da CPU, núcleos, caches (confira com o inventário)
nproc; free -h             # CPUs disponíveis e memória
uptime                     # carga média: deve estar perto de zero
who; ps aux --sort=-%cpu | head   # há outras pessoas ou processos pesados?
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null   # só leitura
gcc --version; g++ --version; javac -version; java -version; python3 --version
```

Registre as respostas no diagnóstico. Se a carga não estiver baixa, **não meça**.

## Execução (quando autorizada)

```bash
git clone https://github.com/<seu-usuario>/logic-operations-benchmark.git
cd logic-operations-benchmark
git switch <branch-aprovada>
python3 -m unittest discover -s tests            # tudo precisa passar no nó
bash scripts/check_c_cpp.sh                      # opcional, fora da medição
python3 -m bench.runner --machine-label stargate-w1 --dry-run
tmux new -s piloto                               # sessão que sobrevive à queda do SSH
python3 -m bench.runner --machine-label stargate-w1 \
    --notes "janela AAAA-MM-DD HH:MM-HH:MM aprovada por <responsável>; nó dedicado"
```

`tmux` mantém o processo vivo se a conexão SSH cair (sair: `Ctrl+b` e depois `d`;
voltar: `tmux attach -t piloto`). Se não estiver instalado, peça ao operador ou use
`nohup comando > saida.log 2>&1 &`.

Opcional: `--cpu-affinity N` fixa os processos em uma CPU (usa `taskset`); registre
a escolha e mantenha-a igual em todas as sessões.

## Depois da execução

```bash
python3 -m bench.validate out/<run_id>
tar czf <run_id>.tar.gz -C out <run_id>          # empacota para copiar
```

Copie o pacote para sua máquina (`scp` ou `rsync`), confira o SHA-256
(`sha256sum`) nos dois lados e revise `system_info.json` e `logs/` antes de
compartilhar. Resultados brutos só entram no Git se o orientador decidir (e sem
arquivos enormes).

Para analisar várias máquinas juntas (`python3 -m bench.analysis out/run-a
out/run-b`), todas as execuções precisam ter sido feitas com o **mesmo commit**
(sem alterações locais), os mesmos parâmetros de repetição e de tempo e as mesmas
entradas; a análise recusa a combinação caso contrário (`docs/CONTRATO.md` 6.2).
Por isso, use a mesma branch aprovada em todos os nós e não edite nada no nó.

## O que levar ao orientador antes de pedir a janela

- piloto local validado (backlog P1–P3) e estimativa de duração;
- lista de perfis, tamanhos, repetições e sessões;
- nó pretendido e checklist acima respondido;
- plano de interrupção (Ctrl+C preserva os dados) e de devolução do nó.
