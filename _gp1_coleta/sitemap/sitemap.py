"""Leitura genérica de sitemaps de notícias (pessoa A).

Meta: uma função que sirva para os 10 sites do método, tratando:
- sitemap simples (<urlset>) e arquivo de índice (<sitemapindex>);
- datas com e sem fuso horário;
- links que não são notícia.
"""

import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo  # no Windows: pip install tzdata

import requests

from robots import HEADERS, pode_acessar

FUSO_PADRAO = ZoneInfo("America/Sao_Paulo")

NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "news": "http://www.google.com/schemas/sitemap-news/0.9",
}


def parse_data(texto):
    """Converte a data do sitemap em datetime COM fuso. Se vier sem fuso, assume Brasília."""
    if not texto:
        return None
    texto = texto.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError:
        return None  # TODO: ver se algum site usa outro formato de data
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=FUSO_PADRAO)
    return dt


def secao_do_link(link):
    """Primeiro trecho do caminho: em.com.br/gerais/2026/... -> 'gerais'."""
    partes = [p for p in urlsplit(link).path.split("/") if p]
    return partes[0] if partes else None


def eh_noticia(link, titulo):
    """Filtro para tirar o que não é notícia (ex.: vagas de emprego no Correio Sudoeste)."""
    # TODO: começar simples (retornar True) e ir adicionando regras
    # conforme aparecerem casos nos outros sites.
    return True


def _baixar_xml(url):
    if not pode_acessar(url):
        raise PermissionError(f"robots.txt não permite acessar {url}")
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return ET.fromstring(resp.content)


def ler_sitemap(url, desde=None, profundidade=0):
    """Lê um sitemap de notícias e devolve uma lista de dicts:
        {"link", "titulo", "data_publicacao" (datetime com fuso), "secao"}

    desde: datetime com fuso; só devolve notícias publicadas depois dele.
           (Quem chama deve passar a última coleta menos ~1 h de margem.)
    """
    raiz = _baixar_xml(url)
    tag = raiz.tag.split("}")[-1]  # remove o namespace

    # Caso 1: arquivo de índice, que só lista outros sitemaps.
    if tag == "sitemapindex":
        if profundidade >= 2:  # evita loop infinito
            return []
        noticias = []
        for filho in raiz.findall("sm:sitemap", NS):
            loc = filho.findtext("sm:loc", namespaces=NS)
            # TODO: em índices grandes, pegar só os filhos recentes / com "news" no nome
            if loc:
                noticias += ler_sitemap(loc.strip(), desde, profundidade + 1)
        return noticias

    # Caso 2: sitemap com as notícias.
    noticias = []
    for item in raiz.findall("sm:url", NS):
        link = (item.findtext("sm:loc", namespaces=NS) or "").strip()
        titulo = (item.findtext("news:news/news:title", namespaces=NS) or "").strip()
        data = parse_data(item.findtext("news:news/news:publication_date", namespaces=NS))
        # TODO: se não houver <news:news>, tentar <lastmod> como data

        if not link or not eh_noticia(link, titulo):
            continue
        if desde is not None and data is not None and data <= desde:
            continue

        noticias.append(
            {
                "link": link,
                "titulo": titulo,
                "data_publicacao": data,
                "secao": secao_do_link(link),
            }
        )
    return noticias


if __name__ == "__main__":
    # Teste rápido: python sitemap.py
    lista = ler_sitemap("https://www.em.com.br/sitemap-news.xml")
    print(len(lista), "notícias")
    for n in lista[:5]:
        print(n["data_publicacao"], n["secao"], n["titulo"], n["link"])
