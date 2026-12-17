"""Leitura genérica de sitemaps de notícias.

Meta: uma função que sirva para todos os sites do método, tratando:
- sitemap simples (<urlset>) e arquivo de índice (<sitemapindex>);
- datas com e sem fuso horário;
- links que não são notícia.

Teste rápido, na raiz do repositório:
    python -m _gp1_coleta.sitemap.sitemap
"""

import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlsplit

from _gp1_coleta.comum.acesso import baixar
from _gp1_coleta.comum.noticia import FUSO_BRASILIA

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
        dt = dt.replace(tzinfo=FUSO_BRASILIA)
    return dt


def secao_do_link(link):
    """Primeiro trecho do caminho: em.com.br/gerais/2026/... -> 'gerais'."""
    partes = [p for p in urlsplit(link).path.split("/") if p]
    return partes[0] if partes else None


# Trechos de link de páginas que não são notícia. Cada regra veio de um caso visto na coleta.
LINKS_EXCLUIDOS = [
    # Estado de Minas: atalho para uma matéria que já está no sitemap com o link verdadeiro.
    # O link dá erro 404 (visto na coleta de 16/12/2026).
    "/redirect/",
    # Estado de Minas: a charge do dia é uma imagem, sem texto para analisar (1 por dia).
    # Sem barra no começo: no link, antes do nome vem o número da matéria (.../7555784-charge-...).
    "charge-do-jornal-estado-de-minas",
    # Correio Sudoeste: anúncios de vaga de emprego (13 de 50 itens do sitemap em 17/12/2026)
    # e avisos de falecimento (4 de 50).
    "/vaga-",
    "/vagas-",
    "/falecimento-",
    # O Tempo: alertas automáticos do Inmet para cidades do Brasil inteiro, com texto padrão
    # (303 de 1.000 itens do sitemap em 17/12/2026). Clima e o que é de fora de Minas estão fora
    # do escopo nos critérios do Grupo 2; o RSS faz o mesmo com as previsões automáticas do G1.
    "otempo.com.br/tempo/",
]


def eh_noticia(link, titulo):
    """Filtro para tirar o que não é notícia (ex.: vagas de emprego no Correio Sudoeste).

    As regras ficam em LINKS_EXCLUIDOS, e cada site novo pode trazer casos novos.
    """
    return not any(trecho in link for trecho in LINKS_EXCLUIDOS)


def _baixar_xml(url):
    """Baixa o XML respeitando o robots.txt e o intervalo entre acessos (ver comum/acesso.py).

    Levanta AcessoBloqueado se o robots.txt não permitir.
    """
    return ET.fromstring(baixar(url).content)


def ler_sitemap(url, desde=None, profundidade=0, secao_pelo_link=True):
    """Lê um sitemap de notícias e devolve uma lista de dicts:
        {"link", "titulo", "data_publicacao" (datetime com fuso), "secao"}

    desde: datetime com fuso; só devolve notícias publicadas depois dele.
           (Quem chama deve passar a última coleta menos ~1 h de margem.)
    secao_pelo_link: usar o primeiro trecho do caminho do link como seção. Desligar nos
           sites em que o link não traz a seção (ex.: /noticia/283115/...).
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
                noticias += ler_sitemap(loc.strip(), desde, profundidade + 1, secao_pelo_link)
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
                "secao": secao_do_link(link) if secao_pelo_link else None,
            }
        )
    return noticias


if __name__ == "__main__":
    lista = ler_sitemap("https://www.em.com.br/sitemap-news.xml")
    print(len(lista), "notícias")
    for n in lista[:5]:
        print(n["data_publicacao"], n["secao"], n["titulo"], n["link"])