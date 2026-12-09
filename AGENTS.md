# Orientações para agentes de IA e colaboradores

Leia README.md, operacoes.md, docs/PROJETO.md, docs/METODOLOGIA.md e docs/GUIA_INICIAL.md antes de alterar código. A documentação é uma proposta científica, não um protocolo congelado.

- Trabalhe em branch própria. Antes de editar, explique o plano, arquivos e critérios de aceite. Prefira alterações pequenas e PRs revisáveis.
- Ensine junto: explique em português o que cada comando faz, os conceitos e por que a solução funciona. Não presuma familiaridade recente com ferramentas.
- Preserve o legado e autoria/licença MIT. Não faça deploy, não altere infraestrutura, não mude permissões ou segredos e não faça merge sem revisão humana.
- Não rode os programas legados com tamanhos padrão. Pilotos limitados; nenhuma coleta definitiva sem aprovação do orientador.
- Separe núcleo cronometrado, instrumentação, oráculo, entrada, saída e análise. Nunca substitua o núcleo por sort nativo. Não modifique a metodologia silenciosamente.
- Contagens de operações no fonte não são instruções, ciclos ou acessos físicos. Não apresente hipótese como conclusão. Não fabrique números, referências, logs, gráficos ou testes.
- Teste entradas vazias, iguais, negativas, limites e duplicadas; compare o vetor inteiro ao oráculo. C/C++: avisos e sanitizers separados de medição. Registre comandos, versões e resultados efetivamente executados.
- Use fontes bibliográficas verificáveis; marque lacunas e registre DOI/URL, data de acesso quando pertinente. Não copie conteúdo protegido.
- Não envie chaves, credenciais, dados pessoais, caminhos sensíveis ou logs privados para IA/PRs. Registre uso significativo de IA (ferramenta/modelo se conhecido, tarefa, decisão humana, teste).
- Conclua cada etapa com resumo, diff, testes reais, limitações e próximo passo. Se não houver ambiente ou acesso, declare o bloqueio; não afirme que executou.
