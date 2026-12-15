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
