"""Q2: o LLM extrai corretamente as informações do evento?

Compara cada campo com a referência. Só entram as notícias em que uma pessoa
anotou aquele campo: None na referência é "não anotado"; () é "a notícia não
traz essa informação", e aí o certo é o LLM não preencher nada.

Doença, local e categoria são conjuntos, comparados valor a valor. Data tem
uma resposta só; vários valores na referência são alternativas aceitas. O
evento é texto livre e, quando os dois lados têm resposta, uma pessoa julga
na planilha extracao.csv.
"""

from __future__ import annotations

import re
from pathlib import Path

from .. import contrato as c
from ..integracao import Analise, ErroDeFormato
from ..integracao.leitura import ler_csv
from . import sinonimos
from .alinhamento import Par
from .texto import limpar, sem_acento, so_palavras

CAMPOS_CONJUNTO = ("doenca_agravo", "localidade", "categorias")
CAMPO_DATA = "data_evento"
CAMPO_EVENTO = "evento"
CAMPOS = (*CAMPOS_CONJUNTO, CAMPO_DATA, CAMPO_EVENTO)

CORRETO, INCORRETO, A_JULGAR = "correto", "incorreto", "a_julgar"
JULGAMENTOS = ("correto", "parcial", "incorreto")
COLUNAS = ("campo", "resultado", "id_noticia", "titulo", "link", "referencia", "llm",
           "faltou", "sobrou", "julgamento", "comentario")


# --- Comparação de valores -------------------------------------------------

def chave(campo: str, valor: str) -> str:
    """Forma padronizada de um valor: duas chaves iguais são a mesma resposta."""
    if campo == CAMPO_DATA:
        return _chave_data(valor)
    if campo == "localidade":
        valor = re.sub(r"^(?:municipio|cidade|estado) de ", "", sem_acento(limpar(valor)))
        # "Viçosa/MG" é "Viçosa". Só MG: "Viçosa (AL)" é outra cidade.
        valor = re.sub(r"(?:\s*[,/(-]\s*(?:mg|minas gerais)|(?<!\bde) mg)\)?$", "", valor)
    k = so_palavras(valor)
    return _SINONIMOS.get(campo, {}).get(k, k)


def _tabela(grupos) -> dict[str, str]:
    return {so_palavras(nome): so_palavras(g[0]) for g in grupos for nome in g}


_SINONIMOS = {"doenca_agravo": _tabela(sinonimos.DOENCAS), "localidade": _tabela(sinonimos.LOCAIS)}

_MESES = {m: i for i, m in enumerate(
    "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split(), 1)}
_IGNORADAS_NA_DATA = set("na no nas nos nesta neste nessa nesse desta deste em de do da dia feira".split())


def _chave_data(valor: str) -> str:
    """"nesta segunda-feira" -> "segunda"; "15/11" e "15 de novembro" -> "15 mes11"."""
    s = sem_acento(limpar(valor))
    s = re.sub(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", r"\3/\2/\1", s)
    s = re.sub(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b",
               lambda m: f"{m[1]} mes{int(m[2])} {m[3] or ''}", s)
    s = re.sub(r"(\d)[ºo°](?!\w)", r"\1", s)
    palavras = []
    for p in re.findall(r"\w+", s):
        if p in _MESES:
            p = f"mes{_MESES[p]}"
        elif p.isdigit():
            p = str(int(p))
        if p not in _IGNORADAS_NA_DATA:
            palavras.append(p)
    return " ".join(palavras)


def comparar(campo: str, referencia: tuple[str, ...], llm: tuple[str, ...]) -> tuple[list, list, list]:
    """Valores (certos, que faltaram, que sobraram)."""
    ref = {chave(campo, v): v for v in referencia}
    prev = {chave(campo, v): v for v in llm}
    if campo == CAMPO_DATA and ref.keys() & prev.keys():
        ref = {k: v for k, v in ref.items() if k in prev}  # acertou uma das alternativas
    elif campo == CAMPO_DATA and ref:
        ref = dict([next(iter(ref.items()))])  # errou: é um erro só, e não um por alternativa
    return ([v for k, v in prev.items() if k in ref],
            [v for k, v in ref.items() if k not in prev],
            [v for k, v in prev.items() if k not in ref])


# --- Rodada ----------------------------------------------------------------

def avaliar(pares: list[Par], julgamentos: dict[str, dict] | None = None) -> tuple[dict, list[dict]]:
    """Métricas por campo e as linhas da planilha extracao.csv.

    Notícia cujo texto não foi coletado fica fora: o LLM não teve o que ler.
    Resposta inválida do LLM conta como erro em todos os campos anotados.
    """
    julgamentos = dict(julgamentos or {})
    lidos = [p for p in pares if p.noticia.extraida and p.noticia.texto.strip()]
    campos, linhas = {}, []

    for campo in CAMPOS:
        anotados = [p for p in lidos if getattr(p.referencia, campo) is not None]
        novas = [_linha(campo, p, julgamentos) for p in anotados]
        linhas += novas
        if not novas:
            continue
        if campo == CAMPO_EVENTO:
            campos[campo] = _resumir_eventos(novas)
            continue
        vp = sum(len(x["_certos"]) for x in novas)
        fn = sum(len(x["_faltou"]) for x in novas)
        fp = sum(len(x["_sobrou"]) for x in novas)
        campos[campo] = {
            "anotadas": len(novas),
            # Acurácia: notícias em que o campo inteiro está certo
            "acuracia": sum(x["resultado"] == CORRETO for x in novas) / len(novas),
            "precisao": _razao(vp, vp + fp),
            "recall": _razao(vp, vp + fn),
            "f1": _razao(2 * vp, 2 * vp + fp + fn),
            "certos": vp, "faltaram": fn, "sobraram": fp,
        }
    if julgamentos:
        raise ErroDeFormato(f"a planilha de julgamento dos eventos é de outra rodada ou de outras "
                            f"referências: não há o que julgar em {sorted(julgamentos)}")

    ordem = {INCORRETO: 0, A_JULGAR: 1, CORRETO: 2}
    linhas.sort(key=lambda x: (CAMPOS.index(x["campo"]), ordem[x["resultado"]]))
    return ({"sem_texto": len(pares) - len(lidos), "campos": campos},
            [{k: x[k] for k in COLUNAS} for x in linhas])


def _linha(campo: str, par: Par, julgamentos: dict[str, dict]) -> dict:
    ref, llm = getattr(par.referencia, campo), _valores(par.analise, campo)
    linha = {"campo": campo, "id_noticia": par.noticia.id, "titulo": par.noticia.titulo,
             "link": par.noticia.link or "", "referencia": " | ".join(ref) or "NENHUM",
             "llm": " | ".join(llm) or "NENHUM", "faltou": "", "sobrou": "",
             "julgamento": "", "comentario": ""}
    if par.analise.sem_resposta:
        linha["llm"] = "SEM RESPOSTA"
    if campo == CAMPO_EVENTO:
        if ref and llm:
            linha["resultado"] = A_JULGAR
            julgada = julgamentos.pop(par.noticia.id, None)
            if julgada:
                if any(limpar(julgada[k]) != limpar(linha[k]) for k in ("referencia", "llm")):
                    raise ErroDeFormato(f"a planilha de julgamento dos eventos é de outra rodada: "
                                        f"o evento da notícia {par.noticia.id} não é o mesmo")
                linha.update(julgamento=julgada["julgamento"], comentario=julgada["comentario"])
        else:
            linha["resultado"] = INCORRETO if ref or llm or par.analise.sem_resposta else CORRETO
        return linha

    certos, faltou, sobrou = comparar(campo, ref, llm)
    errou = faltou or sobrou or par.analise.sem_resposta
    linha.update(resultado=INCORRETO if errou else CORRETO, faltou=" | ".join(faltou),
                 sobrou=" | ".join(sobrou), _certos=certos, _faltou=faltou, _sobrou=sobrou)
    return linha


def _valores(analise: Analise, campo: str) -> tuple[str, ...]:
    valor = getattr(analise, campo)
    return ((valor,) if valor else ()) if c.CAMPOS_LLM[campo] == "texto" else valor


def _resumir_eventos(linhas: list[dict]) -> dict:
    finais = [x["julgamento"] if x["resultado"] == A_JULGAR else x["resultado"] for x in linhas]
    decididas = [x for x in finais if x]
    return {"anotadas": len(linhas), "a_julgar": len(linhas) - len(decididas),
            **{j: decididas.count(j) for j in JULGAMENTOS},
            "taxa_correta": _razao(decididas.count(CORRETO), len(decididas))}


def ler_julgamentos(caminho: Path) -> dict[str, dict]:
    """Lê uma extracao.csv com a coluna julgamento preenchida nos eventos."""
    saida = {}
    for linha in ler_csv(caminho):
        faltam = {"campo", "id_noticia", "referencia", "llm", "julgamento"} - linha.keys()
        if faltam:
            raise ErroDeFormato(f"{caminho}: faltam as colunas {sorted(faltam)}")
        valor = c.padronizar(linha["julgamento"] or "")
        if not valor:
            continue
        if linha["campo"] != CAMPO_EVENTO:
            raise ErroDeFormato(f"{caminho}: só o campo evento é julgado à mão, e há julgamento "
                                f"em {linha['campo']!r}")
        if valor not in JULGAMENTOS:
            raise ErroDeFormato(f"{caminho}: julgamento {linha['julgamento']!r} "
                                f"não é um de {list(JULGAMENTOS)}")
        saida[linha["id_noticia"]] = {"referencia": linha["referencia"], "llm": linha["llm"],
                                      "julgamento": valor, "comentario": linha.get("comentario") or ""}
    return saida


def _razao(a, b):
    return a / b if b else None
