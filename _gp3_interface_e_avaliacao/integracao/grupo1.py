"""Notícias do Grupo 1 -> Noticia. Único arquivo que conhece o formato do G1."""

from __future__ import annotations

from pathlib import Path

from .leitura import AUSENTE, ErroDeFormato, ler_json, pegar, traduzir
from .modelos import Noticia

# {nosso nome: nome no G1}. Se o G1 renomear um campo, mudar só o lado direito.
MAPA = {
    "id": "id",
    "link": "link",
    "titulo": "titulo",
    "texto": "texto",
    "fonte": "fonte",
    "data_publicacao": "data_publicacao",
    "status": "status_extracao",
}
# Onde o G1 deixa as notícias: as amostras do repositório e o que foi coletado neste computador.
PASTAS = ("_gp1_coleta/amostras", "dados/rss", "dados/api_wordpress", "dados/sitemap")
STATUS = ("ok", "parcial", "falha")
STATUS_FALHA = "falha"  # valor do status quando o texto não foi extraído


def id_da_noticia(bruta: dict) -> str | None:
    valor = traduzir(bruta, MAPA).get("id")
    return None if valor in (None, "") else str(valor)


def converter(bruta: dict) -> Noticia:
    id_ = id_da_noticia(bruta)
    if id_ is None:
        raise ErroDeFormato(f"notícia sem o campo {MAPA['id']!r}. Campos que vieram: "
                            f"{sorted(bruta)}. Se o G1 mudou, ajustar MAPA em integracao/grupo1.py")
    campos = traduzir(bruta, MAPA)
    return Noticia(
        id=id_,
        link=campos.get("link"),
        titulo=campos.get("titulo") or "",
        texto=campos.get("texto") or "",
        fonte=campos.get("fonte"),
        data_publicacao=campos.get("data_publicacao"),
        extraida=campos.get("status") != STATUS_FALHA,
    )


def ler_brutas(caminho: Path) -> list[dict]:
    """Notícias como o G1 as salvou (é assim que elas vão para o G2).

    Aceita um arquivo ou uma pasta; na pasta, ignora os registros `vistos_*`.
    """
    return [n for arq in arquivos_de_noticias(caminho) for n in _ler_arquivo(arq)]


def arquivos_de_noticias(caminho: Path) -> list[Path]:
    caminho = Path(caminho)
    return [caminho] if caminho.is_file() else sorted(
        p for p in caminho.rglob("*.json") if not p.name.startswith("vistos_"))


def _ler_arquivo(arquivo: Path) -> list[dict]:
    brutas = ler_json(arquivo)
    _conferir(brutas, arquivo)
    return brutas


def carregar_arquivo(arquivo: Path) -> list[Noticia]:
    return [converter(n) for n in _ler_arquivo(arquivo)]


def _conferir(brutas: list[dict], arquivo: Path) -> None:
    """Para se o formato mudou. Sem isso, um campo renomeado viraria vazio sem ninguém notar.

    Campo com valor nulo é normal (a coleta pode não achar a data, por exemplo).
    """
    problemas = []
    for nosso, externo in MAPA.items():
        faltam = sum(pegar(n, externo) is AUSENTE and pegar(n, nosso) is AUSENTE for n in brutas)
        if faltam:
            problemas.append(f"falta o campo {externo!r} em {faltam} de {len(brutas)} notícias")
    status = {str(s) for s in (traduzir(n, MAPA).get("status") for n in brutas) if s is not None}
    if status - set(STATUS):
        problemas.append(f"valor desconhecido em {MAPA['status']!r}: {sorted(status - set(STATUS))}")
    if problemas:
        vieram = sorted({k for n in brutas for k in n})
        raise ErroDeFormato(f"{arquivo}: {'; '.join(problemas)}. Campos que vieram: {vieram}. "
                            "Se o G1 mudou, ajustar MAPA ou STATUS em integracao/grupo1.py")


def carregar(caminho: Path) -> list[Noticia]:
    return [converter(n) for n in ler_brutas(caminho)]


def montar_bruta(*, id_: str, texto: str, titulo: str = "", link: str | None = None,
                 fonte: str | None = None, data_publicacao: str | None = None) -> dict:
    """Notícia no formato do G1, para a que chega pela interface e não pela coleta."""
    nossos = {"id": id_, "link": link, "titulo": titulo, "texto": texto, "fonte": fonte,
              "data_publicacao": data_publicacao, "status": "ok"}
    return {MAPA[k]: v for k, v in nossos.items()}
