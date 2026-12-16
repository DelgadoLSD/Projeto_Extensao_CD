"""Converte a planilha do conjunto de desenvolvimento para os formatos de uso.

A planilha (aba "Dataset") tem as notícias e os rótulos do grupo. Este script
gera, em dados/gp2/:

- dev_noticias.json: as notícias no formato do G1, para entrar no lote;
- dev_gabarito.csv: os rótulos no formato de referência do G3, para a avaliação.

Uso (na raiz do repositório):

    python -m _gp2_analise_llm.modulo.preparar_dev
    python -m _gp2_analise_llm.modulo.preparar_dev --planilha <caminho.xlsx>

No gabarito só entram classificação e categorias. A coluna de localidade da
planilha não entra: ela foi escrita como anotação ("Mato Grosso (fora de MG)"),
e não como cópia do texto, então geraria erros de extração falsos.
"""

import argparse
import csv
import json

import openpyxl

from . import config

PLANILHA_PADRAO = config.RAIZ_GP2 / "dados" / "conjunto_desenvolvimento_gp2.xlsx"  # a planilha versionada no git
COLUNAS_GABARITO = ["id_noticia", "link", "classificacao", "categorias",
                    "doenca_agravo", "localidade", "data_evento", "evento"]


def ler_planilha(caminho) -> list[dict]:
    aba = openpyxl.load_workbook(caminho, data_only=True)["Dataset"]
    linhas = aba.iter_rows(values_only=True)
    cabecalho = [str(c).strip() if c else "" for c in next(linhas)]
    return [dict(zip(cabecalho, linha)) for linha in linhas if linha and linha[0]]


def para_noticia(linha: dict) -> dict:
    """Linha da planilha -> notícia no formato do G1 (mesmos 11 campos)."""
    texto = (linha.get("texto") or "").strip()
    return {
        "id": str(linha["id"]).strip(),
        "link": linha.get("link"),
        "fonte": linha.get("fonte"),
        "metodo_coleta": "conjunto_dev",
        "secao": None,
        "titulo": linha.get("titulo"),
        "texto": texto,
        "data_publicacao": str(linha["data_publicacao"]) if linha.get("data_publicacao") else None,
        "data_coleta": None,
        "status_extracao": "ok" if texto else "falha",
        "erro": None if texto else "texto ausente na planilha",
    }


def para_gabarito(linha: dict) -> dict:
    """Linha da planilha -> linha do gabarito do G3 (vários valores separados por |)."""
    categorias = json.loads(linha.get("categorias") or "[]")
    return {
        "id_noticia": str(linha["id"]).strip(),
        "link": linha.get("link"),
        "classificacao": linha["classificacao"].strip(),
        "categorias": "|".join(categorias) if categorias else "NENHUM",
        # Vazio = "não anotado": fica fora da conta na avaliação do G3.
        "doenca_agravo": "", "localidade": "", "data_evento": "", "evento": "",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--planilha", default=PLANILHA_PADRAO)
    args = p.parse_args()

    linhas = ler_planilha(args.planilha)
    config.PASTA_DADOS.mkdir(parents=True, exist_ok=True)

    noticias = config.PASTA_DADOS / "dev_noticias.json"
    with open(noticias, "w", encoding="utf-8") as f:
        json.dump([para_noticia(l) for l in linhas], f, ensure_ascii=False, indent=2)

    gabarito = config.PASTA_DADOS / "dev_gabarito.csv"
    with open(gabarito, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS_GABARITO)
        w.writeheader()
        w.writerows(para_gabarito(l) for l in linhas)

    print(f"{len(linhas)} notícias")
    print("Notícias:", noticias)
    print("Gabarito:", gabarito)


if __name__ == "__main__":
    main()
