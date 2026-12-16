"""Etapa de análise do pipeline: analisa as notícias coletadas hoje pelo Grupo 1.

Lê as rodadas de coleta do G1 do dia, em dados/<método>/<fonte>/AAAA-MM-DD_HHMMSS.json,
e acumula as análises num arquivo por dia, na pasta de produção do G2:

    dados/gp2/analises_diarias/AAAA-MM-DD.json

O modelo e o prompt de produção são os padrões do config.py (qwen3:4b e v3_exemplos) e ficam
registrados nos metadados de cada análise.

O dia é o da coleta (tirado do nome do arquivo do G1). Cada execução analisa só as notícias
que ainda não estão no arquivo do dia, então uma execução interrompida continua de onde parou.
config.DIAS_PARA_TRAS > 0 inclui também os dias anteriores, para recuperar o que ficou para trás.

Uso à mão, na raiz do repositório (a rodada agendada do G1 chama este mesmo comando depois da coleta):

    python -m _gp2_analise_llm.modulo.pendentes

Ver docs/funcionamento_do_pipeline.md.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

import requests

from . import config
from .lote import analisar_pendentes_de, carregar


def coletas_do_dia(dia: date) -> list[Path]:
    """Arquivos de rodada do G1 de um dia, em ordem (ignora os registros vistos_*)."""
    prefixo = dia.isoformat()  # os arquivos do G1 começam com AAAA-MM-DD
    arquivos = []
    for metodo in config.METODOS_G1:
        pasta = config.PASTA_DADOS_G1 / metodo
        arquivos += [a for a in pasta.glob(f"*/{prefixo}_*.json") if not a.name.startswith("vistos_")]
    return sorted(arquivos, key=lambda a: a.name)


def noticias_do_dia(dia: date) -> list[dict]:
    """Notícias de todas as coletas do dia, sem repetir id."""
    vistas, noticias = set(), []
    for arquivo in coletas_do_dia(dia):
        for n in carregar(arquivo):
            if n.get("id") not in vistas:
                vistas.add(n.get("id"))
                noticias.append(n)
    return noticias


def arquivo_do_dia(dia: date) -> Path:
    return config.PASTA_ANALISES_PIPELINE / f"{dia.isoformat()}.json"


def ollama_no_ar() -> bool:
    try:
        return requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=5).ok
    except requests.RequestException:
        return False


def analisar_pendentes(modelo: str | None = None, prompt: str | None = None, hoje: date | None = None) -> int:
    """Analisa o que falta dos dias configurados. Devolve 0 se deu tudo certo, 1 se não."""
    modelo = modelo or config.MODELO_PADRAO
    prompt = prompt or config.PROMPT_PADRAO
    hoje = hoje or date.today()

    if not ollama_no_ar():
        print(f"Ollama fora do ar em {config.OLLAMA_URL}: a análise fica para a próxima rodada.")
        return 1

    for atras in range(config.DIAS_PARA_TRAS, -1, -1):  # do dia mais antigo para hoje
        dia = hoje - timedelta(days=atras)
        noticias = noticias_do_dia(dia)
        if not noticias:
            print(f"{dia:%d/%m/%Y}: nenhuma coleta.")
            continue
        saida = arquivo_do_dia(dia)
        print(f"{dia:%d/%m/%Y}: {len(coletas_do_dia(dia))} arquivo(s) de coleta -> {saida.name}")
        try:
            _, contagem = analisar_pendentes_de(noticias, saida, modelo, prompt)
        except RuntimeError as erro:  # ex.: o Ollama caiu no meio; o que foi feito já está salvo
            print(f"Análise interrompida: {erro}")
            return 1
        if contagem:
            print(f"Resumo: {dict(contagem)}")
    return 0


if __name__ == "__main__":
    sys.exit(analisar_pendentes())
