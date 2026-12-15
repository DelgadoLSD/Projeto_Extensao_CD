"""Busca uma notícia avulsa pelo link, com o módulo de coleta do Grupo 1.

Único arquivo que usa o código do G1. As dependências dele (requests,
trafilatura...) só são necessárias aqui: sem elas, o resto do G3 funciona e
quem usa a interface pode colar o texto da notícia.
"""

from __future__ import annotations

import hashlib
import ipaddress
import socket
from urllib.parse import urlsplit

from . import grupo1


class ColetaFalhou(Exception):
    """Não deu para obter o texto da página. A mensagem é para quem usa a interface."""


def buscar(link: str) -> dict:
    """Notícia do link, no formato do G1."""
    _conferir_endereco(link)
    try:
        import requests
        import trafilatura

        from _gp1_coleta.comum.acesso import AcessoBloqueado, baixar
    except ImportError as erro:
        raise ColetaFalhou("As bibliotecas de coleta do Grupo 1 não estão instaladas "
                           f"(falta {erro.name}).") from erro
    try:
        pagina = baixar(link)
    except AcessoBloqueado as erro:
        raise ColetaFalhou("O site não permite acesso automático.") from erro
    except requests.RequestException as erro:
        raise ColetaFalhou("O site não respondeu ou recusou o acesso.") from erro
    doc = trafilatura.bare_extraction(pagina.content, url=link, with_metadata=True)
    if doc is None or not (doc.text or "").strip():
        raise ColetaFalhou("A página abriu, mas não foi possível encontrar o texto da notícia.")
    return grupo1.montar_bruta(
        id_=hashlib.sha1(link.encode()).hexdigest(), link=link, titulo=doc.title or "",
        texto=doc.text.strip(), fonte=doc.sitename, data_publicacao=doc.date)


def de_texto(texto: str, titulo: str = "", link: str | None = None) -> dict:
    """Notícia colada à mão."""
    chave = link or texto
    return grupo1.montar_bruta(id_=hashlib.sha1(chave.encode()).hexdigest(), link=link,
                               titulo=titulo, texto=texto)


def _conferir_endereco(link: str) -> None:
    """Recusa o que não é página da internet, para a interface não abrir a rede local."""
    p = urlsplit(link)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ColetaFalhou("Cole um link que comece com http:// ou https://.")
    try:
        enderecos = {x[4][0] for x in socket.getaddrinfo(p.hostname, None)}
    except OSError as erro:
        raise ColetaFalhou("Esse site não foi encontrado.") from erro
    if not all(ipaddress.ip_address(e.split("%")[0]).is_global for e in enderecos):
        raise ColetaFalhou("Esse link não é de um site da internet.")
