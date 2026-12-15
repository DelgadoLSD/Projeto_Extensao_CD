"""Q3: o que o LLM diz é sustentado pela notícia?

Três verificações, nenhuma precisa de referência:

1. Evidências: o trecho está mesmo no texto? (automática)
2. Doença, local e data: o valor aparece no texto? (automática)
3. Justificativa: julgada por uma pessoa, na planilha fundamentacao.csv.

As automáticas dizem se algo foi copiado do texto, não se a conclusão está
certa: um trecho literal pode não sustentar a classificação.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from .. import contrato as c
from ..integracao import Analise, ErroDeFormato, Noticia
from ..integracao.leitura import ler_csv
from .texto import limpar, sem_acento

# Situação de uma evidência
LITERAL = "literal"                # cópia exata do texto
NO_TITULO = "no_titulo"            # cópia exata, mas do título
APROXIMADA = "aproximada"          # parecida com um trecho: paráfrase ou cópia com erro
NAO_ENCONTRADA = "nao_encontrada"  # nada parecido: provável invenção
SITUACOES = (LITERAL, NO_TITULO, APROXIMADA, NAO_ENCONTRADA)

SEMELHANCA_MINIMA = 0.8  # para "aproximada"; 1 = mesmas palavras na mesma ordem
PALAVRAS_POR_PEDACO = 3  # mínimo em cada lado de um corte "..."

CAMPOS_VERIFICADOS = ("doenca_agravo", "localidade", "data_evento")
JULGAMENTOS = ("sustentada", "parcial", "nao_sustentada")
COLUNAS = ("classificacao", "id_noticia", "titulo", "link", "justificativa", "evidencias",
           "fora_do_texto", "texto", "julgamento", "comentario")


# --- Evidências ------------------------------------------------------------

def conferir_evidencia(trecho: str, noticia: Noticia) -> str:
    alvo, texto = limpar(trecho), limpar(noticia.texto)
    if not re.search(r"\w", alvo):
        return NAO_ENCONTRADA
    if _contem(alvo, texto):
        return LITERAL
    if _contem(alvo, limpar(noticia.titulo)):
        return NO_TITULO
    if _parecido(alvo, texto):
        return APROXIMADA
    return NAO_ENCONTRADA


def _contem(alvo: str, texto: str) -> bool:
    if alvo.strip(" \"'.,;:-") in texto:
        return True
    # Trecho com corte: "começo da frase [...] fim da frase", na ordem do texto
    pedacos = [p.strip(" \"'.,;:-") for p in re.split(r"[\[(]?\.{3,}[\])]?", alvo)]
    pedacos = [p for p in pedacos if p]
    if len(pedacos) < 2 or any(len(p.split()) < PALAVRAS_POR_PEDACO for p in pedacos):
        return False
    posicao = 0
    for p in pedacos:
        achou = texto.find(p, posicao)
        if achou < 0:
            return False
        posicao = achou + len(p)
    return True


def _parecido(alvo: str, texto: str) -> bool:
    """Há no texto um trecho do mesmo tamanho com quase as mesmas palavras?

    Os números têm que ser os mesmos: trocar "5 casos" por "50 casos" muda a
    informação, por mais parecido que o trecho seja.
    """
    a, t = re.findall(r"\w+", alvo), re.findall(r"\w+", texto)
    numeros = {p for p in a if p.isdigit()}
    for i in range(max(1, len(t) - len(a) + 1)):
        janela = t[i:i + len(a)]
        comuns = sum((Counter(a) & Counter(janela)).values())
        if 2 * comuns < SEMELHANCA_MINIMA * (len(a) + len(janela)):
            continue  # nem com a ordem certa chegaria ao mínimo
        if not numeros <= set(janela):
            continue
        if SequenceMatcher(None, a, janela, autojunk=False).ratio() >= SEMELHANCA_MINIMA:
            return True
    return False


# --- Doença, local e data --------------------------------------------------

def fora_do_texto(analise: Analise, noticia: Noticia) -> list[str]:
    """Valores extraídos que não aparecem na notícia, como "campo: valor"."""
    alvo = sem_acento(limpar(noticia.titulo + "\n" + noticia.texto))
    saida = []
    for campo in CAMPOS_VERIFICADOS:
        valor = getattr(analise, campo)
        for v in (valor,) if isinstance(valor, str) else valor or ():
            if not re.search(rf"(?<!\w){re.escape(sem_acento(limpar(v)))}(?!\w)", alvo):
                saida.append(f"{campo}: {v}")
    return saida


# --- Rodada ----------------------------------------------------------------

def avaliar(noticias: list[Noticia], analises: list[Analise],
            julgamentos: dict[str, dict] | None = None) -> tuple[dict, list[dict]]:
    """Métricas de fundamentação e as linhas da planilha de julgamento."""
    julgamentos = julgamentos or {}
    _conferir_rodada(julgamentos, analises)
    por_id = {n.id: n for n in noticias}
    situacoes, nao_avaliadas = Counter(), Counter()
    com_invencao, sem_evidencia, com_valor_fora, valores, valores_fora = 0, 0, 0, 0, 0
    linhas = []

    for a in analises:
        noticia = por_id.get(a.id_noticia)
        if noticia is None:
            nao_avaliadas["sem_noticia"] += 1
            continue
        if not noticia.extraida or not noticia.texto.strip():
            nao_avaliadas["sem_texto"] += 1
            continue
        if a.classificacao is None and not a.evidencias and not a.justificativa:
            nao_avaliadas["sem_resposta"] += 1
            continue

        conferidas = [(conferir_evidencia(e, noticia), e) for e in a.evidencias]
        situacoes.update(s for s, _ in conferidas)
        com_invencao += any(s == NAO_ENCONTRADA for s, _ in conferidas)
        # Para dizer "não relevante" não é preciso citar nada; para as outras, sim.
        sem_evidencia += a.classificacao in (c.RELEVANTE, c.INCONCLUSIVA) and not conferidas
        fora = fora_do_texto(a, noticia)
        valores += len(a.doenca_agravo) + len(a.localidade) + (a.data_evento is not None)
        valores_fora += len(fora)
        com_valor_fora += bool(fora)

        julgada = julgamentos.get(a.id_noticia, {})
        linhas.append({
            "classificacao": a.classificacao or "",
            "id_noticia": a.id_noticia,
            "titulo": noticia.titulo,
            "link": noticia.link or "",
            "justificativa": a.justificativa or "",
            "evidencias": "\n".join(f"[{s}] {e}" for s, e in conferidas),
            "fora_do_texto": "\n".join(fora),
            "texto": noticia.texto,
            "julgamento": julgada.get("julgamento", ""),
            "comentario": julgada.get("comentario", ""),
        })

    # Dentro de cada classe, ordem sorteada (e sempre a mesma): quem julgar só as
    # primeiras de cada classe terá uma amostra, e não as mais recentes do portal.
    ordem = {k: i for i, k in enumerate(c.CLASSES)}
    linhas.sort(key=lambda x: (ordem.get(x["classificacao"], len(ordem)),
                               hashlib.sha1(x["id_noticia"].encode()).hexdigest()))

    total = sum(situacoes.values())
    metricas = {
        "analises_avaliadas": len(linhas),
        "nao_avaliadas": dict(nao_avaliadas),
        "evidencias": {
            "total": total,
            **{s: situacoes[s] for s in SITUACOES},
            "taxa_literal": situacoes[LITERAL] / total if total else None,
            "taxa_nao_encontrada": situacoes[NAO_ENCONTRADA] / total if total else None,
            "noticias_com_evidencia_nao_encontrada": com_invencao,
            "noticias_sem_evidencia_que_deveriam_ter": sem_evidencia,
        },
        "valores_extraidos": {
            "total": valores,
            "fora_do_texto": valores_fora,
            "noticias_com_valor_fora_do_texto": com_valor_fora,
        },
        "justificativas": _resumir_julgamentos(linhas),
    }
    return metricas, linhas


# --- Julgamento humano -----------------------------------------------------

def ler_julgamentos(caminho: Path) -> dict[str, dict]:
    """Lê uma fundamentacao.csv preenchida: {id_noticia: linha}."""
    saida = {}
    for n, linha in enumerate(ler_csv(caminho), start=1):
        faltam = {"id_noticia", "justificativa", "julgamento"} - linha.keys()
        if faltam:
            raise ErroDeFormato(f"{caminho}: faltam as colunas {sorted(faltam)}")
        valor = sem_acento(c.padronizar(linha["julgamento"] or ""))
        if valor and valor not in JULGAMENTOS:
            raise ErroDeFormato(f"{caminho}, notícia {n}: julgamento {linha['julgamento']!r} "
                                f"não é um de {list(JULGAMENTOS)}")
        comentario = linha.get("comentario") or ""
        if not valor and not comentario:
            continue
        if linha["id_noticia"] in saida:
            raise ErroDeFormato(f"{caminho}: a notícia {linha['id_noticia']} aparece mais de uma vez")
        saida[linha["id_noticia"]] = {"justificativa": linha["justificativa"] or "",
                                      "julgamento": valor, "comentario": comentario}
    return saida


def _conferir_rodada(julgamentos: dict[str, dict], analises: list[Analise]) -> None:
    """O julgamento vale para uma justificativa: não pode ser usado em outra rodada."""
    atuais = {a.id_noticia: a.justificativa or "" for a in analises}
    for id_, j in julgamentos.items():
        if limpar(atuais.get(id_, "")) != limpar(j["justificativa"]):
            raise ErroDeFormato(f"a planilha de julgamentos é de outra rodada: a justificativa "
                                f"da notícia {id_} não é a mesma")


def _resumir_julgamentos(linhas: list[dict]) -> dict:
    def contar(grupo):
        julgadas = Counter(x["julgamento"] for x in grupo if x["julgamento"])
        n = sum(julgadas.values())
        return {"total": len(grupo), "julgadas": n, **{j: julgadas[j] for j in JULGAMENTOS},
                "taxa_sustentada": julgadas["sustentada"] / n if n else None}

    com_justificativa = [x for x in linhas if x["justificativa"]]
    return {
        **contar(com_justificativa),
        "sem_justificativa": len(linhas) - len(com_justificativa),
        "por_classe": {k: contar([x for x in com_justificativa if x["classificacao"] == k])
                       for k in c.CLASSES},
    }
