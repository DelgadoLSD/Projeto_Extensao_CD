"""Análises do Grupo 2 -> Analise. Único arquivo que conhece o formato do G2.

O `contrato.py` diz como o G3 chama os campos e valores; aqui fica a tradução
do que o G2 manda para esses nomes.
"""

from __future__ import annotations

from pathlib import Path

from .. import contrato as c
from .leitura import ErroDeFormato, ler_json, traduzir
from .modelos import Analise

# {nosso nome: nome no G2}. Se o G2 renomear um campo, mudar só o lado direito.
# Campo dentro de outro se escreve com ponto: "metadados.modelo".
MAPA = {
    c.CAMPO_ID: "id_noticia",
    "evento": "evento",
    "evidencias": "evidencias",
    "doenca_agravo": "doenca_agravo",
    "localidade": "localidade",
    "data_evento": "data_evento",
    "incertezas": "incertezas",
    "categorias": "categorias",
    "justificativa": "justificativa",
    "classificacao": "classificacao",
}
MAPA_METADADOS = {
    "modelo": "metadados.modelo",
    "versao_prompt": "metadados.versao_prompt",
    "tempo_inferencia_s": "metadados.tempo_inferencia_s",
    "data_hora": "metadados.data_hora",
    "erro_formato": "metadados.erro_formato",
    "erro_execucao": "metadados.erro_execucao",
}

# {valor no G2: nosso valor}, para classes e categorias que o G2 renomear.
# Ex.: {"relevante": c.RELEVANTE}. Só o que foi combinado com eles: um valor
# fora do combinado é erro do LLM e precisa aparecer na avaliação.
VALORES: dict[str, str] = {}


def converter(bruta: dict) -> Analise:
    campos = traduzir(bruta, MAPA)
    if campos.get(c.CAMPO_ID) in (None, ""):
        raise ErroDeFormato(f"análise sem o campo {MAPA[c.CAMPO_ID]!r}. Campos que vieram: "
                            f"{sorted(bruta)}. Se o G2 mudou, ajustar MAPA em integracao/grupo2.py")
    campos["classificacao"] = _traduzir_valor(campos.get("classificacao"))
    if isinstance(campos.get("categorias"), list):
        campos["categorias"] = [_traduzir_valor(v) for v in campos["categorias"]]

    n = c.normalizar(campos)
    meta = traduzir(bruta, MAPA_METADADOS)
    listas = {k: tuple(n[k]) for k, tipo in c.CAMPOS_LLM.items() if tipo == "lista"}
    textos = {k: n[k] for k, tipo in c.CAMPOS_LLM.items() if tipo == "texto"}
    return Analise(id_noticia=str(n[c.CAMPO_ID]), **listas, **textos, **meta,
                   problemas=tuple(n["_problemas"]), bruto=bruta)


def carregar(caminho: Path) -> list[Analise]:
    return [converter(a) for a in ler_json(caminho)]


def diferencas_do_prompt(caminho_sistema: Path) -> list[str]:
    """Diferenças entre um prompt do G2 e o que esta tradução espera."""
    nomes = {externo: nosso for nosso, externo in MAPA.items()}
    return c.comparar_com_prompt(caminho_sistema, nomes=nomes, valores=VALORES)


def _traduzir_valor(valor):
    padronizado = c.padronizar(valor)
    return VALORES.get(padronizado, valor) if isinstance(padronizado, str) else valor
