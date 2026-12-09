"""Ferramentas do benchmark (somente biblioteca padrão do Python 3.10+).

Módulos:
- contract: regras do formato de entrada/saída compartilhado pelas implementações;
- prng: gerador SplitMix64 documentado (não depende do gerador nativo do Python);
- inputs: geração reproduzível de vetores e manifesto com SHA-256;
- counts: contagens teóricas e versões instrumentadas (nunca cronometradas);
- profiles/build: perfis de compilação e execução por linguagem;
- sysinfo: coleta do ambiente sem hostname, usuário ou caminhos pessoais;
- runner: execução serial de pilotos com timeout, manifesto e CSV bruto;
- validate: verificação de um diretório out/<run_id>/;
- analysis/plots: resumos estatísticos e gráficos a partir de dados reais.

Nada aqui produz resultados científicos por si só: os números vêm apenas de
execuções reais registradas em out/<run_id>/.
"""
