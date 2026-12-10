"""Roda um analisador (mock ou G2) sobre notícias do G1 e salva as análises.

Na raiz do repositório:

    python -m _gp3_interface_e_avaliacao.executar
    python -m _gp3_interface_e_avaliacao.executar --falhas realistas
    python -m _gp3_interface_e_avaliacao.executar --analisador gp2 \
        --alvo _gp2_analise_llm.modulo.analise:analisar

A saída é salva como veio do analisador, sem normalizar, para que os erros
de formato possam ser medidos depois. Quem lê usa `contrato.normalizar`.
"""

from __future__ import annotations

import argparse
import collections
import json
from datetime import datetime
from pathlib import Path

from . import contrato
from .analisador import analisar_lote, obter_analisador
from .mock.analisador_mock import FALHAS_REALISTAS, SEM_FALHAS

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA_PADRAO = RAIZ / "_gp1_coleta/amostras/rss_g1_zona_da_mata_2026-11-25.json"
SAIDA_PADRAO = RAIZ / "dados/gp3/analises"


def carregar_noticias(caminho: Path) -> list[dict]:
    """Lê um JSON do G1 ou todos os JSON de uma pasta (ignora os `vistos_*`)."""
    arquivos = [caminho] if caminho.is_file() else sorted(
        p for p in caminho.rglob("*.json") if not p.name.startswith("vistos_"))
    noticias = []
    for arq in arquivos:
        noticias += json.loads(arq.read_text(encoding="utf-8"))
    return noticias


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--analisador", choices=["mock", "gp2"], default=None)
    p.add_argument("--alvo", help="função do G2, no formato modulo:funcao")
    p.add_argument("--falhas", choices=["nenhuma", "realistas"], default="nenhuma",
                   help="falhas simuladas pelo mock")
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--entrada", type=Path, default=ENTRADA_PADRAO)
    p.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    a = p.parse_args(argv)

    falhas = FALHAS_REALISTAS if a.falhas == "realistas" else SEM_FALHAS
    analisador = obter_analisador(a.analisador, alvo=a.alvo, falhas=falhas, semente=a.semente)
    noticias = carregar_noticias(a.entrada)
    analises = analisar_lote(noticias, analisador)

    a.saida.mkdir(parents=True, exist_ok=True)
    nome = analisador.nome.split(":")[0]
    base = f"{nome}_{datetime.now():%Y%m%d_%H%M%S}"
    arquivo = a.saida / f"{base}.json"
    n = 1
    while arquivo.exists():  # nunca sobrescreve uma rodada anterior
        n += 1
        arquivo = a.saida / f"{base}_{n}.json"
    arquivo.write_text(json.dumps(analises, ensure_ascii=False, indent=2), encoding="utf-8")

    normalizadas = [contrato.normalizar(x) for x in analises]
    classes = collections.Counter(x["classificacao"] for x in normalizadas)
    com_problema = sum(1 for x in normalizadas if x["_problemas"])
    print(f"{len(analises)} notícias analisadas por {analisador.nome}")
    for classe, n in classes.most_common():
        print(f"  {classe}: {n}")
    print(f"  com problema de formato: {com_problema}")
    print(f"salvo em {arquivo.relative_to(RAIZ) if arquivo.is_relative_to(RAIZ) else arquivo}")


if __name__ == "__main__":
    main()
