"""Ponto único de troca entre o mock do G3 e o módulo real do G2.

A interface e a avaliação nunca importam o mock nem o código do G2
diretamente: pedem um analisador aqui. Quando o G2 entregar o módulo, basta
indicar onde está a função dele, sem mudar o resto do código do G3:

    obter_analisador("gp2", alvo="_gp2_analise_llm.modulo.analise:analisar")

ou, sem mexer em código, pela variável de ambiente
GP3_ANALISADOR="_gp2_analise_llm.modulo.analise:analisar".

O que o G3 espera do G2 é só isto: uma função que recebe uma notícia (dict no
formato do G1) e devolve um dict de análise. Se o G2 entregar uma classe, um
objeto com método `analisar`, ou devolver JSON em texto, o adaptador abaixo
resolve.
"""

from __future__ import annotations

import importlib
import json
import os
from typing import Callable, Iterable, Protocol

from . import contrato
from .integracao import grupo1
from .mock.analisador_mock import AnalisadorMock, Falhas, SEM_FALHAS


class Analisador(Protocol):
    nome: str

    def analisar(self, noticia: dict) -> dict: ...


class AdaptadorGP2:
    """Embrulha o que o G2 entregar para ter a mesma cara do mock."""

    def __init__(self, alvo: str):
        modulo, _, atributo = alvo.partition(":")
        objeto = getattr(importlib.import_module(modulo), atributo or "analisar")
        if isinstance(objeto, type):          # entregaram uma classe
            objeto = objeto()
        self._funcao: Callable = getattr(objeto, "analisar", objeto)
        self.nome = f"gp2:{alvo}"

    def analisar(self, noticia: dict) -> dict:
        resultado = self._funcao(noticia)
        if isinstance(resultado, str):        # JSON em texto
            resultado = json.loads(resultado)
        if hasattr(resultado, "model_dump"):  # objeto pydantic
            resultado = resultado.model_dump()
        resultado = dict(resultado)
        resultado.setdefault(contrato.CAMPO_ID, grupo1.id_da_noticia(noticia))
        return resultado


def obter_analisador(nome: str | None = None, *, alvo: str | None = None,
                     falhas: Falhas = SEM_FALHAS, semente: int = 0) -> Analisador:
    """Devolve o analisador pedido: "mock" (padrão) ou "gp2"."""
    alvo = alvo or os.environ.get("GP3_ANALISADOR")
    nome = nome or ("gp2" if alvo else "mock")
    if nome == "mock":
        return AnalisadorMock(falhas=falhas, semente=semente)
    if nome == "gp2":
        if not alvo:
            raise ValueError("Para usar o G2, informe alvo='modulo:funcao' "
                             "ou a variável GP3_ANALISADOR.")
        return AdaptadorGP2(alvo)
    raise ValueError(f"analisador desconhecido: {nome!r}")


def analisar_lote(noticias: Iterable[dict], analisador: Analisador) -> list[dict]:
    """Analisa uma lista de notícias. Um erro numa notícia não para o lote:
    vira uma análise com o erro registrado nos metadados."""
    saidas = []
    for noticia in noticias:
        try:
            saidas.append(analisador.analisar(noticia))
        except Exception as erro:  # noqa: BLE001 - registrar e seguir
            saidas.append({
                contrato.CAMPO_ID: grupo1.id_da_noticia(noticia),
                contrato.CAMPO_METADADOS: {
                    "modelo": analisador.nome,
                    "erro_execucao": f"{type(erro).__name__}: {erro}",
                },
            })
    return saidas
