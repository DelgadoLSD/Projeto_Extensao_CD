"""Analisador simulado (mock) do Grupo 3.

Recebe uma notícia no formato do G1 e devolve uma análise no formato do
contrato (`contrato.py`), sem LLM. Serve para desenvolver a interface e a
avaliação enquanto o módulo real do G2 não fica pronto.

Características:
- determinístico: a mesma notícia, com a mesma semente, dá sempre a mesma
  saída (os testes e as métricas ficam reprodutíveis);
- evidências, doenças, locais e datas são copiados literalmente do texto,
  como o G2 pede ao LLM;
- falhas injetáveis, para testar a validação e as métricas do G3:
  evidência que não está no texto (alucinação), erro de formato e troca de
  classificação.
"""

from __future__ import annotations

import random
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

from .. import contrato as c
from ..integracao import grupo1
from . import regras

FUSO_BRASILIA = timezone(timedelta(hours=-3))


@dataclass(frozen=True)
class Falhas:
    """Probabilidade (0 a 1) de cada falha simulada, por notícia."""

    evidencia_inventada: float = 0.0
    erro_formato: float = 0.0
    troca_classe: float = 0.0


SEM_FALHAS = Falhas()
FALHAS_REALISTAS = Falhas(evidencia_inventada=0.10, erro_formato=0.05, troca_classe=0.10)


class AnalisadorMock:
    nome = "mock"

    def __init__(self, falhas: Falhas = SEM_FALHAS, semente: int = 0,
                 versao_prompt: str = "mock"):
        self.falhas = falhas
        self.semente = semente
        self.versao_prompt = versao_prompt

    # ------------------------------------------------------------------
    def analisar(self, noticia: dict) -> dict:
        inicio = time.perf_counter()
        noticia_g3 = grupo1.converter(noticia)
        id_noticia = noticia_g3.id
        rng = random.Random(f"{self.semente}:{id_noticia}")

        texto = noticia_g3.texto
        if not noticia_g3.extraida or not texto.strip():
            # Mesmo comportamento que o G2 definiu: não chama o modelo.
            analise = _sem_texto()
        else:
            analise = _classificar(noticia_g3.titulo, texto)
            self._injetar_falhas(analise, rng)
        falhas = analise.pop("_falhas", [])

        saida = {c.CAMPO_ID: id_noticia}
        saida.update(analise)
        saida[c.CAMPO_METADADOS] = {
            "modelo": "mock-regras",
            "versao_prompt": self.versao_prompt,
            "data_hora": datetime.now(FUSO_BRASILIA).isoformat(timespec="seconds"),
            # Tempo simulado de um LLM pequeno em CPU, mais o tempo real do mock.
            "tempo_inferencia_s": round(rng.uniform(2.0, 9.0)
                                        + time.perf_counter() - inicio, 2),
            "erro_formato": "erro_formato" in falhas,
            # Só existe no mock: quais falhas foram injetadas, para conferir
            # se a validação e as métricas do G3 as detectam.
            "falhas_injetadas": falhas,
        }
        return saida

    # ------------------------------------------------------------------
    def _injetar_falhas(self, analise: dict, rng: random.Random) -> None:
        f = self.falhas
        injetadas = analise.setdefault("_falhas", [])
        if analise["evidencias"] and rng.random() < f.evidencia_inventada:
            # Paráfrase: parecida, mas não é cópia literal do texto.
            original = analise["evidencias"][0]
            analise["evidencias"][0] = "Segundo a reportagem, " + original[:1].lower() + original[1:]
            injetadas.append("evidencia_inventada")
        if rng.random() < f.troca_classe:
            outras = [k for k in c.CLASSES if k != analise["classificacao"]]
            analise["classificacao"] = rng.choice(outras)
            injetadas.append("troca_classe")
        if rng.random() < f.erro_formato:
            tipo = rng.choice(["campo_ausente", "classe_invalida", "lista_como_texto"])
            if tipo == "campo_ausente":
                analise.pop(rng.choice(["incertezas", "data_evento", "justificativa"]), None)
            elif tipo == "classe_invalida":
                analise["classificacao"] = "Relevante"
            else:
                analise["localidade"] = ", ".join(analise["localidade"])
            injetadas.append("erro_formato")


# ----------------------------------------------------------------------
# Regras
# ----------------------------------------------------------------------

def _sem_texto() -> dict:
    return {
        "evento": None,
        "evidencias": [],
        "doenca_agravo": [],
        "localidade": [],
        "data_evento": None,
        "incertezas": ["texto não extraído"],
        "categorias": [],
        "justificativa": "Não foi possível analisar: o texto da notícia não está disponível.",
        "classificacao": c.INCONCLUSIVA,
    }


def _classificar(titulo: str, texto: str) -> dict:
    titulo_n = _norm(titulo)
    inicio = texto[:800]
    alvo_n = _norm(titulo + "\n" + inicio)
    frases = _frases(texto)

    doencas = _achar_literal(texto, regras.DOENCAS)
    locais = _achar_literal(texto, regras.LOCAIS)
    data = _achar_data(inicio)

    exclusao = next((t for t in regras.EXCLUSOES_TITULO if t in titulo_n), None)
    categorias, termos = [], []
    if exclusao is None:
        for cat, lista in regras.TERMOS_CATEGORIA.items():
            achados = [t for t in lista if t in alvo_n]
            if achados:
                categorias.append(cat)
                termos += achados
    termos_saude = [t for t in regras.TERMOS_SAUDE if t in alvo_n]

    if exclusao is not None:
        classe = c.NAO_RELEVANTE
        justificativa = f"Tema fora do escopo da vigilância (termo no título: '{exclusao}')."
        evidencias = _evidencias(frases, [exclusao], 1)
        evento = None
    elif categorias:
        classe = c.RELEVANTE
        justificativa = ("A notícia relata um evento que se enquadra em: "
                         + ", ".join(c.ROTULOS_CATEGORIA[k] for k in categorias) + ".")
        evidencias = _evidencias(frases, termos, 3)
        evento = titulo or None
    elif termos_saude:
        classe = c.INCONCLUSIVA
        justificativa = "A notícia trata de saúde, mas o texto não permite enquadrar o evento em uma categoria."
        evidencias = _evidencias(frases, termos_saude, 2)
        evento = titulo or None
    else:
        classe = c.NAO_RELEVANTE
        justificativa = "A notícia não relata evento relacionado à saúde pública."
        evidencias = []
        evento = None

    incertezas = []
    if classe != c.NAO_RELEVANTE:
        if not locais:
            incertezas.append("local não informado")
        if not data:
            incertezas.append("data do evento não informada")
        if not doencas:
            incertezas.append("doença ou agravo não especificado")
        if not re.search(r"(?:\d+|dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez)\s+"
                         r"(?:casos|pessoas|pacientes|mortes|óbitos)", texto, re.I):
            incertezas.append("número de casos ou de afetados não informado")

    return {
        "evento": evento,
        "evidencias": evidencias,
        "doenca_agravo": doencas,
        "localidade": locais,
        "data_evento": data,
        "incertezas": incertezas,
        "categorias": categorias,
        "justificativa": justificativa,
        "classificacao": classe,
    }


# ----------------------------------------------------------------------
# Utilitários de texto
# ----------------------------------------------------------------------

def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def _frases(texto: str) -> list[str]:
    """Frases do texto, sem as linhas de lixo do G1. Cada frase é substring exata."""
    frases = []
    for linha in texto.split("\n"):
        if linha.strip() in regras.LINHAS_IGNORADAS:
            continue
        frases += [f.strip() for f in re.split(r"(?<=[.!?])\s+", linha) if len(f.strip()) > 20]
    return frases


def _evidencias(frases: list[str], termos: list[str], maximo: int) -> list[str]:
    escolhidas = []
    for frase in frases:
        fn = _norm(frase)
        if any(t in fn for t in termos):
            escolhidas.append(frase[:300])
            if len(escolhidas) == maximo:
                break
    return escolhidas


def _achar_literal(texto: str, vocabulario) -> list[str]:
    achados = []
    for termo in vocabulario:
        m = re.search(r"\b" + re.escape(termo) + r"\b", texto, re.I)
        if m and m.group(0).lower() not in (a.lower() for a in achados):
            achados.append(m.group(0))
    return achados


def _achar_data(texto: str) -> str | None:
    for padrao in regras.PADROES_DATA:
        m = re.search(padrao, texto, re.I)
        if m:
            return m.group(0)
    return None
