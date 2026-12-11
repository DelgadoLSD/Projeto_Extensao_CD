"""Q1: o LLM identifica as notícias relevantes?"""

from __future__ import annotations

from typing import Iterable

from .. import contrato as c

SEM_RESPOSTA = "sem_resposta_valida"


def avaliar(pares: Iterable[tuple[str, str | None]]) -> dict:
    """Métricas a partir de pares (classe de referência, classe do LLM).

    Classe None do LLM (resposta inválida) conta como erro. Métrica sem
    denominador vale None, e não zero.
    """
    pares = list(pares)
    matriz = {r: {p: 0 for p in (*c.CLASSES, SEM_RESPOSTA)} for r in c.CLASSES}
    for ref, prev in pares:
        matriz[ref][prev or SEM_RESPOSTA] += 1

    por_classe = {}
    for k in c.CLASSES:
        vp = matriz[k][k]
        total_ref = sum(matriz[k].values())
        total_prev = sum(matriz[r][k] for r in c.CLASSES)
        por_classe[k] = {
            "precisao": _razao(vp, total_prev),
            "recall": _razao(vp, total_ref),
            # 2vp / (2vp + fp + fn); sem a classe na referência, não se mede
            "f1": _razao(2 * vp, total_prev + total_ref) if total_ref else None,
            "na_referencia": total_ref,
        }

    f1s = [m["f1"] for m in por_classe.values() if m["f1"] is not None]
    rel = matriz[c.RELEVANTE]
    return {
        "total": len(pares),
        "acuracia": _razao(sum(matriz[k][k] for k in c.CLASSES), len(pares)),
        "f1_macro": _razao(sum(f1s), len(f1s)),  # média das classes presentes na referência
        # Relevantes que chegariam a uma pessoa: as inconclusivas vão para revisão.
        "recall_triagem": _razao(rel[c.RELEVANTE] + rel[c.INCONCLUSIVA], sum(rel.values())),
        "sem_resposta_valida": sum(m[SEM_RESPOSTA] for m in matriz.values()),
        "por_classe": por_classe,
        "matriz": matriz,
    }


def tipo_de_erro(ref: str, prev: str | None) -> str | None:
    """Nome do erro, ou None se o LLM acertou."""
    if prev == ref:
        return None
    if prev is None:
        return "sem_resposta_valida"
    if ref == c.RELEVANTE and prev == c.NAO_RELEVANTE:
        return "falso_negativo"
    if ref == c.RELEVANTE:
        return "relevante_para_revisao"  # virou inconclusiva: ainda chega a uma pessoa
    if prev == c.RELEVANTE:
        return "falso_positivo"
    return "outra_troca"


def _razao(a, b):
    return a / b if b else None
