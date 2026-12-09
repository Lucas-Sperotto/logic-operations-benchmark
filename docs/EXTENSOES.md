# Extensões opcionais: Rust e Elixir

Avaliação feita na auditoria de 2026-12-09. A inclusão de qualquer extensão no
protocolo depende do orientador (decisão D-01 em `docs/DECISOES.md`).

## Rust — implementado como perfil experimental (`rust-O3`)

**Situação:** `src/rust/bubble_bench.rs` implementa o contrato completo (leitura
estrita, fases, `--info`, `--self-test`) usando apenas a biblioteca padrão. Compila
com `rustc`, sem `cargo` e sem downloads:

```bash
rustc --edition 2021 -C opt-level=3 -o build/rust-O3/bubble_bench src/rust/bubble_bench.rs
# ou: python3 -m bench.build --profiles rust-O3
```

Nesta auditoria, com rustc 1.97.0: passou no self-test (inclusive compilado sem
otimização, com verificação de estouro ligada), nos testes cruzados (saídas
idênticas às das outras linguagens) e no `clippy` padrão com `-D warnings`.

**Diferenças a declarar se entrar no estudo:**

- cada `a[j]` tem verificação de limites; o compilador (LLVM) pode ou não
  eliminá-la, e isso altera o código gerado;
- sem otimização, estouro aritmético encerra o programa (pânico); com
  `opt-level=3` o valor "dá a volta". No domínio do contrato não há estouro;
- usa o mesmo back-end do clang (LLVM): comparações com C/C++ devem considerar
  também gcc × clang;
- `std::time::Instant` usa `clock_gettime(CLOCK_MONOTONIC)` em sistemas Unix,
  segundo a documentação oficial.

**Recomendação:** manter fora dos perfis padrão até o piloto de C, C++, Java e
Python estar aprovado; depois, decidir com base na pergunta de pesquisa.

## Elixir — avaliado, não implementado

Elixir não estava instalado no ambiente da auditoria, e não havia rede para
instalar; por isso **não há código Elixir** neste repositório (código não testado
não foi incluído).

**O problema central é a equivalência algorítmica.** Em Elixir, os dados são
imutáveis:

| Representação | Acesso | Escrita | Consequência para o Bubble Sort |
|---|---|---|---|
| lista | O(i) | — (cria nova lista) | não serve: o algoritmo deixa de ser Θ(N²) |
| tupla + `put_elem` | O(1) | O(N): copia a tupla | Θ(N³) — outro algoritmo, na prática |
| `:array` (Erlang) | O(log N) | O(log N), estrutura persistente | fatores diferentes; ainda não é "in-place" |
| `:atomics` (Erlang, desde OTP 21.2) | O(1) | O(1), mutável | mais próximo dos demais; inteiros de 64 bits, índices a partir de 1, cada acesso é uma chamada de função do runtime |

**Caminho sugerido (tarefa X2 do backlog):** usar `:atomics.new(n, signed: true)`,
`:atomics.get/2` e `:atomics.put/3`, medir com
`:erlang.monotonic_time(:nanosecond)`, implementar o mesmo contrato (incluindo
`--self-test` com 15122 vetores) e acrescentar um perfil em `bench/profiles.py`.
Registrar a versão do Erlang/OTP: o compilador JIT BeamAsm só existe a partir da
OTP 24 (habilitado por padrão na maioria das plataformas x86-64).

**Ameaças específicas:** o tempo incluiria o custo das chamadas de `:atomics`
(modelo de execução muito diferente de um laço sobre memória contígua); a
semântica de 64 bits difere de int32; o coletor de lixo da BEAM é por processo.
Os resultados exigiriam discussão separada, e não uma comparação direta com C.

Referências verificadas (acesso em 2026-12-09): documentação do módulo `atomics`
(<https://www.erlang.org/doc/apps/erts/atomics.md>) e notas de lançamento da
OTP 24 (<https://erlang.org/downloads/24>).
