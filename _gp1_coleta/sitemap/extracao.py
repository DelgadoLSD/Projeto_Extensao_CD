"""Extração do texto das notícias em volume (pessoa B)."""

import time

import requests
import trafilatura

from robots import HEADERS, espera_minima, pode_acessar

TEXTO_MINIMO = 300  # caracteres; abaixo disso o texto é suspeito. Ajustem olhando os dados.

# Textos já vistos nesta execução, para detectar o "mesmo texto em notícias diferentes"
# (sinal de que a trafilatura pegou o menu do site, como na TV Alterosa).
_textos_vistos = {}

_ultimo_acesso = {}  # domínio -> instante do último acesso


def _esperar(url):
    """Respeita o intervalo mínimo (>= 1 s, ou o crawl-delay) entre acessos ao mesmo domínio."""
    from urllib.parse import urlsplit

    dominio = urlsplit(url).netloc
    espera = espera_minima(url, padrao=1.0)
    passou = time.time() - _ultimo_acesso.get(dominio, 0)
    if passou < espera:
        time.sleep(espera - passou)
    _ultimo_acesso[dominio] = time.time()


def extrair(link):
    """Baixa a página da notícia e extrai o texto.

    Devolve sempre um dict: {"texto", "status_extracao", "erro"}
    status_extracao: "ok", "parcial" (texto curto ou suspeito) ou "falha".
    """
    resultado = {"texto": None, "status_extracao": "falha", "erro": None}

    if not pode_acessar(link):
        resultado["erro"] = "bloqueado pelo robots.txt"
        return resultado

    _esperar(link)
    try:
        resp = requests.get(link, headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as e:
        resultado["erro"] = f"download: {e}"
        return resultado

    # with_metadata=True é necessário para vir título/data (aqui só usamos o texto,
    # porque título e data vêm do sitemap, que são mais confiáveis).
    doc = trafilatura.bare_extraction(resp.content, url=link, with_metadata=True)
    if doc is None or not doc.text:
        resultado["erro"] = "trafilatura não encontrou texto"
        return resultado

    texto = doc.text.strip()
    resultado["texto"] = texto

    # --- Verificação de qualidade ---
    if len(texto) < TEXTO_MINIMO:
        resultado["status_extracao"] = "parcial"
        resultado["erro"] = f"texto curto ({len(texto)} caracteres)"
    elif texto in _textos_vistos and _textos_vistos[texto] != link:
        resultado["status_extracao"] = "parcial"
        resultado["erro"] = "texto idêntico ao de outra notícia (menu em vez da matéria?)"
    else:
        resultado["status_extracao"] = "ok"
    # TODO: outras checagens (texto com muitos links/menus, "cookies", "assine", etc.)

    _textos_vistos[texto] = link
    return resultado


if __name__ == "__main__":
    # Teste rápido: python extracao.py <link>
    import sys

    r = extrair(sys.argv[1])
    print(r["status_extracao"], r["erro"])
    print((r["texto"] or "")[:300])
