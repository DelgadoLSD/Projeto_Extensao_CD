"""Extração do texto das notícias e verificação da qualidade do texto extraído.

Baseado no código que a Mari escreveu para o método sitemap (antigo sitemap/extracao.py).
"""

import requests
import trafilatura
from bs4 import BeautifulSoup

from _gp1_coleta.codigo_em_comum.acesso import AcessoBloqueado, baixar

TEXTO_MINIMO = 300  # caracteres; abaixo disso o texto é suspeito. Ajustar olhando os dados.

# Texto -> link da primeira notícia em que apareceu, para detectar o mesmo texto em notícias
# diferentes. Acontece quando o site republica a matéria com outro link (visto no G1) ou quando
# a extração pega o menu do site em vez da matéria (visto na TV Alterosa).
# Vale só durante uma execução do programa.
_textos_vistos = {}


def html_para_texto(html):
    """Converte um trecho de HTML em texto (ex.: conteúdo que vem no feed ou na API do WordPress)."""
    if not html:
        return ""
    return BeautifulSoup(html, "lxml").get_text("\n", strip=True)


def avaliar_texto(texto, link):
    """Classifica um texto já extraído. Devolve (status_extracao, erro).

    status_extracao: "ok", "parcial" (texto curto ou suspeito) ou "falha" (sem texto).
    """
    if not texto:
        return "falha", "texto vazio"
    if len(texto) < TEXTO_MINIMO:
        resultado = ("parcial", f"texto curto ({len(texto)} caracteres)")
    elif _textos_vistos.get(texto, link) != link:
        resultado = ("parcial", "texto idêntico ao de outra notícia (mesma matéria com outro link, "
                                "ou menu do site em vez da matéria)")
    else:
        resultado = ("ok", None)
    _textos_vistos.setdefault(texto, link)
    return resultado


def extrair_texto(link):
    """Baixa a página da notícia e extrai o texto com a trafilatura.

    Devolve sempre um dict: {"texto", "status_extracao", "erro"}.
    """
    try:
        resp = baixar(link)
    except AcessoBloqueado:
        return {"texto": None, "status_extracao": "falha", "erro": "bloqueado pelo robots.txt"}
    except requests.RequestException as e:
        return {"texto": None, "status_extracao": "falha", "erro": f"download: {e}"}

    # with_metadata=True: sem isso a trafilatura 2.x não preenche título e data.
    doc = trafilatura.bare_extraction(resp.content, url=link, with_metadata=True)
    if doc is None or not doc.text:
        return {"texto": None, "status_extracao": "falha", "erro": "trafilatura não encontrou texto"}

    texto = doc.text.strip()
    status, erro = avaliar_texto(texto, link)
    return {"texto": texto, "status_extracao": status, "erro": erro}
