"""Configuração do módulo de análise.

Os valores padrão podem ser trocados por variáveis de ambiente, sem mexer no
código. Útil para o G3, que chama `analisar(noticia)` sem outros argumentos:

    GP2_MODELO=qwen3:8b
    GP2_PROMPT=v1_simples
    OLLAMA_URL=http://localhost:11434
"""

import os
from pathlib import Path

# Modelo e versão de prompt usados quando nada é informado.
MODELO_PADRAO = os.environ.get("GP2_MODELO", "qwen3:4b")
PROMPT_PADRAO = os.environ.get("GP2_PROMPT", "v3_exemplos")

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")

# Opções de geração passadas ao Ollama.
#   temperature 0 + seed fixa: a mesma notícia dá a mesma resposta.
#   num_ctx: o padrão do Ollama (4096) pode cortar prompt + notícia sem aviso
#     (o corte começa pelo início, ou seja, pelo prompt de sistema). No conjunto
#     de desenvolvimento, o pior caso com a v3 (~4,4 mil tokens de prompt mais a
#     notícia mais longa, ~3,4 mil) passa de 8 mil tokens com a resposta.
OPCOES_GERACAO = {
    "temperature": 0,
    "seed": 42,
    "num_ctx": 12288,
}

# Tempo máximo de uma chamada. Folgado porque modelos que não cabem inteiros
# na GPU rodam parte na CPU e ficam bem mais lentos.
TIMEOUT_S = 300

# Quantas vezes chamar o LLM quando a resposta vier com formato inválido.
TENTATIVAS = 2

# Quantas vezes chamar o Ollama quando ele responder com erro interno (5xx),
# e quanto esperar entre as tentativas.
TENTATIVAS_SERVIDOR = 3
ESPERA_SERVIDOR_S = 15

RAIZ_GP2 = Path(__file__).resolve().parent.parent
PASTA_PROMPTS = RAIZ_GP2 / "prompts"
RAIZ_REPO = RAIZ_GP2.parent
PASTA_DADOS = RAIZ_REPO / "dados" / "gp2"

# --- Pipeline (ver docs/funcionamento_do_pipeline.md) -----------------------
# Onde o G1 grava as coletas: a mesma regra do _gp1_coleta/comum/armazenamento.py.
PASTA_DADOS_G1 = Path(os.environ.get("GP1_DADOS", RAIZ_REPO / "dados"))
# Métodos de coleta do G1 (pastas dentro de PASTA_DADOS_G1).
METODOS_G1 = ("rss", "api_wordpress", "sitemap")
# Onde o pipeline grava as análises de produção: um arquivo por dia (AAAA-MM-DD.json).
# Fica separada de experimentos/ (testes) e de dados/gp3/ (pasta da interface do G3).
PASTA_ANALISES_PIPELINE = Path(os.environ.get("GP2_SAIDA_PIPELINE", RAIZ_REPO / "dados" / "gp2" / "analises_diarias"))
# Quantos dias anteriores ao de hoje o pipeline também analisa (0 = só as coletas de hoje).
# Aumente para recuperar coletas que ficaram sem análise (ex.: computador desligado).
DIAS_PARA_TRAS = int(os.environ.get("GP2_DIAS_PARA_TRAS", "0"))
