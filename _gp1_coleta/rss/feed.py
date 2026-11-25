"""Leitura de um feed RSS/Atom: devolve as notícias com link, título, data, seção e conteúdo."""

import html
from datetime import datetime, timezone

import feedparser

from _gp1_coleta.codigo_em_comum.acesso import baixar
from _gp1_coleta.codigo_em_comum.extracao import html_para_texto
from _gp1_coleta.codigo_em_comum.noticia import FUSO_BRASILIA


def _data(item):
    """Data de publicação no horário de Brasília (o feedparser entrega em UTC)."""
    t = item.get("published_parsed") or item.get("updated_parsed")
    if not t:
        return None
    return datetime(*t[:6], tzinfo=timezone.utc).astimezone(FUSO_BRASILIA)


def _secao(item):
    termos = [t.get("term", "").strip() for t in item.get("tags", [])]
    return ", ".join(t for t in termos if t) or None


def _conteudo(item):
    """Texto completo da notícia, se o feed trouxer (campo content). O do G1 traz só um resumo."""
    for parte in item.get("content", []):
        texto = html_para_texto(parte.get("value", ""))
        if texto:
            return texto
    return None


def ler_feed(url_feed, filtro_link=None, secao_das_tags=True, excluir_links=()):
    """Lê o feed e devolve uma lista de dicts:
        {"link", "titulo", "data_publicacao" (datetime ou None), "secao", "conteudo" (texto ou None)}

    filtro_link: só entram os links que contêm este trecho.
    excluir_links: ficam de fora os links que contêm algum destes trechos.

    Levanta AcessoBloqueado (robots.txt), requests.RequestException (download)
    ou ValueError (feed sem itens).
    """
    resp = baixar(url_feed)
    feed = feedparser.parse(resp.content)
    if not feed.entries:
        raise ValueError(f"nenhum item no feed {url_feed}")

    noticias = []
    for item in feed.entries:
        link = (item.get("link") or "").strip()
        if not link or (filtro_link and filtro_link not in link):
            continue
        if any(trecho in link for trecho in excluir_links):
            continue
        noticias.append(
            {
                "link": link,
                "titulo": html.unescape(item.get("title", "")).strip(),
                "data_publicacao": _data(item),
                "secao": _secao(item) if secao_das_tags else None,
                "conteudo": _conteudo(item),
            }
        )
    return noticias
