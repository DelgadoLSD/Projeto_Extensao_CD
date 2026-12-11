"""Contrato da análise que o Grupo 2 entrega ao Grupo 3.

Aqui ficam os nomes de campos e valores que o G3 usa. Se o G2 só renomear
algo, a mudança se faz na tradução (`integracao/grupo2.py`); este arquivo muda
quando surgir ou sumir um campo, classe ou categoria. O teste
`testes/test_contrato.py` avisa quando os prompts do G2 deixarem de bater.

Fonte: bloco "FORMATO DA RESPOSTA" de
`_gp2_analise_llm/prompts/*/sistema.txt` e a seção 3 do README do G2
(`id_noticia` e `metadados` são acrescentados pelo módulo do G2, não pelo LLM).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

VERSAO_CONTRATO = "0.1"

# --- Campos gerados pelo LLM, na ordem do prompt do G2 ---------------------
# tipo: "texto" (str ou None) ou "lista" (list[str])
CAMPOS_LLM: dict[str, str] = {
    "evento": "texto",
    "evidencias": "lista",
    "doenca_agravo": "lista",
    "localidade": "lista",
    "data_evento": "texto",
    "incertezas": "lista",
    "categorias": "lista",
    "justificativa": "texto",
    "classificacao": "texto",
}

# --- Campos acrescentados pelo módulo do G2 --------------------------------
CAMPO_ID = "id_noticia"
CAMPO_METADADOS = "metadados"
CAMPOS_METADADOS = (
    "modelo",
    "versao_prompt",
    "data_hora",
    "tempo_inferencia_s",
    "erro_formato",
)

# --- Valores permitidos -----------------------------------------------------
RELEVANTE = "potencialmente_relevante"
NAO_RELEVANTE = "nao_relevante"
INCONCLUSIVA = "inconclusiva"
CLASSES = (RELEVANTE, NAO_RELEVANTE, INCONCLUSIVA)

CATEGORIAS = (
    "perfil_epidemiologico",
    "produto_servico",
    "doenca_inusitada",
    "epizootia",
    "desastre",
    "desassistencia",
)

# Rótulos para exibir na interface.
ROTULOS_CLASSE = {
    RELEVANTE: "Potencialmente relevante",
    NAO_RELEVANTE: "Não relevante",
    INCONCLUSIVA: "Inconclusiva",
}
ROTULOS_CATEGORIA = {
    "perfil_epidemiologico": "Alterações do perfil epidemiológico",
    "produto_servico": "Irregularidades de produtos/serviços",
    "doenca_inusitada": "Doenças inusitadas ou desconhecidas",
    "epizootia": "Epizootias",
    "desastre": "Desastres",
    "desassistencia": "Desassistência",
}


# --- Normalização e validação ----------------------------------------------

def normalizar(analise: dict) -> dict:
    """Devolve uma cópia da análise no formato do contrato, sem levantar erro.

    Serve de "amortecedor" entre o G2 e o G3: campo ausente vira valor vazio,
    string solta em campo de lista vira lista de um item, valores em
    maiúsculas ou com espaço são padronizados. Campos que o contrato não
    conhece são mantidos (não se perde nada que o G2 acrescente).
    Os problemas encontrados vão para `_problemas`, para a interface mostrar e
    a avaliação contar.
    """
    saida = dict(analise)
    problemas: list[str] = []

    for campo, tipo in CAMPOS_LLM.items():
        valor = analise.get(campo)
        if campo not in analise:
            problemas.append(f"campo ausente: {campo}")
        if tipo == "lista":
            if valor is None:
                valor = []
            elif isinstance(valor, str):
                valor = [valor] if valor.strip() else []
            elif not isinstance(valor, list):
                problemas.append(f"{campo}: esperado lista, veio {type(valor).__name__}")
                valor = [str(valor)]
            valor = [str(v).strip() for v in valor if v is not None and str(v).strip()]
        else:
            if isinstance(valor, str):
                valor = valor.strip() or None
            elif valor is not None:
                problemas.append(f"{campo}: esperado texto, veio {type(valor).__name__}")
                valor = str(valor)
        saida[campo] = valor

    classe = padronizar(saida["classificacao"])
    if classe not in CLASSES:
        problemas.append(f"classificacao inválida: {saida['classificacao']!r}")
        classe = None
    saida["classificacao"] = classe

    categorias = []
    for c in saida["categorias"]:
        cp = padronizar(c)
        if cp in CATEGORIAS:
            categorias.append(cp)
        else:
            problemas.append(f"categoria desconhecida: {c!r}")
    saida["categorias"] = categorias

    if CAMPO_ID not in analise:
        problemas.append(f"campo ausente: {CAMPO_ID}")
    meta = analise.get(CAMPO_METADADOS)
    saida[CAMPO_METADADOS] = dict(meta) if isinstance(meta, dict) else {}

    saida["_problemas"] = problemas
    return saida


def validar(analise: dict) -> list[str]:
    """Lista os problemas de formato de uma análise (vazia = válida)."""
    return normalizar(analise)["_problemas"]


def padronizar(valor):
    if not isinstance(valor, str):
        return valor
    return re.sub(r"[\s-]+", "_", valor.strip().lower())


# --- Leitura do formato direto dos prompts do G2 ---------------------------

def ler_formato_prompt(caminho_sistema: str | Path) -> dict:
    """Extrai o formato de saída do `sistema.txt` de um prompt do G2.

    Devolve {"campos": [...], "categorias": [...], "classes": [...]}.
    Usado para detectar quando o G2 muda o formato e este contrato fica
    desatualizado.
    """
    texto = Path(caminho_sistema).read_text(encoding="utf-8")
    inicio = texto.index("FORMATO DA RESPOSTA")
    bloco = re.search(r"^\{\n.*?^\}", texto[inicio:], re.S | re.M)
    if bloco is None:
        raise ValueError(f"bloco JSON não encontrado em {caminho_sistema}")
    campos = list(json.loads(bloco.group(0)).keys())

    def valores(prefixo: str) -> list[str]:
        m = re.search(rf"^- {prefixo}:[^:]*:\s*(.+?)\.", texto[inicio:], re.M)
        return re.findall(r"[a-z_]+", m.group(1)) if m else []

    return {
        "campos": campos,
        "categorias": valores("categorias"),
        "classes": valores("classificacao"),
    }


def comparar_com_prompt(caminho_sistema: str | Path, nomes: dict | None = None,
                        valores: dict | None = None) -> list[str]:
    """Diferenças entre este contrato e o formato de um prompt do G2.

    `nomes` e `valores` traduzem do G2 para o contrato (ver integracao/grupo2.py).
    """
    formato = ler_formato_prompt(caminho_sistema)
    formato["campos"] = [(nomes or {}).get(x, x) for x in formato["campos"]]
    for chave in ("categorias", "classes"):
        formato[chave] = [(valores or {}).get(x, x) for x in formato[chave]]
    difs = []
    if formato["campos"] != list(CAMPOS_LLM):
        difs.append(f"campos: prompt={formato['campos']} contrato={list(CAMPOS_LLM)}")
    if sorted(formato["categorias"]) != sorted(CATEGORIAS):
        difs.append(f"categorias: prompt={formato['categorias']} contrato={list(CATEGORIAS)}")
    if sorted(formato["classes"]) != sorted(CLASSES):
        difs.append(f"classes: prompt={formato['classes']} contrato={list(CLASSES)}")
    return difs
