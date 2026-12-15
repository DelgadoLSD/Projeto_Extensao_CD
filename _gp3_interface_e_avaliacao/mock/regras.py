"""Regras por palavras-chave usadas pelo mock.

Só dados, sem lógica: dá para ajustar o comportamento do mock editando as
listas. As regras imitam de longe os critérios do G2 (v0.2), apenas para a
distribuição das classes parecer realista. Não é para ser um classificador
bom: o mock existe para exercitar a interface e a avaliação.

Os termos são comparados em minúsculas e sem acento.
"""

# Termos no título que levam direto a nao_relevante (fora do escopo pela v0.2:
# clima sem dano e violência).
EXCLUSOES_TITULO = (
    "previsao", "vai precisar de guarda-chuva", "risco de temporais",
    "frente fria", "tempo abafado",
    "estupro", "homicidio", "feminicidio", "assalto", "baleado", "agride",
    "agredido", "agredir", "golpe", "preso", "presa", "prisao", "quadrilha",
    "furtar", "chantagear", "suspeito",
)

# Categoria -> termos que a indicam (no título ou no início do texto).
TERMOS_CATEGORIA = {
    "perfil_epidemiologico": (
        "surto", "aumento de casos", "epidemia", "casos de", "mpox", "dengue",
        "chikungunya", "febre maculosa", "sarna", "decreta emergencia",
        "investiga casos", "obitos por",
    ),
    "produto_servico": (
        "intoxicacao", "contaminacao", "contaminad", "anvisa", "recolhimento",
        "interditad", "vigilancia sanitaria", "adulterad", "metanol",
    ),
    "doenca_inusitada": (
        "primeiro caso", "doenca desconhecida", "causa desconhecida",
        "doenca rara",
    ),
    "epizootia": (
        "epizootia", "raiva animal", "morte de macacos", "gripe aviaria",
        "zoonose",
    ),
    "desastre": (
        "alagad", "alagamento", "enchente", "deslizamento", "desalojad",
        "desabrigad", "desaba", "rompimento de barragem", "cratera",
    ),
    "desassistencia": (
        "falta de medicamento", "suspende atendimento", "lotad",
        "superlotacao", "desabastecimento", "repasses a hospitais",
        "sem atendimento",
    ),
}

# Termos de saúde sem categoria clara: viram "inconclusiva".
TERMOS_SAUDE = (
    "saude", "paciente", "hospital", "doenca", "sintoma", "atendimento medico",
    "policlinica", "odontologic",
)

# Vocabulário para doenca_agravo (amostra da lista do professor). O mock só
# devolve o termo se ele aparecer no texto, copiado como está escrito lá.
DOENCAS = (
    "Mpox", "dengue", "chikungunya", "zika", "febre amarela",
    "febre maculosa", "sarna", "escabiose", "sarampo", "raiva",
    "leptospirose", "botulismo", "intoxicação alimentar", "covid",
    "síndrome gripal", "diarreia", "meningite", "tuberculose",
    "esquistossomose", "câncer",
)

# Locais procurados no texto (municípios da amostra do G1 e o estado).
LOCAIS = (
    "Juiz de Fora", "Barbacena", "São João del Rei", "Ubá", "Muriaé",
    "Viçosa", "Cataguases", "Leopoldina", "Mercês", "Matias Barbosa",
    "Carangola", "Piraúba", "Astolfo Dutra", "Belo Horizonte",
    "Minas Gerais",
)

# Expressões de data, copiadas do texto como aparecem.
PADROES_DATA = (
    r"\b(?:neste|nesta|no|na|desde)\s+(?:último\s+|última\s+)?"
    r"(?:segunda|terça|quarta|quinta|sexta)(?:-feira)?",
    r"\b(?:neste|nesta|no|desde o)\s+(?:sábado|domingo)",
    r"\b\d{1,2} de (?:janeiro|fevereiro|março|abril|maio|junho|julho|agosto|"
    r"setembro|outubro|novembro|dezembro)(?: de \d{4})?",
    r"\b(?:ontem|hoje|nesta madrugada|nesta manhã|nesta tarde|nesta noite)\b",
)

# Lixo que o G1 deixa no começo do texto; o mock ignora essas linhas ao
# escolher evidências.
LINHAS_IGNORADAS = (
    "Adicione o g1 como Fonte Preferida no Google",
    "Adicionar",
)
