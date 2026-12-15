"""Formato da análise: campos, valores permitidos e validação.

Segue o bloco "FORMATO DA RESPOSTA" dos prompts e o contrato do G3
(`_gp3_interface_e_avaliacao/contrato.py`). Mudar algo aqui exige avisar o G3.
"""

CLASSES = ("potencialmente_relevante", "nao_relevante", "inconclusiva")

CATEGORIAS = (
    "perfil_epidemiologico",
    "produto_servico",
    "doenca_inusitada",
    "epizootia",
    "desastre",
    "desassistencia",
)

# Campos gerados pelo LLM, na ordem do prompt (a classificação vem por último
# de propósito: o modelo decide depois de escrever as evidências).
CAMPOS_LLM = {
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

_TEXTO_OU_NULO = {"type": ["string", "null"]}
_LISTA = {"type": "array", "items": {"type": "string"}}

# Esquema JSON enviado ao Ollama no parâmetro `format`. O Ollama transforma o
# esquema numa gramática e só deixa o modelo gerar JSON que o respeite: os 9
# campos, nesta ordem, e só classes e categorias permitidas.
ESQUEMA_JSON = {
    "type": "object",
    "properties": {
        "evento": _TEXTO_OU_NULO,
        "evidencias": _LISTA,
        "doenca_agravo": _LISTA,
        "localidade": _LISTA,
        "data_evento": _TEXTO_OU_NULO,
        "incertezas": _LISTA,
        "categorias": {"type": "array", "items": {"type": "string", "enum": list(CATEGORIAS)}},
        "justificativa": {"type": "string"},
        "classificacao": {"type": "string", "enum": list(CLASSES)},
    },
    "required": list(CAMPOS_LLM),
    "additionalProperties": False,
}


def validar(resposta) -> list[str]:
    """Lista os problemas da resposta do LLM (lista vazia = válida)."""
    if not isinstance(resposta, dict):
        return [f"esperado objeto JSON, veio {type(resposta).__name__}"]
    problemas = []
    for campo, tipo in CAMPOS_LLM.items():
        if campo not in resposta:
            problemas.append(f"campo ausente: {campo}")
            continue
        valor = resposta[campo]
        if tipo == "lista":
            if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
                problemas.append(f"{campo}: esperado lista de textos")
        elif valor is not None and not isinstance(valor, str):
            problemas.append(f"{campo}: esperado texto ou null")
    if resposta.get("classificacao") not in CLASSES:
        problemas.append(f"classificacao inválida: {resposta.get('classificacao')!r}")
    for c in resposta.get("categorias") or []:
        if c not in CATEGORIAS:
            problemas.append(f"categoria desconhecida: {c!r}")
    return problemas


def analise_vazia() -> dict:
    """Campos do LLM vazios, para quando não há resposta utilizável."""
    return {campo: ([] if tipo == "lista" else None) for campo, tipo in CAMPOS_LLM.items()}
