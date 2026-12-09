# Validação da base didática — 2026-12-09

Escopo: referência Python, não benchmark científico completo. O ambiente local de validação não resolveu github.com; portanto os seis arquivos executados foram reconstruídos localmente e comparados com os hashes de blobs Git retornados pelo GitHub. Todos os hashes coincidiram byte a byte:
- starter/__init__.py: 202e75c8c8e5527b9784616cafb65ff8e0993e0b
- starter/kernels.py: faec98ac74dcb89dd375f115dad3a825c5adeb71
- starter/demo.py: bbd54e8ad0cbdc4c66947768847559ad22f04f34
- starter/summarize.py: da935479c84c820043c3a42ba93d2ca610cc9825
- tests/test_starter.py: 4321e4b5b57b8d2cf1448e18dae83818570673f7
- tests/fixtures/cases.json: e9a1575737952134decb5062ef1b40e0fce6c4dd

Python 3.13.5. Comandos efetivamente executados:
```bash
python3 -m unittest discover -s tests -v
python3 -m starter.demo --n 100 --distribution descending --repetitions 5 > demo.csv
python3 -m starter.summarize demo.csv
```
Resultado: 4 testes unittest passaram (fixtures, exaustivo, demo, limites). O exaustivo cobre 3280 vetores de comprimentos 0..7 sobre {-1,0,1}, para cada um dos dois núcleos; os oito fixtures são verificados separadamente. CSV: cabeçalho mais 10 amostras; sumarizador retornou 5 amostras para cada núcleo. Tempos locais não foram publicados por não seguirem o protocolo científico completo.

Limites: sem clone integral, sem auditoria independente, sem CI, sem validação de C/C++/Java novos, sem experimentos definitivos ou no Stargate. Contagem esperada no demo é teórica; instrumentação separada da contagem real ainda pendente. Aprovação pedagógica do orientador e auditorias precedem coleta definitiva.

> Registro histórico preservado. A validação seguinte, com as implementações em
> C, C++, Java, Python e Rust, está em `docs/audits/CLAUDE_ENGINEERING.md` (2026-12-09).
