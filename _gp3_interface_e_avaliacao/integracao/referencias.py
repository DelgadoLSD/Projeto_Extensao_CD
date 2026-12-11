"""Gabarito -> Referencia. Único arquivo que conhece o formato das referências.

Formatos aceitos (para o do professor, criar mais uma função e pô-la em
LEITORES):

- "csv": o formato do G3. Colunas `id_noticia`, `link`, `classificacao`,
  `categorias`, `doenca_agravo`, `localidade`, `data_evento`, `evento`. Só é
  obrigatório ter id ou link. Vários valores numa célula: separar com "|".
  Célula vazia = não anotado; NENHUM = a notícia não traz a informação.
- "rotulagem_g2": a planilha de rotulagem do G2 (abas Noticias, Rotulo_B e
  Rotulo_C). Usa só o que B e C rotularam igual. Serve para testes, não
  substitui as referências do professor.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .. import contrato as c
from .leitura import ErroDeFormato, ler_csv, ler_xlsx
from .modelos import Referencia

NENHUM = "NENHUM"
CAMPOS_LISTA = ("categorias", "doenca_agravo", "localidade", "data_evento", "evento")
COLUNAS_G3 = ("id_noticia", "link", "titulo", "classificacao", *CAMPOS_LISTA, "comentario")


def ler_csv_g3(caminho: Path) -> list[Referencia]:
    referencias = []
    for n, linha in enumerate(ler_csv(caminho), start=2):
        linha = {(k or "").strip(): v.strip() for k, v in linha.items() if isinstance(v, str)}
        if not any(linha.values()):
            continue
        referencias.append(converter_linha_g3(linha, f"{caminho}, linha {n}"))
    return referencias


def converter_linha_g3(linha: dict[str, str], onde: str) -> Referencia:
    if not linha.get("id_noticia") and not linha.get("link"):
        raise ErroDeFormato(f"{onde}: falta id_noticia ou link")
    campos = {k: _celula_lista(linha.get(k, "")) for k in CAMPOS_LISTA}
    if campos["categorias"]:
        campos["categorias"] = tuple(_valor(v, c.CATEGORIAS, onde) for v in campos["categorias"])
    return Referencia(
        id_noticia=linha.get("id_noticia") or None,
        link=linha.get("link") or None,
        classificacao=_valor(linha.get("classificacao", ""), c.CLASSES, onde),
        **campos,
    )


def gravar_csv_g3(caminho: Path, linhas: list[dict[str, str]]) -> None:
    """Grava no formato que `ler_csv_g3` lê, com ";" para abrir direto no Excel."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = caminho.with_suffix(".tmp")
    with open(novo, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, COLUNAS_G3, delimiter=";", restval="", extrasaction="ignore")
        escritor.writeheader()
        escritor.writerows(linhas)
    novo.replace(caminho)  # troca de uma vez: o arquivo nunca fica pela metade


def ler_rotulagem_g2(caminho: Path) -> list[Referencia]:
    abas = ler_xlsx(caminho)
    faltam = {"Noticias", "Rotulo_B", "Rotulo_C"} - abas.keys()
    if faltam:
        raise ErroDeFormato(f"{caminho}: faltam as abas {sorted(faltam)}")
    return juntar_rotulos_g2(abas["Noticias"], abas["Rotulo_B"], abas["Rotulo_C"], str(caminho))


def juntar_rotulos_g2(noticias, rotulos_b, rotulos_c, onde="rotulagem") -> list[Referencia]:
    b, c_ = ({x["Nº"]: x for x in r if x.get("Nº")} for r in (rotulos_b, rotulos_c))
    referencias = []
    for noticia in noticias:
        n = noticia.get("Nº")
        if n not in b or n not in c_:
            continue
        local = f"{onde}, {n}"
        classes = [_valor(x[n].get("Classificação", ""), c.CLASSES, local) for x in (b, c_)]
        if classes[0] is None or classes[0] != classes[1]:
            continue  # sem rótulo, ou os dois discordam
        cats = [{_valor(x[n].get(col, ""), c.CATEGORIAS, local)
                 for col in ("Categoria principal", "Categoria secundária")} - {None}
                for x in (b, c_)]
        referencias.append(Referencia(
            link=noticia["Link"],
            classificacao=classes[0],
            categorias=tuple(sorted(cats[0])) if cats[0] == cats[1] else None,
        ))
    return referencias


LEITORES = {"csv": ler_csv_g3, "rotulagem_g2": ler_rotulagem_g2}


def carregar(caminho: Path, formato: str | None = None) -> list[Referencia]:
    """Lê as referências. Sem `formato`, decide pela extensão do arquivo."""
    caminho = Path(caminho)
    formato = formato or {".csv": "csv", ".xlsx": "rotulagem_g2"}.get(caminho.suffix.lower())
    if formato not in LEITORES:
        raise ErroDeFormato(f"{caminho}: formato de referência desconhecido. "
                            f"Opções: {sorted(LEITORES)}")
    return LEITORES[formato](caminho)


def _celula_lista(celula: str) -> tuple[str, ...] | None:
    if not celula:
        return None
    if celula.upper() == NENHUM:
        return ()
    return tuple(v.strip() for v in celula.split("|") if v.strip())


def _valor(celula: str, permitidos, onde: str) -> str | None:
    if not celula.strip():
        return None
    valor = c.padronizar(celula)
    if valor not in permitidos:
        raise ErroDeFormato(f"{onde}: {celula!r} não é um de {list(permitidos)}")
    return valor
