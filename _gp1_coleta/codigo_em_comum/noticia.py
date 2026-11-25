"""Formato de saída das notícias, o mesmo para os três métodos de coleta.

É a proposta descrita no README do Grupo 1, ainda a fechar com o Grupo 2.
"""

import hashlib
from datetime import datetime
from zoneinfo import ZoneInfo  # no Windows, precisa do pacote tzdata

FUSO_BRASILIA = ZoneInfo("America/Sao_Paulo")

METODOS = ("rss", "api_wordpress", "sitemap")
STATUS = ("ok", "parcial", "falha")
CAMPOS = (
    "id",
    "link",
    "fonte",
    "metodo_coleta",
    "secao",
    "titulo",
    "texto",
    "data_publicacao",
    "data_coleta",
    "status_extracao",
    "erro",
)


def gerar_id(link):
    """Identificador da notícia: hash SHA-1 do link."""
    return hashlib.sha1(link.encode("utf-8")).hexdigest()


def agora():
    """Data e hora atuais no horário de Brasília."""
    return datetime.now(FUSO_BRASILIA)


def _para_iso(data):
    """datetime -> texto ISO 8601 no horário de Brasília. Sem fuso, assume Brasília."""
    if data is None or isinstance(data, str):
        return data
    if data.tzinfo is None:
        data = data.replace(tzinfo=FUSO_BRASILIA)
    return data.astimezone(FUSO_BRASILIA).isoformat()


def montar_noticia(*, link, fonte, metodo_coleta, titulo, texto, data_publicacao, data_coleta,
                   status_extracao, erro=None, secao=None):
    """Monta o dict de uma notícia com os campos do formato combinado, sempre na mesma ordem.

    data_publicacao e data_coleta podem ser datetime (de preferência com fuso) ou None.
    """
    if metodo_coleta not in METODOS:
        raise ValueError(f"metodo_coleta deve ser um de {METODOS}, veio {metodo_coleta!r}")
    if status_extracao not in STATUS:
        raise ValueError(f"status_extracao deve ser um de {STATUS}, veio {status_extracao!r}")
    return {
        "id": gerar_id(link),
        "link": link,
        "fonte": fonte,
        "metodo_coleta": metodo_coleta,
        "secao": secao,
        "titulo": titulo,
        "texto": texto,
        "data_publicacao": _para_iso(data_publicacao),
        "data_coleta": _para_iso(data_coleta),
        "status_extracao": status_extracao,
        "erro": erro,
    }
