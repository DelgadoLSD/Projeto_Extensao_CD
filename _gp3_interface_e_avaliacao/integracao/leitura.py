"""Leitura de arquivos e tradução de nomes, comum a todos os fornecedores."""

from __future__ import annotations

import csv
import io
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


class ErroDeFormato(ValueError):
    """O que veio de fora não está no formato esperado."""


AUSENTE = object()


def pegar(dado: dict, caminho: str):
    """Valor em `caminho`, que pode ter pontos ("metadados.modelo"). AUSENTE se não houver."""
    for parte in caminho.split("."):
        if not isinstance(dado, dict) or parte not in dado:
            return AUSENTE
        dado = dado[parte]
    return dado


def traduzir(dado: dict, mapa: dict[str, str]) -> dict:
    """Troca os nomes de fora pelos nossos. `mapa` é {nosso nome: nome de fora}.

    Se o nome de fora não existir, tenta o nosso: assim o mock e as rodadas
    salvas antes de uma mudança continuam legíveis. Campo que falta nos dois
    fica de fora do resultado.
    """
    saida = {}
    for nosso, externo in mapa.items():
        valor = pegar(dado, externo)
        if valor is AUSENTE:
            valor = pegar(dado, nosso)
        if valor is not AUSENTE:
            saida[nosso] = valor
    return saida


def ler_json(caminho: Path) -> list[dict]:
    """Registros de um JSON: uma lista, um objeto com uma lista dentro, ou JSONL."""
    texto = Path(caminho).read_text(encoding="utf-8-sig")
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError:
        try:
            dados = [json.loads(linha) for linha in texto.splitlines() if linha.strip()]
        except json.JSONDecodeError as erro:
            raise ErroDeFormato(f"{caminho}: não é um JSON válido ({erro})") from erro
    if isinstance(dados, dict):
        listas = [v for v in dados.values()
                  if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)]
        if len(listas) > 1:
            raise ErroDeFormato(f"{caminho}: há mais de uma lista de registros no arquivo")
        dados = listas[0] if listas else [dados]
    if not isinstance(dados, list) or not all(isinstance(x, dict) for x in dados):
        raise ErroDeFormato(f"{caminho}: esperada uma lista de objetos")
    return dados


def ler_csv(caminho: Path) -> list[dict]:
    """Linhas de um CSV, com vírgula ou ponto e vírgula, em UTF-8 ou no padrão do Excel."""
    bruto = Path(caminho).read_bytes()
    try:
        texto = bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = bruto.decode("cp1252")
    cabecalho = texto.split("\n", 1)[0]
    separador = ";" if cabecalho.count(";") > cabecalho.count(",") else ","
    return list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=separador))


def ler_xlsx(caminho: Path) -> dict[str, list[dict]]:
    """Abas de uma planilha, com a primeira linha como cabeçalho.

    Feito com a biblioteca padrão para o G3 não depender do openpyxl. Lê os
    valores salvos; fórmulas aparecem com o último resultado calculado.
    """
    n = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    r = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with zipfile.ZipFile(caminho) as z:
        textos = []
        if "xl/sharedStrings.xml" in z.namelist():
            textos = ["".join(t.text or "" for t in si.iter(n + "t"))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        destinos = {rel.get("Id"): posixpath.normpath(posixpath.join("/xl", rel.get("Target")))[1:]
                    for rel in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}

        def valor(celula):
            v = celula.find(n + "v")
            if celula.get("t") == "s" and v is not None:
                return textos[int(v.text)]
            if v is not None:
                return v.text or ""
            return "".join(t.text or "" for t in celula.iter(n + "t"))

        abas = {}
        for aba in ET.fromstring(z.read("xl/workbook.xml")).iter(n + "sheet"):
            linhas = [{re.match(r"[A-Z]+", c.get("r")).group(): valor(c) for c in linha}
                      for linha in ET.fromstring(z.read(destinos[aba.get(r)])).iter(n + "row")]
            linhas = [x for x in linhas if any(x.values())]
            titulos = linhas[0] if linhas else {}
            abas[aba.get("name")] = [{nome: x.get(col, "") for col, nome in titulos.items() if nome}
                                     for x in linhas[1:]]
        return abas
