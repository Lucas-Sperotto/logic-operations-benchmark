# Revisão integrada para entrega ao estudante — 2026-12-09

## Escopo e evidências
PR #4, base 5e6415ff6c9214c4daae89af82041d4a29ce7d86, cabeça auditada do Claude 1d64c7aa6ba77494a2117fcdd2125235cd07de52. O Claude reportou 84 testes, verificações C/C++, 192 processos e 384 repetições de fumaça; sem resultados científicos publicados. Ver relatório original, seção 16, e PR.

O Gemini, na Rodada 2, identificou 84 entradas do ZIP, mas **leu zero linhas do código/documentos, executou zero testes e fez zero consultas externas**. Seu parecer é uma revisão conceitual/estrutural, não uma segunda validação do código. Não atribuir a ele conformidade da implementação. O parecer é resumido abaixo; o original foi entregue ao orientador.

Verificação adicional por ChatGPT: inspeção direta de README, DECISOES, CONTRATO, METODOLOGIA, APRESENTACAO_DADOS, REFERENCIAS, perfis, análise (trechos), validador, testes do validador e cinco núcleos pelo GitHub. A recuperação integral do commit pelo terminal falhou (DNS de codeload.github.com); portanto a execução local usou arquivos extraídos do patch original f3e283a, não o snapshot final. Os blobs dos cinco núcleos coincidiram com a cabeça remota (C fa3216f4, C++ 42f44eb6, Java de9e52e1, Python 0006d719, Rust eba36295). Python 3.13.5: 6 testes de contrato, 9 de entradas, 6 de análise (21 aprovados no patch original). Compilados os seis perfis padrão; 6 vetores × 2 núcleos × 6 perfis = 72 comparações de saída byte a byte contra oráculo, todas aprovadas. Rust não disponível neste ambiente. A tentativa de suíte ampla não terminou no limite da sessão e faltavam arquivos-base; não foi contabilizada. Não houve reexecução integral dos 84 testes da cabeça nem sanitizers independentes.

## Resolução dos achados
| Achado | Tratamento | Estado |
|---|---|---|
| Gemini não extraiu ZIP | Declarado aqui; inspeção dirigida de arquivos pelo GitHub | auditoria externa integral pendente |
| S1: legado na raiz | README e trilha de início distinguem fontes históricos e canônicos | sinalizado; mudança de caminho postergada |
| S2: dependências | stdlib para núcleo/runner/testes básicos, requirements-analysis.txt opcional; registro de versões | faixas propostas; instalação limpa ainda não testada |
| S3: inlining | C/C++ sem LTO, Rust inline(never) e black_box, JVM com otimização padrão; Python função normal; sem forçar equivalência de máquina | confirmado em fontes/contrato; análise de assembly por perfil pendente no piloto |
| S4: sobrecarga/deriva documental | COMECE_AQUI e mapa de autoridade, diagnóstico e primeiro teste pequeno | implementado |
| Validador: CSV truncado/excedente, números extremos, linhas auxiliares fora de faixa, logs duplicados, contagens vazias | guardas adicionais e testes de regressão em tests/test_validate.py | revisão estática; nova suíte precisa ser executada |
| Tempo e estatística | decisão D-08 por processo; descrição de amostras por sessão, equivalência não inferida de IC contendo igualdade; razões por célula | documentado; piloto dimensionará inferência |
| Revisão bibliográfica | preservar referências e distinguir verificação reportada pelo Claude de nova verificação independente | pendente de revisão pelo estudante |
| Novos algoritmos | Selection Sort/Bitonic Sort como extensão opcional, não requisito | escopo preservado |

## Parecer
GO para fork, estudo, exemplos pequenos e execução local de testes. GO condicionado para piloto: suíte completa do snapshot integrado aprovada, dependências instaladas, máquina física dedicada e autorização do orientador. NO-GO para coleta científica definitiva, acesso ao Stargate ou ranking de linguagens. Antes da coleta, resolver decisões dependentes do piloto, revisar bibliografia, aprovar protocolo e garantir evidências reproduzíveis.

Nenhuma alteração transforma operações no fonte em garantia de instruções ou tempo constante. As contagens de Callgrind são observações do ambiente e perfis auditados, não medições de ciclos ou desempenho físico. Não inferir taxa de erro de predição de desvios pela proporção de trocas.
