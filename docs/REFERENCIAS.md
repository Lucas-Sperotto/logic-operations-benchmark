# Referências verificadas

Fontes usadas pela auditoria de 2026-12-09. Cada item teve autor, título, ano e
DOI/URL conferidos em páginas de editoras, repositórios institucionais ou
documentação oficial na data indicada. Esta lista **não** é a revisão
bibliográfica do trabalho (tarefa I4 do backlog): é o mínimo que sustenta as
afirmações feitas no código e nos documentos.

## Algoritmos e correção

- KNUTH, D. E. *The Art of Computer Programming*, v. 3: Sorting and Searching. 2. ed.
  Reading: Addison-Wesley, 1998. Seção 5.3.4 (redes de ordenação e princípio 0-1).
  Conferido por citações em artigos sobre redes de ordenação e na MathWorld
  (<https://mathworld.wolfram.com/SortingNetwork.html>). Acesso: 2026-12-09.
- CORMEN, T. H.; LEISERSON, C. E.; RIVEST, R. L.; STEIN, C. *Introduction to
  Algorithms*. MIT Press. Capítulo 2, Problema 2-2 (correção do bubblesort — inclui a
  exigência de provar que a saída é uma permutação da entrada) e Problema 2-4
  (inversões). Conferido em materiais de curso e soluções públicas que reproduzem
  os enunciados. Acesso: 2026-12-09.

## Metodologia de benchmarking

- MYTKOWICZ, T.; DIWAN, A.; HAUSWIRTH, M.; SWEENEY, P. F. Producing wrong data
  without doing anything obviously wrong! In: *ASPLOS '09*. ACM, 2009. p. 265–276.
  DOI: 10.1145/1508244.1508275 (anais); 10.1145/1508284.1508275 (SIGPLAN Notices).
- GEORGES, A.; BUYTAERT, D.; EECKHOUT, L. Statistically rigorous Java performance
  evaluation. In: *OOPSLA '07*. ACM, 2007. p. 57–76. DOI: 10.1145/1297027.1297033
  (anais); 10.1145/1297105.1297033 (SIGPLAN Notices).
- KALIBERA, T.; JONES, R. Rigorous benchmarking in reasonable time. In: *ISMM '13*.
  ACM, 2013. p. 63–74. DOI: 10.1145/2464157.2464160.
- BARRETT, E.; BOLZ-TEREICK, C. F.; KILLICK, R.; MOUNT, S.; TRATT, L. Virtual
  machine warmup blows hot and cold. *Proceedings of the ACM on Programming
  Languages*, v. 1, n. OOPSLA, art. 52, 2017. DOI: 10.1145/3133876.

## Estatística e geração de dados

- HYNDMAN, R. J.; FAN, Y. Sample quantiles in statistical packages. *The American
  Statistician*, v. 50, n. 4, p. 361–365, 1996. DOI: 10.1080/00031305.1996.10473566.
  (Quantil tipo 7 = padrão do R e do NumPy, usado em `bench/analysis.py`.)
- STEELE, G. L.; LEA, D.; FLOOD, C. H. Fast splittable pseudorandom number
  generators. In: *OOPSLA '14*. ACM, 2014. p. 453–472. DOI: 10.1145/2660193.2660195.
  (SplitMix64, em `bench/prng.py`; sequência conferida contra
  `java.util.SplittableRandom` do OpenJDK 21.)
- Python — *random: Notes on reproducibility*
  (<https://docs.python.org/3/library/random.html#notes-on-reproducibility>): só
  `random()` com o mesmo seeder tem a sequência garantida entre versões; por isso o
  projeto implementa o próprio gerador. Acesso: 2026-12-09.

## Relógios (documentação oficial; acesso em 2026-12-09)

- POSIX `clock_getres`/`clock_gettime`, The Open Group Base Specifications:
  <https://pubs.opengroup.org/onlinepubs/9799919799/functions/clock_getres.html>
  (`CLOCK_MONOTONIC` não pode ser ajustado por `clock_settime`).
- C++ `std::chrono::steady_clock`: <https://en.cppreference.com/w/cpp/chrono/steady_clock>
  (referência comunitária amplamente usada; o padrão ISO não é de acesso livre).
- Java `System.nanoTime()`:
  <https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()>
  (só para tempo decorrido; precisão de ns sem garantia de resolução de ns).
- Python `time.perf_counter_ns()`: <https://docs.python.org/3/library/time.html>
  (relógio monotônico no CPython; ponto de referência indefinido).
- Rust `std::time::Instant`: <https://doc.rust-lang.org/std/time/struct.Instant.html>
  (monotônico; em Unix usa `clock_gettime(CLOCK_MONOTONIC)`).

## Extensões

- Erlang `atomics`: <https://www.erlang.org/doc/apps/erts/atomics.md> (desde OTP 21.2;
  inteiros de 64 bits; índices a partir de 1).
- Erlang/OTP 24 (JIT BeamAsm): <https://erlang.org/downloads/24>.

## Lacunas

- Não foi feita revisão sistemática da literatura sobre comparação de desempenho
  entre linguagens; isso é parte do trabalho do estudante.
- Os livros (Knuth, Cormen et al.) foram conferidos por fontes secundárias
  confiáveis, não por consulta direta ao exemplar; confirmar páginas e edição na
  biblioteca antes de citar no texto acadêmico.
