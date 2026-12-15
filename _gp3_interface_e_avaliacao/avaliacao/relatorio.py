"""Escreve o relatório de avaliação do LLM, em Markdown.

Na raiz do repositório:

    python -m _gp3_interface_e_avaliacao.avaliacao.relatorio \
        --analises dados/gp3/analises/v1.json dados/gp3/analises/v2.json \
        --nomes v1 v2 --referencias referencias.csv

A primeira rodada é a avaliada em detalhe e a base da comparação; as outras
são opcionais. Salva relatorio.md e as planilhas em dados/gp3/relatorio/. Os
julgamentos feitos na interface são usados sem precisar indicar o arquivo.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from math import sqrt
from pathlib import Path

from .. import contrato as c
from ..integracao import ErroDeFormato, Noticia, Referencia, grupo1, referencias
from . import classificacao, extracao, fundamentacao
from . import comparar as comparacao
from .avaliar import (NOTICIAS_PADRAO, RAIZ, avaliar_com_referencias, nova_pasta, rotulos_modelo,
                      salvar)
from .comparar import Rodada, aplicar_julgamentos, linhas_da_tabela, montar_rodadas

SAIDA_PADRAO = RAIZ / "dados/gp3/relatorio"
JULGAMENTOS_DA_INTERFACE = RAIZ / "dados/gp3/julgamentos"
EXEMPLOS = 10         # por tipo de erro; a lista completa vai nas planilhas
AMOSTRA_PEQUENA = 30  # abaixo disso, o relatório avisa

CLASSES = {**c.ROTULOS_CLASSE, classificacao.SEM_RESPOSTA: "Sem resposta válida"}
CAMPOS = {"doenca_agravo": "Doença ou agravo", "localidade": "Local", "categorias": "Categorias",
          "data_evento": "Data do evento", "evento": "Evento"}
# (tipo, título, explicação), do mais grave para o menos grave
ERROS = (
    ("falso_negativo", "Falsos negativos", "Relevantes que o modelo descartou. É o erro mais grave: "
     "ninguém ficaria sabendo da notícia."),
    ("sem_resposta_valida", "Sem resposta válida", "O modelo não respondeu ou saiu do formato."),
    ("relevante_para_revisao", "Relevantes dadas como inconclusivas",
     "Ainda chegam a uma pessoa, que pode corrigir."),
    ("falso_positivo", "Falsos positivos", "Alarmes falsos: dão trabalho, mas não escondem nada."),
    ("outra_troca", "Outras trocas", "Entre não relevante e inconclusiva."),
)


@dataclass
class Dados:
    """Tudo o que o relatório conta. `metricas` e `planilhas` são da rodada principal."""

    noticias: list[Noticia]
    rodadas: list[Rodada]
    refs: list[Referencia] | None
    metricas: dict
    planilhas: dict[str, list[dict]]
    comparacao: dict | None = None
    por_categoria: dict = field(default_factory=dict)
    arquivos: dict[str, str] = field(default_factory=dict)

    @property
    def principal(self) -> Rodada:
        return self.rodadas[0]

    @property
    def simulada(self) -> bool:
        return any((a.modelo or "").startswith("mock") for r in self.rodadas for a in r.analises)


def calcular(noticias, rodadas, refs=None, arquivos=None) -> Dados:
    r = rodadas[0]
    metricas, planilhas = {"modelos": rotulos_modelo(r.analises)}, {}
    if refs:
        m, planilhas = avaliar_com_referencias(noticias, r.analises, refs, r.julgamentos_eventos)
        metricas.update(m)
    metricas["fundamentacao"], planilhas["fundamentacao"] = fundamentacao.avaliar(
        noticias, r.analises, r.julgamentos)
    d = Dados(noticias, rodadas, refs, metricas, planilhas, arquivos=arquivos or {})
    if len(rodadas) > 1:
        d.comparacao = comparacao.comparar(noticias, rodadas, refs)
        d.por_categoria = d.comparacao["por_categoria"]
    elif refs:
        por_id = {a.id_noticia: a for a in r.analises}
        d.por_categoria = comparacao.por_categoria(noticias, {r.nome: por_id}, refs)
    return d


# --- Texto do relatório ----------------------------------------------------

def montar(d: Dados, quando: datetime | None = None) -> str:
    quando = quando or datetime.now()
    partes = [
        "# Relatório de avaliação do LLM",
        f"Gerado em {quando:%d/%m/%Y às %H:%M} pelo módulo de avaliação do Grupo 3.",
    ]
    if d.simulada:
        partes.append("> **Estes números não valem como resultado.** Há análises do mock, que simula "
                      "o LLM com palavras-chave. Este documento serve só para mostrar o formato do relatório.")
    partes += [*_resumo(d), *_dados(d), *_q1(d), *_q2(d), *_q3(d), *_q4(d), *_limitacoes(d),
               *_conclusoes(d)]
    return "\n\n".join(partes) + "\n"


def _resumo(d: Dados) -> list[str]:
    return ["## Resumo", _tabela(("Pergunta", "Resposta"), [
        ("**Q1.** O LLM identifica as notícias relevantes?", _resposta_q1(d)),
        ("**Q2.** Extrai as informações certas?", _resposta_q2(d)),
        ("**Q3.** O que ele diz está na notícia?", _resposta_q3(d)),
        ("**Q4.** O desempenho muda com o modelo, o prompt e o tipo de notícia?", _resposta_q4(d)),
    ])]


def _resposta_q1(d: Dados) -> str:
    cl = d.metricas.get("classificacao")
    if not cl:
        return "Não medida: falta o gabarito com a classe certa."
    m, total = cl["matriz"], cl["por_classe"][c.RELEVANTE]["na_referencia"]
    alarmes = _alarmes(cl)
    achou = (f"Encontrou {m[c.RELEVANTE][c.RELEVANTE]} das {total} notícias relevantes" if total
             else "O gabarito não tem notícia relevante")
    return f"{achou}, com {_n(alarmes, 'alarme falso', 'alarmes falsos')}."


def _resposta_q2(d: Dados) -> str:
    campos = d.metricas.get("extracao", {}).get("campos", {})
    medidos = [f"{CAMPOS[k].lower()} {_pct(v)}" for k in CAMPOS
               if (v := _acerto(k, campos.get(k))) is not None]
    if not medidos:
        return "Não medida: o gabarito não traz as informações do evento."
    faltam = [CAMPOS[k].lower() for k in CAMPOS if _acerto(k, campos.get(k)) is None]
    return ("Acerto por campo: " + ", ".join(medidos) + "."
            + (f" Sem medida: {', '.join(faltam)}." if faltam else ""))


def _resposta_q3(d: Dados) -> str:
    f = d.metricas["fundamentacao"]
    ev, j = f["evidencias"], f["justificativas"]
    if ev["total"]:
        texto = f"{ev['literal']} de {_n(ev['total'], 'trecho citado é cópia exata', 'trechos citados são cópia exata')}"
        texto += (f"; {_n(ev['nao_encontrada'], 'não foi encontrado', 'não foram encontrados')} na notícia."
                  if ev["nao_encontrada"] else ", e nenhum foi inventado.")
    else:
        texto = "O modelo não citou nenhum trecho."
    return texto + (f" Das {j['julgadas']} justificativas julgadas, {j['sustentada']} se sustentam no texto."
                    if j["julgadas"] else " As justificativas ainda não foram julgadas.")


def _resposta_q4(d: Dados) -> str:
    if not d.comparacao:
        return "Não medida entre modelos ou prompts: há uma rodada só."
    r = d.comparacao
    texto = (f"As rodadas discordam em {len(r['diferencas'])} das "
             f"{r['noticias_comparadas']} notícias.")
    for nome, x in r["contra_a_base"].items():
        texto += (f" {_md(nome)} passou a acertar {x['passou_a_acertar']} e a errar "
                  f"{x['passou_a_errar']}, de {x['noticias']} com gabarito.")
    return texto


def _dados(d: Dados) -> list[str]:
    linhas = [("Rodada avaliada", _md(d.principal.nome))]
    linhas += [("Comparada com", _md(r.nome)) for r in d.rodadas[1:]]
    linhas.append(("Notícias analisadas", str(len(d.principal.analises))))
    cob = d.metricas.get("cobertura")
    if cob:
        fora = [t for n, t in ((cob["sem_noticia"], f"{cob['sem_noticia']} sem notícia coletada"),
                               (cob["sem_analise"], f"{cob['sem_analise']} sem análise"),
                               (cob.get("sem_texto"), f"{cob.get('sem_texto')} sem texto extraído")) if n]
        linhas.append(("Com gabarito", f"{cob['avaliadas']}, de {cob['referencias']} do arquivo"
                       + (f" (ficaram de fora {' e '.join(fora)})" if fora else "")))
    else:
        linhas.append(("Com gabarito", "Nenhuma"))
    fora = d.metricas["fundamentacao"]["nao_avaliadas"]
    if fora:
        nomes = {"sem_noticia": "sem notícia", "sem_texto": "sem texto", "sem_resposta": "sem resposta"}
        linhas.append(("Fora da Q3", ", ".join(f"{n} {nomes[k]}" for k, n in fora.items())))
    linhas += [(nome, f"`{valor}`") for nome, valor in d.arquivos.items()]
    return ["## O que foi avaliado", _tabela(("", ""), linhas)]


def _q1(d: Dados) -> list[str]:
    partes = ["## Q1. O LLM identifica as notícias relevantes?"]
    cl = d.metricas.get("classificacao")
    if not cl:
        return [*partes, "Não medida. É preciso um gabarito com a classe certa de cada notícia "
                "(opção `--referencias`)."]
    m = cl["matriz"]
    rel = cl["por_classe"][c.RELEVANTE]
    vp = m[c.RELEVANTE][c.RELEVANTE]
    ditas = sum(m[k][c.RELEVANTE] for k in c.CLASSES)
    triagem = vp + m[c.RELEVANTE][c.INCONCLUSIVA]
    certas = sum(m[k][k] for k in c.CLASSES)
    partes += [
        _resposta_q1(d),
        _tabela(("Medida", "Valor", "Conta", "Margem (95%)"), [
            ("Recall das relevantes: das relevantes, quantas achou", *_proporcao(vp, rel["na_referencia"])),
            ("Precisão das relevantes: das que apontou, quantas eram", *_proporcao(vp, ditas)),
            ("Recall de triagem: relevantes que chegariam a uma pessoa", *_proporcao(triagem, rel["na_referencia"])),
            ("Acurácia: classes certas", *_proporcao(certas, cl["total"])),
            ("F1 macro: média do F1 das classes", _pct(cl["f1_macro"]), "–", "–"),
        ]),
        "A margem diz onde o valor real deve estar, dado o tamanho da amostra. "
        "Margens largas indicam poucas notícias.",
        "### Por classe",
        _tabela(("Classe", "Precisão", "Recall", "F1", "No gabarito"), [
            (CLASSES[k], _pct(x["precisao"]), _pct(x["recall"]), _pct(x["f1"]), str(x["na_referencia"]))
            for k, x in cl["por_classe"].items()]),
        "### Acertos e erros",
        "Cada linha é a resposta certa; cada coluna, o que o modelo disse. Em negrito, os acertos.",
        _tabela(("Resposta certa", *CLASSES.values()), [
            (CLASSES[ref], *(f"**{m[ref][p]}**" if ref == p else str(m[ref][p]) for p in CLASSES))
            for ref in c.CLASSES]),
    ]
    erros = d.planilhas.get("erros", [])
    partes.append("### Análise dos erros")
    if not erros:
        return [*partes, "Nenhum erro de classe."]
    analises = {a.id_noticia: a for a in d.principal.analises}
    for tipo, titulo, explicacao in ERROS:
        lista = [e for e in erros if e["erro"] == tipo]
        if lista:
            partes += [f"#### {titulo} ({len(lista)})", explicacao,
                       _exemplos([_erro_de_classe(e, analises[e["id_noticia"]]) for e in lista], "erros.csv")]
    return partes


def _erro_de_classe(e: dict, analise) -> str:
    linhas = [_titulo(e), f"Certo: {CLASSES[e['referencia']]}. Modelo: {CLASSES[e['llm'] or classificacao.SEM_RESPOSTA]}."]
    if e["justificativa_llm"]:
        linhas.append(f"Justificativa do modelo: {_md(e['justificativa_llm'])}")
    if analise.evidencias:
        linhas.append(f"Trecho citado: “{_md(analise.evidencias[0])}”")
    if e["problemas"]:
        linhas.append(f"Problema de formato: {_md(e['problemas'])}")
    return _item(linhas)


def _q2(d: Dados) -> list[str]:
    partes = ["## Q2. Extrai as informações certas?"]
    ex = d.metricas.get("extracao")
    if not ex:
        return [*partes, "Não medida. É preciso um gabarito com doença, local, data ou evento de cada notícia."]
    linhas = []
    for k, rotulo in CAMPOS.items():
        x = ex["campos"].get(k)
        if x is None:
            linhas.append((rotulo, "0", "Sem gabarito", "–", "–"))
        elif k == extracao.CAMPO_EVENTO:
            a_julgar = f" ({x['a_julgar']} por julgar)" if x["a_julgar"] else ""
            linhas.append((rotulo, f"{x['anotadas']}{a_julgar}", _pct(x["taxa_correta"]), "–", "–"))
        else:
            linhas.append((rotulo, str(x["anotadas"]), _pct(x["acuracia"]),
                           str(x["faltaram"]), str(x["sobraram"])))
    partes += [_tabela(("Campo", "Notícias", "Acerto", "Valores que faltaram", "Valores a mais"), linhas),
               "**Acerto:** notícias em que o campo inteiro está certo."]
    if ex["sem_texto"]:
        partes.append(f"Ficaram fora {_n(ex['sem_texto'], 'notícia sem texto coletado', 'notícias sem texto coletado')}.")
    errados = [x for x in d.planilhas["extracao"] if extracao.INCORRETO in (x["resultado"], x["julgamento"])]
    if errados:
        partes.append("### Análise dos erros")
    for k, rotulo in CAMPOS.items():
        lista = [x for x in errados if x["campo"] == k]
        if not lista:
            continue
        partes.append(f"#### {rotulo} ({_n(len(lista), 'notícia', 'notícias')})")
        comuns = [f"{nome}: " + ", ".join(f"{_valores(v)} ({n})" for v, n in freq)
                  for nome, coluna in (("Mais esquecidos", "faltou"), ("Mais acrescentados", "sobrou"))
                  if (freq := _repetidos(lista, coluna))]
        if comuns:
            partes.append("\n".join(f"- {x}" for x in comuns))
        partes.append(_exemplos([_item([_titulo(x), f"Certo: {_valores(x['referencia'])}. Modelo: {_valores(x['llm'])}."])
                                 for x in lista], "extracao.csv"))
    return partes


def _valores(celula: str) -> str:
    """Célula da extracao.csv como texto: "desastre | epizootia" -> "Desastres, Epizootias"."""
    nomes = {**c.ROTULOS_CATEGORIA, "NENHUM": "nada", "SEM RESPOSTA": "sem resposta"}
    return ", ".join(_md(nomes.get(v, v)) for v in celula.split(" | "))


def _repetidos(linhas: list[dict], coluna: str) -> list[tuple[str, int]]:
    conta = Counter(v for x in linhas for v in x[coluna].split(" | ") if v)
    return [(v, n) for v, n in conta.most_common(5) if n > 1]


def _q3(d: Dados) -> list[str]:
    f = d.metricas["fundamentacao"]
    ev, val, j = f["evidencias"], f["valores_extraidos"], f["justificativas"]
    partes = ["## Q3. O que ele diz está na notícia?", _resposta_q3(d)]
    if ev["total"]:
        nomes = {fundamentacao.LITERAL: "Cópia exata do texto", fundamentacao.NO_TITULO: "Cópia exata do título",
                 fundamentacao.APROXIMADA: "Parecido com o texto, mas não idêntico",
                 fundamentacao.NAO_ENCONTRADA: "Não encontrado: provável invenção"}
        partes += ["### Trechos citados", _tabela(("Situação", "Trechos", "Parte"), [
            (nomes[s], str(ev[s]), _pct(ev[s] / ev["total"])) for s in fundamentacao.SITUACOES])]
    devidas = ev["noticias_sem_evidencia_que_deveriam_ter"]
    if devidas:
        partes.append(f"Em {_n(devidas, 'notícia relevante ou inconclusiva', 'notícias relevantes ou inconclusivas')}, "
                      "o modelo não citou nenhum trecho.")
    por_situacao = _evidencias_com_problema(d)
    for s, titulo in ((fundamentacao.NAO_ENCONTRADA, "Trechos não encontrados"),
                      (fundamentacao.APROXIMADA, "Trechos alterados")):
        if por_situacao[s]:
            partes += [f"#### {titulo} ({len(por_situacao[s])})",
                       _exemplos(por_situacao[s], "fundamentacao.csv")]

    partes.append("### Doença, local e data")
    fora = [x for x in d.planilhas["fundamentacao"] if x["fora_do_texto"]]
    if not val["total"]:
        partes.append("O modelo não extraiu nenhum valor.")
    elif not fora:
        partes.append(f"Todos os {val['total']} valores extraídos aparecem na notícia.")
    else:
        partes += [f"{val['fora_do_texto']} de {val['total']} valores não aparecem na notícia. É um alerta, e "
                   "não um erro certo: o modelo pode ter escrito o mesmo valor de outro jeito.",
                   _exemplos([_item([_titulo(x), *(_md(_com_rotulo(v)) for v in x["fora_do_texto"].split("\n"))])
                              for x in fora], "fundamentacao.csv")]

    partes.append("### Justificativas")
    if not j["julgadas"]:
        return [*partes, f"Nenhuma das {j['total']} foi julgada ainda. O julgamento é feito por uma pessoa, "
                "na tela de detalhe da interface."]
    partes.append(_tabela(("Classe dada pelo modelo", "Julgadas", "Sustentadas", "Em parte", "Não sustentadas"),
                          [(nome, f"{x['julgadas']} de {x['total']}", str(x["sustentada"]), str(x["parcial"]),
                            str(x["nao_sustentada"]))
                           for nome, x in [*((CLASSES[k], j["por_classe"][k]) for k in c.CLASSES), ("**Total**", j)]]))
    for valor, titulo in (("nao_sustentada", "Não sustentadas"), ("parcial", "Sustentadas em parte")):
        lista = [x for x in d.planilhas["fundamentacao"] if x["julgamento"] == valor]
        if lista:
            partes += [f"#### {titulo} ({len(lista)})", _exemplos(
                [_item([_titulo(x), f"Justificativa: {_md(x['justificativa'])}",
                        *([f"Comentário: {_md(x['comentario'])}"] if x["comentario"] else [])])
                 for x in lista], "fundamentacao.csv")]
    return partes


def _evidencias_com_problema(d: Dados) -> dict[str, list[str]]:
    saida = {s: [] for s in fundamentacao.SITUACOES}
    avaliadas = {x["id_noticia"]: x for x in d.planilhas["fundamentacao"]}
    noticias = {n.id: n for n in d.noticias}
    for a in d.principal.analises:
        if a.id_noticia in avaliadas:
            for e in a.evidencias:
                s = fundamentacao.conferir_evidencia(e, noticias[a.id_noticia])
                saida[s].append(_item([_titulo(avaliadas[a.id_noticia]), f"O modelo citou: “{_md(e)}”"]))
    return saida


def _com_rotulo(valor: str) -> str:
    campo, _, resto = valor.partition(": ")
    return f"{CAMPOS.get(campo, campo)}: {resto}"


def _q4(d: Dados) -> list[str]:
    partes = ["## Q4. O desempenho muda com o modelo, o prompt e o tipo de notícia?"]
    nomes = [r.nome for r in d.rodadas]
    if d.comparacao:
        r = d.comparacao
        linhas = []
        for nome, valores, formato, melhor in linhas_da_tabela(r):
            presentes = [v for v in valores if v is not None]
            alvo = melhor(presentes) if melhor and len(set(presentes)) > 1 else None
            celulas = ((formato(v).replace(".", ","), v is not None and v == alvo) for v in valores)
            linhas.append((nome, *(f"**{t}**" if destaque else t for t, destaque in celulas)))
        partes += ["### Entre rodadas",
                   f"As mesmas {r['noticias_comparadas']} notícias, em todas as rodadas. Em negrito, o melhor valor.",
                   _tabela(("Medida", *map(_md, nomes)), linhas)]
        if r["contra_a_base"]:
            partes.append(_tabela(("Em relação à primeira", "Passou a acertar", "Passou a errar", "Com gabarito"), [
                (_md(n), str(x["passou_a_acertar"]), str(x["passou_a_errar"]), str(x["noticias"]))
                for n, x in r["contra_a_base"].items()]))
        if r["diferencas"]:
            partes += [f"#### Onde discordam ({len(r['diferencas'])})", _exemplos([_item([
                _titulo(x), "; ".join(f"{_md(n)}: {CLASSES.get(k, 'Sem resposta válida')}" for n, k in x["classes"].items())
                + (f". Certo: {CLASSES[x['referencia']]}" if x["referencia"] else "") + "."])
                for x in r["diferencas"]], "comparacao/diferencas.csv")]
    else:
        partes.append("Para comparar modelos ou prompts, é preciso indicar mais de uma rodada em `--analises`.")
    partes.append("### Por tipo de notícia")
    if not d.por_categoria:
        return [*partes, "Não medido: falta o gabarito."]
    outros = {"nenhuma": "Nenhuma categoria", "categoria não anotada": "Categoria não anotada"}
    return [*partes, "Classes certas, pela categoria do gabarito. Uma notícia pode ter mais de uma categoria.",
            _tabela(("Categoria", "Notícias", *map(_md, nomes)), [
                (c.ROTULOS_CATEGORIA.get(k) or outros.get(k, k), str(x["noticias"]),
                 *(_pct(x["acuracia"][n]) for n in nomes)) for k, x in d.por_categoria.items()])]


def _limitacoes(d: Dados) -> list[str]:
    cl, j = d.metricas.get("classificacao"), d.metricas["fundamentacao"]["justificativas"]
    itens = []
    if d.simulada:
        itens.append("Há análises do mock: os números não medem nenhum LLM.")
    if not cl:
        itens.append("Não há gabarito de classe: a Q1 não foi medida.")
    else:
        if cl["total"] < AMOSTRA_PEQUENA:
            pontos = f"{100 / cl['total']:.1f}".replace(".", ",")
            itens.append(f"O gabarito tem {_n(cl['total'], 'notícia', 'notícias')}: cada acerto ou erro muda a "
                         f"acurácia em {pontos} pontos percentuais.")
        ausentes = [CLASSES[k].lower() for k, x in cl["por_classe"].items() if not x["na_referencia"]]
        if ausentes:
            itens.append(f"O gabarito não tem exemplo de: {', '.join(ausentes)}.")
    campos = d.metricas.get("extracao", {}).get("campos", {})
    faltam = [CAMPOS[k].lower() for k in CAMPOS if k not in campos]
    if faltam:
        itens.append(f"O gabarito não traz: {', '.join(faltam)}.")
    if j["julgadas"] < j["total"]:
        itens.append(f"Foram julgadas {j['julgadas']} das {j['total']} justificativas.")
    itens.append("Um trecho copiado certo não garante que ele sustente a conclusão.")
    itens.append("O resultado vale para as notícias avaliadas, e pode mudar com outros portais ou períodos.")
    return ["## Limitações", "\n".join(f"- {x}" for x in itens)]


def _conclusoes(d: Dados) -> list[str]:
    return ["## Conclusões", "*A escrever pelo grupo. O programa não escreve esta parte, porque ela depende de "
            "ler os erros acima. Sugestões:*",
            "- Os erros têm algo em comum, como um tema, um tipo de texto ou uma regra dos critérios?\n"
            "- Os falsos negativos são aceitáveis para uma ferramenta de triagem?\n"
            "- Algum erro parece ser do gabarito, e não do modelo?\n"
            "- A abordagem é viável para apoiar a triagem de notícias?"]


# --- Auxiliares ------------------------------------------------------------

def _md(texto: str) -> str:
    """Texto de fora (notícia, LLM) em uma linha e sem efeito no Markdown."""
    texto = re.sub(r"\s+", " ", str(texto)).strip()
    return re.sub(r"([\\`*_\[\]<>|#~])", r"\\\1", texto)


def _titulo(x: dict) -> str:
    titulo, link = _md(x["titulo"]) or "(sem título)", x.get("link") or ""
    if re.fullmatch(r"https?://[^\s<>()]+", link):
        return f"**[{titulo}]({link})**"
    return f"**{titulo}**"


def _item(linhas: list[str]) -> str:
    """Um item de lista com várias linhas."""
    return "- " + "\\\n  ".join(linhas)


def _exemplos(itens: list[str], planilha: str) -> str:
    texto = "\n".join(itens[:EXEMPLOS])
    if len(itens) > EXEMPLOS:
        texto += f"\n\nMostrando {EXEMPLOS} de {len(itens)}. A lista completa está em `{planilha}`."
    return texto


def _tabela(colunas, linhas) -> str:
    # Nas células, o "|" que faz parte do texto já vem escapado por _md.
    return "\n".join("| " + " | ".join(x) + " |" for x in
                     (colunas, ["---"] * len(colunas), *linhas))


def _proporcao(certos: int, total: int) -> tuple[str, str, str]:
    """(valor, conta, margem) de uma proporção."""
    if not total:
        return "–", "–", "–"
    baixo, alto = intervalo(certos, total)
    return _pct(certos / total), f"{certos} de {total}", f"{baixo:.0%} a {alto:.0%}"


def intervalo(certos: int, total: int) -> tuple[float, float]:
    """Intervalo de confiança de 95% (Wilson), que funciona com amostras pequenas."""
    z = 1.96
    p = certos / total
    centro = (p + z * z / (2 * total)) / (1 + z * z / total)
    raio = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centro - raio), min(1.0, centro + raio)


def _acerto(campo: str, metricas: dict | None) -> float | None:
    return (metricas or {}).get("taxa_correta" if campo == extracao.CAMPO_EVENTO else "acuracia")


def _alarmes(cl: dict) -> int:
    return sum(cl["matriz"][k][c.RELEVANTE] for k in c.CLASSES if k != c.RELEVANTE)


def _n(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _pct(v) -> str:
    return "–" if v is None else f"{v:.1%}".replace(".", ",")


# --- Linha de comando ------------------------------------------------------

def usar_julgamentos_da_interface(rodadas: list[Rodada], arquivos: list[Path], pasta: Path) -> list[Path]:
    """Põe em cada rodada o que foi julgado na interface. Devolve os arquivos usados."""
    usados = []
    for r, arq in zip(rodadas, arquivos):
        caminho = pasta / f"{arq.stem}.csv"
        if not caminho.exists():
            continue
        atuais = {a.id_noticia: a.justificativa or "" for a in r.analises}
        # Se a rodada mudou depois do julgamento, ele não vale mais
        validos = {k: v for k, v in fundamentacao.ler_julgamentos(caminho).items()
                   if atuais.get(k) == v["justificativa"]}
        if validos:
            r.julgamentos.update(validos)
            usados.append(caminho)
    return usados


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--analises", type=Path, nargs="+", required=True,
                   help="JSONs salvos pelo executar.py; o primeiro é avaliado em detalhe")
    p.add_argument("--nomes", nargs="+", help="um nome por rodada (padrão: modelo / prompt)")
    p.add_argument("--referencias", type=Path)
    p.add_argument("--formato-referencias", choices=sorted(referencias.LEITORES))
    p.add_argument("--julgamentos", type=Path, nargs="+", default=[],
                   help="planilhas de justificativas julgadas (padrão: o que foi julgado na interface)")
    p.add_argument("--julgamentos-eventos", type=Path, nargs="+", default=[],
                   help="extracao.csv com os eventos julgados")
    p.add_argument("--noticias", type=Path, default=NOTICIAS_PADRAO)
    p.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    a = p.parse_args(argv)
    if a.julgamentos_eventos and not a.referencias:
        p.error("--julgamentos-eventos precisa de --referencias")

    try:
        noticias = grupo1.carregar(a.noticias)
        rodadas = montar_rodadas(a.analises, a.nomes)
        refs = referencias.carregar(a.referencias, a.formato_referencias) if a.referencias else None
        usados = list(a.julgamentos)
        if not usados:
            usados = usar_julgamentos_da_interface(rodadas, a.analises, JULGAMENTOS_DA_INTERFACE)
        aplicar_julgamentos(rodadas, noticias, refs, a.julgamentos, a.julgamentos_eventos)
        arquivos = {"Arquivo das análises": a.analises[0].name, "Arquivo das notícias": a.noticias.name}
        if a.referencias:
            arquivos["Arquivo do gabarito"] = a.referencias.name
        d = calcular(noticias, rodadas, refs, arquivos)
    except (ErroDeFormato, OSError) as erro:
        p.exit(1, f"erro: {erro}\n")

    pasta = nova_pasta(a.saida, f"relatorio_{a.analises[0].stem}")
    salvar(pasta, d.metricas, **d.planilhas)
    if d.comparacao:
        comparacao.salvar(pasta / "comparacao", d.comparacao)
    (pasta / "relatorio.md").write_text(montar(d), encoding="utf-8")
    if usados:
        print(f"julgamentos usados: {', '.join(map(str, usados))}")
    print(f"salvo em {pasta / 'relatorio.md'}")


if __name__ == "__main__":
    main()
