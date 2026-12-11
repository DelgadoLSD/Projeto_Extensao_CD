"""Notícias do Grupo 1 -> Noticia. Único arquivo que conhece o formato do G1."""

from __future__ import annotations

from pathlib import Path

from .leitura import ErroDeFormato, ler_json, traduzir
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
    caminho = Path(caminho)
    arquivos = [caminho] if caminho.is_file() else sorted(
        p for p in caminho.rglob("*.json") if not p.name.startswith("vistos_"))
    return [n for arq in arquivos for n in ler_json(arq)]


def carregar(caminho: Path) -> list[Noticia]:
    return [converter(n) for n in ler_brutas(caminho)]


def montar_bruta(*, id_: str, texto: str, titulo: str = "", link: str | None = None,
                 fonte: str | None = None, data_publicacao: str | None = None) -> dict:
    """Notícia no formato do G1, para a que chega pela interface e não pela coleta."""
    nossos = {"id": id_, "link": link, "titulo": titulo, "texto": texto, "fonte": fonte,
              "data_publicacao": data_publicacao, "status": "ok"}
    return {MAPA[k]: v for k, v in nossos.items()}
