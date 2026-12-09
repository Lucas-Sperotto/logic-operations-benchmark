# Git, pull requests e trabalho com agentes de IA

## 1. O fluxo em uma frase

**fork → clone → branch → mudança pequena → testes → commit → push → pull request
→ revisão do orientador → merge feito por ele.** Você nunca faz merge na `main`
do repositório original.

## 2. Primeira configuração (uma vez por computador)

```bash
git config --global user.name "Seu Nome"
git config --global user.email "seu-email@exemplo.com"   # o mesmo da conta do GitHub
git config --global init.defaultBranch main
```

`git config --global` grava preferências válidas para todos os seus repositórios.

## 3. Ciclo de cada tarefa

```bash
git switch main                       # vai para a branch principal
git fetch upstream                    # baixa novidades do repositório original
git merge --ff-only upstream/main     # atualiza sua main sem criar commits extras
git switch -c feat/minha-tarefa       # cria e entra em uma branch nova
# ... edite os arquivos ...
git status                            # o que mudou?
git diff                              # quais linhas mudaram?
python3 -m unittest discover -s tests # os testes continuam passando?
git add caminho/do/arquivo            # escolhe o que vai no commit
git diff --cached                     # revisa exatamente o que será registrado
git commit -m "docs: explica o efeito do -O3 no FIXED"
git push -u origin feat/minha-tarefa  # envia a branch para o SEU fork
```

Depois, no GitHub, clique em **Compare & pull request**, escolha como destino a
`main` do repositório original e descreva a mudança (modelo na seção 5).

Boas práticas:

- um assunto por branch e por PR; PRs pequenos são revisados mais rápido;
- mensagens de commit no imperativo e com prefixo: `feat:` (função nova), `fix:`
  (correção), `docs:` (documentação), `test:` (testes), `chore:` (manutenção);
- nunca use `git push --force` em branch compartilhada, nem `git add .` sem antes
  olhar o `git status` (arquivos de `out/` e `build/` já são ignorados).

## 4. Desfazendo com segurança

| Situação | Comando |
|---|---|
| descartar mudança não salva em um arquivo | `git restore arquivo` |
| tirar um arquivo do próximo commit | `git restore --staged arquivo` |
| corrigir a mensagem do último commit (antes do push) | `git commit --amend` |
| desfazer um commit já enviado | `git revert <sha>` (cria um commit inverso) |
| ver o histórico | `git log --oneline --graph -20` |

Evite `git reset --hard` e `git clean -fdx`: apagam trabalho sem volta.

## 5. Modelo de descrição de pull request

```markdown
## O que muda
(uma ou duas frases)

## Por quê
(problema, pergunta de pesquisa ou tarefa do backlog)

## Como testei (comandos e saídas reais resumidas)
- python3 -m unittest discover -s tests  → OK (N testes)
- ...

## Limitações e riscos
## Uso de IA (ver seção 7)
```

## 6. Trabalhando com agentes de IA

O agente acelera, mas a responsabilidade pelo trabalho é sua.

1. **Contexto:** abra o repositório no agente ou cole `AGENTS.md` e o prompt de
   tutor (`docs/PROMPTS.md`, seção C). Diga qual tarefa do backlog está fazendo.
2. **Uma tarefa pequena por vez.** Peça o plano antes do código: arquivos,
   mudanças e como testar.
3. **Peça explicação.** Se você não consegue explicar uma linha, não faça commit
   dela. Pergunte "por que isso funciona?" e "como eu testaria isso?".
4. **Revise o diff** (`git diff`) e **rode os testes você mesmo**. Não aceite
   "os testes passaram" sem ver a saída.
5. **Desconfie de números e referências.** O agente pode inventar resultados,
   versões, DOIs. Confira toda referência na fonte original antes de citar.
6. **Nunca entregue segredos:** senhas, tokens do GitHub, chaves SSH, arquivos
   `.env`, saídas com hostname ou nome de usuário.
7. **Não deixe o agente fazer push, merge, mudar permissões ou rodar experimentos
   longos** sem a sua decisão explícita (e, no caso de coleta, do orientador).

## 7. Registro do uso de IA

Para cada uso significativo, acrescente ao `docs/DIAGNOSTICO.md` (ou à descrição
do PR):

```markdown
### Uso de IA — AAAA-MM-DD
- Ferramenta/modelo (se conhecido):
- Tarefa pedida:
- O que foi aceito, alterado ou rejeitado (decisão humana):
- Como verifiquei (comandos, testes, fontes consultadas):
- O que ainda não entendo / perguntas para o orientador:
```

O relatório `docs/audits/CLAUDE_ENGINEERING.md` é um exemplo desse registro para
o trabalho de auditoria.
