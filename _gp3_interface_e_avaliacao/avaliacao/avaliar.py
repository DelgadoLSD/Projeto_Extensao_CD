"""Avalia uma rodada de análises do LLM.

Na raiz do repositório:

    python -m _gp3_interface_e_avaliacao.avaliacao.avaliar \
        --analises dados/gp3/analises/mock_20261210_140000.json \
        --referencias referencias.csv

Sem --referencias, avalia só a fundamentação. Salva metricas.json e as
planilhas erros.csv, extracao.csv e fundamentacao.csv em
dados/gp3/avaliacao/<rodada>/. Depois de preencher a coluna "julgamento" de
fundamentacao.csv ou de extracao.csv, rodar de novo com --julgamentos ou
--julgamentos-eventos.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

from .. import contrato as c
from ..integracao import ErroDeFormato, grupo1, grupo2, referencias
from . import classificacao, extracao, fundamentacao
from .alinhamento import alinhar

RAIZ = Path(__file__).resolve().parents[2]
NOTICIAS_PADRAO = RAIZ / "_gp1_coleta/amostras/rss_g1_zona_da_mata_2026-11-25.json"
SAIDA_PADRAO = RAIZ / "dados/gp3/avaliacao"
COLUNAS = {
    "erros": ("erro", "id_noticia", "titulo", "link", "referencia", "llm",
              "justificativa_llm", "problemas"),
    "extracao": extracao.COLUNAS,
    "fundamentacao": fundamentacao.COLUNAS,
}


def avaliar_com_referencias(noticias, analises, refs, julgamentos_eventos=None) -> tuple[dict, dict]:
    """Métricas de classificação e extração, e as planilhas de cada uma.

    Só entra o que a referência traz: sem nenhuma classe anotada não há
    classificação, e sem nenhum campo anotado não há extração.
    """
    al = alinhar(noticias, analises, refs)
    if not al.pares:
        raise ErroDeFormato("nenhuma referência corresponde às notícias analisadas")
    # Notícia sem texto não vai ao modelo (o G2 devolve "inconclusiva" sem chamá-lo):
    # contar como acerto ou erro dele enganaria. Fica fora de Q1 a Q3 e é contada à parte.
    com_texto = [p for p in al.pares if tem_texto(p.noticia)]
    metricas = {"cobertura": {
        "referencias": len(refs),
        "avaliadas": len(al.pares),
        "sem_noticia": len(al.sem_noticia),
        "sem_analise": len(al.sem_analise),
        "sem_texto": len(al.pares) - len(com_texto),
    }}
    planilhas = {}
    com_classe = [p for p in com_texto if p.referencia.classificacao is not None]
    if com_classe:
        metricas["com_problema_de_formato"] = sum(1 for p in com_classe if p.analise.problemas)
        metricas["classificacao"] = classificacao.avaliar(
            (p.referencia.classificacao, p.analise.classificacao) for p in com_classe)
        planilhas["erros"] = _erros_de_classificacao(com_classe)
    m, linhas = extracao.avaliar(com_texto, julgamentos_eventos)
    if m["campos"]:
        metricas["extracao"], planilhas["extracao"] = m, linhas
    return metricas, planilhas


def tem_texto(noticia) -> bool:
    return bool(noticia.extraida and noticia.texto.strip())


def _erros_de_classificacao(pares) -> list[dict]:
    erros = []
    for p in pares:
        erro = classificacao.tipo_de_erro(p.referencia.classificacao, p.analise.classificacao)
        if erro:
            erros.append({
                "erro": erro,
                "id_noticia": p.noticia.id,
                "titulo": p.noticia.titulo,
                "link": p.noticia.link,
                "referencia": p.referencia.classificacao,
                "llm": p.analise.classificacao or "",
                "justificativa_llm": p.analise.justificativa or "",
                "problemas": "; ".join(p.analise.problemas),
            })
    erros.sort(key=lambda e: e["erro"])
    return erros


def rotulos_modelo(analises) -> list[str]:
    return sorted({f"{a.modelo or '?'} / {a.versao_prompt or '?'}" for a in analises})


def salvar(pasta: Path, metricas: dict, **planilhas: list[dict]) -> None:
    """Grava metricas.json e um CSV para cada planilha (ver COLUNAS)."""
    pasta.mkdir(parents=True)
    (pasta / "metricas.json").write_text(
        json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    for nome, linhas in planilhas.items():
        gravar_csv(pasta / f"{nome}.csv", COLUNAS[nome], linhas)


def gravar_csv(caminho: Path, colunas, linhas: list[dict]) -> None:
    # utf-8-sig e ";" para abrir direto no Excel em português
    with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, colunas, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)


def nova_pasta(saida: Path, nome: str) -> Path:
    """Caminho ainda não usado: uma avaliação nunca sobrescreve outra."""
    base = f"{nome}_{datetime.now():%Y%m%d_%H%M%S}"
    pasta, n = saida / base, 1
    while pasta.exists():
        n += 1
        pasta = saida / f"{base}_{n}"
    return pasta


def resumo(metricas: dict) -> str:
    linhas = [f"modelo / prompt: {', '.join(metricas['modelos'])}"]
    if "cobertura" in metricas:
        cob = metricas["cobertura"]
        linhas.append(f"referências avaliadas: {cob['avaliadas']} de {cob['referencias']} "
                      f"({cob['sem_noticia']} sem notícia coletada, {cob['sem_analise']} sem análise)")
        if cob.get("sem_texto"):
            linhas.append(f"fora das métricas por falha na extração do texto: {cob['sem_texto']}")
    if "classificacao" in metricas:
        linhas += ["", *_resumo_classificacao(metricas)]
    if "extracao" in metricas:
        linhas += ["", *_resumo_extracao(metricas["extracao"])]
    if "fundamentacao" in metricas:
        linhas += ["", *_resumo_fundamentacao(metricas["fundamentacao"])]
    if any(m.startswith("mock") for m in metricas["modelos"]):
        linhas += ["", "ATENÇÃO: análises do mock. Os números não medem nenhum LLM."]
    return "\n".join(linhas)


def _resumo_classificacao(metricas: dict) -> list[str]:
    cl = metricas["classificacao"]
    linhas = [
        f"CLASSIFICAÇÃO ({cl['total']} notícias)",
        f"{'':26}{'precisão':>10}{'recall':>10}{'F1':>10}{'na ref.':>10}",
    ]
    for k in c.CLASSES:
        m = cl["por_classe"][k]
        linhas.append(f"{c.ROTULOS_CLASSE[k]:26}{_pct(m['precisao']):>10}{_pct(m['recall']):>10}"
                      f"{_pct(m['f1']):>10}{m['na_referencia']:>10}")
    return linhas + [
        f"F1 macro: {_pct(cl['f1_macro'])}   acurácia: {_pct(cl['acuracia'])}   "
        f"recall de triagem: {_pct(cl['recall_triagem'])}",
        f"sem resposta válida: {cl['sem_resposta_valida']}   "
        f"com problema de formato: {metricas['com_problema_de_formato']}",
    ]


def _resumo_extracao(m: dict) -> list[str]:
    fora = f" ({m['sem_texto']} notícias sem texto ficaram de fora)" if m["sem_texto"] else ""
    linhas = [f"EXTRAÇÃO{fora}",
              f"{'':26}{'acurácia':>10}{'precisão':>10}{'recall':>10}{'F1':>10}{'anotadas':>10}"]
    for campo in extracao.CAMPOS:
        x = m["campos"].get(campo)
        if x is None:
            linhas.append(f"{campo:26}(nenhuma notícia anotada)")
        elif campo == extracao.CAMPO_EVENTO:
            linhas.append(f"{campo:26}{_pct(x['taxa_correta']):>10}{'':30}{x['anotadas']:>10}")
            if x["a_julgar"]:
                linhas.append(f"  {x['a_julgar']} eventos por julgar (coluna julgamento de extracao.csv)")
        else:
            linhas.append(f"{campo:26}{_pct(x['acuracia']):>10}{_pct(x['precisao']):>10}"
                          f"{_pct(x['recall']):>10}{_pct(x['f1']):>10}{x['anotadas']:>10}")
    return linhas


def _resumo_fundamentacao(m: dict) -> list[str]:
    ev, val, j = m["evidencias"], m["valores_extraidos"], m["justificativas"]
    fora = "".join(f", {n} {k.replace('_', ' ')}" for k, n in m["nao_avaliadas"].items())
    linhas = [
        "FUNDAMENTAÇÃO",
        f"análises: {m['analises_avaliadas']}{fora}",
        f"evidências: {ev['total']}, das quais {_pct(ev['taxa_literal'])} literais "
        f"({ev['literal']} literais, {ev['no_titulo']} no título, "
        f"{ev['aproximada']} aproximadas, {ev['nao_encontrada']} não encontradas)",
        f"relevantes ou inconclusivas sem evidência: {ev['noticias_sem_evidencia_que_deveriam_ter']}",
        f"doença, local e data: {val['fora_do_texto']} de {val['total']} fora do texto",
    ]
    if j["julgadas"]:
        linhas.append(f"justificativas sustentadas: {_pct(j['taxa_sustentada'])} "
                      f"de {j['julgadas']} julgadas (total: {j['total']})")
        for k in c.CLASSES:
            x = j["por_classe"][k]
            linhas.append(f"  {c.ROTULOS_CLASSE[k]:24}{_pct(x['taxa_sustentada']):>8}  "
                          f"({x['julgadas']} de {x['total']} julgadas)")
    else:
        linhas.append(f"justificativas: nenhuma das {j['total']} julgada ainda "
                      "(preencher a coluna julgamento de fundamentacao.csv)")
    return linhas


def _pct(valor) -> str:
    return "-" if valor is None else f"{valor:.1%}"


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--analises", type=Path, required=True, help="JSON salvo pelo executar.py")
    p.add_argument("--referencias", type=Path)
    p.add_argument("--formato-referencias", choices=sorted(referencias.LEITORES),
                   help="padrão: pela extensão do arquivo")
    p.add_argument("--julgamentos", type=Path,
                   help="fundamentacao.csv desta mesma rodada, já preenchida")
    p.add_argument("--julgamentos-eventos", type=Path,
                   help="extracao.csv desta mesma rodada, com os eventos julgados")
    p.add_argument("--noticias", type=Path, default=NOTICIAS_PADRAO)
    p.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    a = p.parse_args(argv)

    if a.julgamentos_eventos and not a.referencias:
        p.error("--julgamentos-eventos precisa de --referencias")
    try:
        noticias, analises = grupo1.carregar(a.noticias), grupo2.carregar(a.analises)
        metricas, planilhas = {"modelos": rotulos_modelo(analises)}, {}
        if a.referencias:
            refs = referencias.carregar(a.referencias, a.formato_referencias)
            eventos = (extracao.ler_julgamentos(a.julgamentos_eventos)
                       if a.julgamentos_eventos else None)
            m, planilhas = avaliar_com_referencias(noticias, analises, refs, eventos)
            metricas.update(m)
        julgamentos = fundamentacao.ler_julgamentos(a.julgamentos) if a.julgamentos else None
        metricas["fundamentacao"], planilhas["fundamentacao"] = fundamentacao.avaliar(
            noticias, analises, julgamentos)
    except (ErroDeFormato, OSError) as erro:
        p.exit(1, f"erro: {erro}\n")

    metricas["arquivos"] = {"analises": str(a.analises), "referencias": str(a.referencias) if a.referencias else None,
                            "noticias": str(a.noticias)}
    pasta = nova_pasta(a.saida, f"{a.analises.stem}_avaliada")
    salvar(pasta, metricas, **planilhas)
    print(resumo(metricas))
    print(f"salvo em {pasta}")


if __name__ == "__main__":
    main()
