"""Q4: compara rodadas de modelos ou prompts diferentes.

Na raiz do repositório:

    python -m _gp3_interface_e_avaliacao.avaliacao.comparar \
        --analises rodada_v1.json rodada_v2.json --referencias referencias.csv

A primeira rodada é a base: as outras são comparadas com ela. Todas são
avaliadas aqui, com as mesmas referências e só nas notícias que todas
analisaram; senão a diferença poderia vir das notícias, e não do LLM.

Salva comparacao.csv, diferencas.csv (notícias em que as rodadas deram classes
diferentes) e comparacao.json em dados/gp3/comparacao/.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .. import contrato as c
from ..integracao import Analise, ErroDeFormato, Noticia, Referencia, grupo1, grupo2, referencias
from . import extracao, fundamentacao
from .alinhamento import alinhar
from .avaliar import (NOTICIAS_PADRAO, RAIZ, _pct, avaliar_com_referencias, gravar_csv, tem_texto,
                      nova_pasta, rotulos_modelo)

SAIDA_PADRAO = RAIZ / "dados/gp3/comparacao"


@dataclass
class Rodada:
    nome: str
    analises: list[Analise]
    julgamentos: dict[str, dict] = field(default_factory=dict)          # justificativas
    julgamentos_eventos: dict[str, dict] = field(default_factory=dict)


# --- Linhas da tabela ------------------------------------------------------

def _numero(v) -> str:
    return "-" if v is None else f"{v:g}"


def _segundos(v) -> str:
    return "-" if v is None else f"{v:.1f} s"


# (nome, caminho nas métricas, formato, o que é melhor: max, min ou None)
METRICAS = (
    ("Classificação: F1 macro", "classificacao.f1_macro", _pct, max),
    ("Classificação: acurácia", "classificacao.acuracia", _pct, max),
    ("Relevantes: precisão", f"classificacao.por_classe.{c.RELEVANTE}.precisao", _pct, max),
    ("Relevantes: recall", f"classificacao.por_classe.{c.RELEVANTE}.recall", _pct, max),
    ("Relevantes: F1", f"classificacao.por_classe.{c.RELEVANTE}.f1", _pct, max),
    ("Recall de triagem", "classificacao.recall_triagem", _pct, max),
    ("Extração: F1 doença", "extracao.campos.doenca_agravo.f1", _pct, max),
    ("Extração: F1 local", "extracao.campos.localidade.f1", _pct, max),
    ("Extração: F1 categorias", "extracao.campos.categorias.f1", _pct, max),
    ("Extração: F1 data", "extracao.campos.data_evento.f1", _pct, max),
    ("Extração: eventos corretos", "extracao.campos.evento.taxa_correta", _pct, max),
    ("Extração: eventos por julgar", "extracao.campos.evento.a_julgar", _numero, None),
    ("Evidências literais", "fundamentacao.evidencias.taxa_literal", _pct, max),
    ("Evidências não encontradas", "fundamentacao.evidencias.taxa_nao_encontrada", _pct, min),
    ("Análises sem evidência devida",
     "fundamentacao.evidencias.noticias_sem_evidencia_que_deveriam_ter", _numero, min),
    ("Justificativas sustentadas", "fundamentacao.justificativas.taxa_sustentada", _pct, max),
    ("Justificativas julgadas", "fundamentacao.justificativas.julgadas", _numero, None),
    ("Com problema de formato", "execucao.com_problema_de_formato", _numero, min),
    ("Sem classe válida", "execucao.sem_classe_valida", _numero, min),
    ("Erros de formato (JSON inválido)", "execucao.erros_de_formato", _numero, min),
    ("Erros de execução", "execucao.erros_de_execucao", _numero, min),
    ("Tempo por notícia (mediana)", "execucao.tempo_mediano_s", _segundos, min),
)


def _pegar(metricas: dict, caminho: str):
    for parte in caminho.split("."):
        metricas = metricas.get(parte) if isinstance(metricas, dict) else None
    return metricas


# --- Comparação ------------------------------------------------------------

def comparar(noticias: list[Noticia], rodadas: list[Rodada],
             refs: list[Referencia] | None = None) -> dict:
    if len(rodadas) < 2:
        raise ErroDeFormato("são necessárias pelo menos duas rodadas para comparar")
    por_rodada = []
    for r in rodadas:
        ids = [a.id_noticia for a in r.analises]
        if len(ids) != len(set(ids)):
            raise ErroDeFormato(f"rodada {r.nome}: há notícia com mais de uma análise")
        por_rodada.append(set(ids))
    comuns = set.intersection({n.id for n in noticias}, *por_rodada)
    if not comuns:
        raise ErroDeFormato("as rodadas não têm nenhuma notícia em comum")
    com_texto = {n.id for n in noticias if n.extraida and n.texto.strip()}

    saida = {
        "noticias_comparadas": len(comuns),
        "fora_da_comparacao": {r.nome: len(ids - comuns) for r, ids in zip(rodadas, por_rodada)},
        "rodadas": {}, "por_categoria": {}, "contra_a_base": {}, "diferencas": [],
    }
    comuns_por_rodada = {}
    for r in rodadas:
        analises = [a for a in r.analises if a.id_noticia in comuns]
        comuns_por_rodada[r.nome] = {a.id_noticia: a for a in analises}
        m = {"modelos": rotulos_modelo(analises)}
        if refs:
            eventos = {k: v for k, v in r.julgamentos_eventos.items() if k in comuns}
            m.update(avaliar_com_referencias(noticias, analises, refs, eventos)[0])
        julg = {k: v for k, v in r.julgamentos.items() if k in comuns}
        m["fundamentacao"], _ = fundamentacao.avaliar(noticias, analises, julg)
        m["execucao"] = _execucao(analises, com_texto)
        saida["rodadas"][r.nome] = m

    gabarito = _gabarito(noticias, comuns, refs or [])
    if gabarito:
        saida["por_categoria"] = _por_categoria(gabarito, comuns_por_rodada)
        saida["contra_a_base"] = _contra_a_base(gabarito, comuns_por_rodada)
    saida["diferencas"] = _diferencas(noticias, comuns, gabarito, comuns_por_rodada)
    return saida


def _execucao(analises: list[Analise], com_texto: set[str]) -> dict:
    # Notícia sem texto não vai ao modelo: o tempo dela (zero) enganaria a mediana.
    tempos = [a.tempo_inferencia_s for a in analises
              if a.id_noticia in com_texto and isinstance(a.tempo_inferencia_s, (int, float))]
    return {
        "com_problema_de_formato": sum(bool(a.problemas) for a in analises),
        "sem_classe_valida": sum(a.classificacao is None for a in analises),
        "erros_de_formato": sum(a.erro_formato is True for a in analises),
        "erros_de_execucao": sum(bool(a.erro_execucao) for a in analises),
        "tempo_mediano_s": statistics.median(tempos) if tempos else None,
    }


def _gabarito(noticias, comuns, refs) -> dict[str, Referencia]:
    """{id da notícia: referência}, só das comparadas que têm classe anotada."""
    al = alinhar(noticias, [Analise(i) for i in comuns], refs)
    return {p.noticia.id: p.referencia for p in al.pares
            if p.referencia.classificacao is not None and tem_texto(p.noticia)}


def _por_categoria(gabarito, por_rodada) -> dict:
    """Acurácia da classificação por tipo de notícia, segundo a referência."""
    grupos: dict[str, list[str]] = {}
    for id_, ref in gabarito.items():
        nomes = ("categoria não anotada",) if ref.categorias is None else ref.categorias or ("nenhuma",)
        for nome in nomes:
            grupos.setdefault(nome, []).append(id_)
    ordem = [*c.CATEGORIAS, "nenhuma", "categoria não anotada"]
    return {
        g: {"noticias": len(ids),
            "acuracia": {nome: sum(analises[i].classificacao == gabarito[i].classificacao
                                   for i in ids) / len(ids)
                         for nome, analises in por_rodada.items()}}
        for g, ids in sorted(grupos.items(), key=lambda x: ordem.index(x[0]))
    }


def por_categoria(noticias, por_rodada, refs) -> dict:
    """O mesmo, para quem tem as análises de cada rodada ({nome: {id: análise}}) e não a comparação."""
    comuns = set.intersection({n.id for n in noticias}, *(set(x) for x in por_rodada.values()))
    return _por_categoria(_gabarito(noticias, comuns, refs), por_rodada)


def _contra_a_base(gabarito, por_rodada) -> dict:
    """Notícias que cada rodada passou a acertar ou a errar em relação à primeira."""
    base, *outras = por_rodada
    saida = {}
    for nome in outras:
        conta = Counter()
        for id_, ref in gabarito.items():
            antes, depois = (por_rodada[r][id_].classificacao == ref.classificacao for r in (base, nome))
            conta["passou_a_acertar"] += depois and not antes
            conta["passou_a_errar"] += antes and not depois
        saida[nome] = {"noticias": len(gabarito), "passou_a_acertar": conta["passou_a_acertar"],
                       "passou_a_errar": conta["passou_a_errar"]}
    return saida


def _diferencas(noticias, comuns, gabarito, por_rodada) -> list[dict]:
    linhas = []
    for n in noticias:
        if n.id not in comuns:
            continue
        classes = {nome: a[n.id].classificacao or "sem resposta válida" for nome, a in por_rodada.items()}
        if len(set(classes.values())) > 1:
            ref = gabarito.get(n.id)
            linhas.append({"id_noticia": n.id, "titulo": n.titulo, "link": n.link or "",
                           "referencia": ref.classificacao if ref else "", "classes": classes})
    linhas.sort(key=lambda x: not x["referencia"])  # primeiro as que têm gabarito
    return linhas


# --- Saída -----------------------------------------------------------------

def linhas_da_tabela(resultado: dict) -> list[tuple[str, list, object, object]]:
    """(nome, valor em cada rodada, formato, melhor), sem as métricas que ninguém tem."""
    linhas = []
    for nome, caminho, formato, melhor in METRICAS:
        valores = [_pegar(m, caminho) for m in resultado["rodadas"].values()]
        if any(v is not None for v in valores):
            linhas.append((nome, valores, formato, melhor))
    return linhas


def resumo(resultado: dict) -> str:
    nomes = list(resultado["rodadas"])
    codigos = [f"R{i}" for i in range(1, len(nomes) + 1)]
    linhas = [f"{k} = {n}" + (" (base)" if i == 0 else "")
              for i, (k, n) in enumerate(zip(codigos, nomes))]
    linhas.append(f"notícias comparadas: {resultado['noticias_comparadas']}")
    for k, n in zip(codigos, nomes):
        if resultado["fora_da_comparacao"][n]:
            linhas.append(f"  {k}: {resultado['fora_da_comparacao'][n]} análises fora, por não "
                          "estarem em todas as rodadas")

    linhas += ["", f"{'':32}" + "".join(f"{k:>11}" for k in codigos)]
    for nome, valores, formato, melhor in linhas_da_tabela(resultado):
        presentes = [v for v in valores if v is not None]
        alvo = melhor(presentes) if melhor and len(set(presentes)) > 1 else None
        celulas = [formato(v) + ("*" if v is not None and v == alvo else " ") for v in valores]
        linhas.append(f"{nome:32}" + "".join(f"{x:>11}" for x in celulas))
    linhas.append("* melhor valor da linha")

    if resultado["por_categoria"]:
        linhas += ["", "ACURÁCIA POR TIPO DE NOTÍCIA"]
        for g, x in resultado["por_categoria"].items():
            linhas.append(f"{g} ({x['noticias']})".ljust(32)
                          + "".join(f"{_pct(x['acuracia'][n]) + ' ':>11}" for n in nomes))
    if resultado["contra_a_base"]:
        linhas.append("")
        for k, n in zip(codigos[1:], nomes[1:]):
            x = resultado["contra_a_base"][n]
            linhas.append(f"{k} contra {codigos[0]}, em {x['noticias']} notícias com gabarito: passou a "
                          f"acertar {x['passou_a_acertar']} e a errar {x['passou_a_errar']}")
    linhas.append(f"notícias com classes diferentes entre as rodadas: {len(resultado['diferencas'])}")
    if any(r.startswith("mock") for m in resultado["rodadas"].values() for r in m["modelos"]):
        linhas += ["", "ATENÇÃO: há análises do mock. Os números não medem nenhum LLM."]
    return "\n".join(linhas)


def salvar(pasta: Path, resultado: dict) -> None:
    pasta.mkdir(parents=True)
    (pasta / "comparacao.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    nomes = list(resultado["rodadas"])
    gravar_csv(pasta / "comparacao.csv", ["metrica", *nomes],
               [{"metrica": nome, **dict(zip(nomes, (formato(v) for v in valores)))}
                for nome, valores, formato, _ in linhas_da_tabela(resultado)])
    gravar_csv(pasta / "diferencas.csv", ["id_noticia", "titulo", "link", "referencia", *nomes],
               [{**{k: v for k, v in x.items() if k != "classes"}, **x["classes"]}
                for x in resultado["diferencas"]])


# --- Linha de comando ------------------------------------------------------

def montar_rodadas(arquivos: list[Path], nomes: list[str] | None = None) -> list[Rodada]:
    if nomes and (len(nomes) != len(arquivos) or len(set(nomes)) != len(nomes)):
        raise ErroDeFormato("--nomes precisa de um nome diferente para cada arquivo de --analises")
    rodadas = [Rodada("", grupo2.carregar(a)) for a in arquivos]
    padrao = [" + ".join(rotulos_modelo(r.analises)) for r in rodadas]
    for i, (r, arq) in enumerate(zip(rodadas, arquivos)):
        # Mesmo modelo e prompt em duas rodadas: o nome do arquivo as distingue
        r.nome = nomes[i] if nomes else padrao[i] + (f" [{arq.stem}]" if padrao.count(padrao[i]) > 1 else "")
    if len({r.nome for r in rodadas}) != len(rodadas):
        raise ErroDeFormato("há rodadas com o mesmo nome: usar --nomes")
    return rodadas


def aplicar_julgamentos(rodadas, noticias, refs, justificativas=(), eventos=()) -> None:
    """Associa cada planilha julgada às rodadas de que ela veio.

    Um julgamento vale para um texto: se duas rodadas deram exatamente as
    mesmas respostas, a planilha serve às duas.
    """
    def associar(caminho, ler, testar, atributo):
        lidos, serviu = ler(caminho), False
        for r in rodadas:
            try:
                testar(r, lidos)
            except ErroDeFormato:
                continue
            getattr(r, atributo).update(lidos)
            serviu = True
        if not serviu:
            raise ErroDeFormato(f"{caminho}: a planilha não corresponde a nenhuma das rodadas")

    for caminho in justificativas:
        associar(caminho, fundamentacao.ler_julgamentos,
                 lambda r, j: fundamentacao.avaliar(noticias, r.analises, j), "julgamentos")
    for caminho in eventos:
        associar(caminho, extracao.ler_julgamentos,
                 lambda r, j: extracao.avaliar(alinhar(noticias, r.analises, refs).pares, j),
                 "julgamentos_eventos")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--analises", type=Path, nargs="+", required=True,
                   help="JSONs salvos pelo executar.py; o primeiro é a base")
    p.add_argument("--nomes", nargs="+", help="um nome por rodada (padrão: modelo / prompt)")
    p.add_argument("--referencias", type=Path)
    p.add_argument("--formato-referencias", choices=sorted(referencias.LEITORES))
    p.add_argument("--julgamentos", type=Path, nargs="+", default=[],
                   help="fundamentacao.csv preenchidas, em qualquer ordem")
    p.add_argument("--julgamentos-eventos", type=Path, nargs="+", default=[],
                   help="extracao.csv preenchidas, em qualquer ordem")
    p.add_argument("--noticias", type=Path, default=NOTICIAS_PADRAO)
    p.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    a = p.parse_args(argv)
    if a.julgamentos_eventos and not a.referencias:
        p.error("--julgamentos-eventos precisa de --referencias")

    try:
        noticias = grupo1.carregar(a.noticias)
        rodadas = montar_rodadas(a.analises, a.nomes)
        refs = referencias.carregar(a.referencias, a.formato_referencias) if a.referencias else None
        aplicar_julgamentos(rodadas, noticias, refs, a.julgamentos, a.julgamentos_eventos)
        resultado = comparar(noticias, rodadas, refs)
    except (ErroDeFormato, OSError) as erro:
        p.exit(1, f"erro: {erro}\n")

    resultado["arquivos"] = {"analises": dict(zip((r.nome for r in rodadas), map(str, a.analises))),
                             "referencias": str(a.referencias) if a.referencias else None,
                             "noticias": str(a.noticias)}
    pasta = nova_pasta(a.saida, "comparacao")
    salvar(pasta, resultado)
    print(resumo(resultado))
    print(f"salvo em {pasta}")


if __name__ == "__main__":
    main()
