"""Nomes diferentes para a mesma coisa, usados ao comparar a extração.

Só dados: cada linha é um grupo de nomes equivalentes (maiúsculas, acentos e
pontuação não importam). Para completar, olhar em `extracao.csv` os erros que
são só diferença de nome. Na dúvida se é a mesma doença, não juntar, e nunca
acrescentar um par só para melhorar o resultado de um modelo: a lista tem que
ser a mesma para todos os modelos comparados.
"""

DOENCAS = (
    ("mpox", "monkeypox", "varíola dos macacos"),
    ("covid-19", "covid", "coronavírus", "novo coronavírus"),
    ("chikungunya", "febre chikungunya", "febre de chikungunya", "chicungunha"),
    ("zika", "zika vírus", "vírus zika", "febre zika"),
    ("sarna", "escabiose"),
    ("caxumba", "parotidite epidêmica", "parotidite"),
    ("catapora", "varicela"),
    ("hanseníase", "lepra"),
    ("srag", "síndrome respiratória aguda grave"),
    ("leishmaniose visceral", "calazar"),
    ("doença mão-pé-boca", "síndrome mão-pé-boca", "síndrome mão, pé e boca"),
    ("poliomielite", "pólio", "paralisia infantil"),
    ("gripe", "influenza"),
    ("gripe aviária", "influenza aviária"),
)

LOCAIS = (
    ("minas gerais", "mg"),
    ("belo horizonte", "bh"),
)
