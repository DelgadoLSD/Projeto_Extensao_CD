"""Junta notícia, análise e referência da mesma notícia."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from ..integracao import Analise, ErroDeFormato, Noticia, Referencia


@dataclass(frozen=True)
class Par:
    noticia: Noticia
    analise: Analise
    referencia: Referencia


@dataclass
class Alinhamento:
    pares: list[Par] = field(default_factory=list)
    sem_noticia: list[Referencia] = field(default_factory=list)  # referência de notícia não coletada
    sem_analise: list[Referencia] = field(default_factory=list)  # notícia que o LLM não analisou


def alinhar(noticias: list[Noticia], analises: list[Analise],
            referencias: list[Referencia]) -> Alinhamento:
    por_id = {n.id: n for n in noticias}
    por_link = {}
    for n in noticias:
        if n.link:
            por_link.setdefault(chave_link(n.link), n)
    analise_por_id = {}
    for a in analises:
        if a.id_noticia in analise_por_id:
            raise ErroDeFormato(f"a notícia {a.id_noticia} tem mais de uma análise no arquivo")
        analise_por_id[a.id_noticia] = a

    saida = Alinhamento()
    usadas = set()
    for ref in referencias:
        noticia = por_id.get(ref.id_noticia)
        if noticia is None and ref.link:
            noticia = por_link.get(chave_link(ref.link))
        if noticia is None:
            saida.sem_noticia.append(ref)
            continue
        if noticia.id in usadas:
            raise ErroDeFormato(f"a notícia {noticia.id} ({noticia.link}) tem mais de uma referência")
        usadas.add(noticia.id)
        if noticia.id not in analise_por_id:
            saida.sem_analise.append(ref)
        else:
            saida.pares.append(Par(noticia, analise_por_id[noticia.id], ref))
    return saida


def chave_link(link: str) -> str:
    """Link sem o que não identifica a página: protocolo, www, rastreio (utm_*), âncora e / final."""
    p = urlsplit(link.strip())
    consulta = "&".join(x for x in p.query.split("&") if x and not x.startswith("utm_"))
    return (p.netloc.lower().removeprefix("www.") + p.path.rstrip("/")
            + (f"?{consulta}" if consulta else ""))
