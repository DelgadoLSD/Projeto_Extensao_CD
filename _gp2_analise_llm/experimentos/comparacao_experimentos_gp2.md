# Comparação dos experimentos do Grupo 2

**Data:** 15/12/2026  
**Responsável:** Integrante C — conjunto de desenvolvimento e qualidade

## Objetivo

Comparar as classificações produzidas com diferentes modelos preparados pelo integrante A e versões de prompt preparadas pelo integrante B no conjunto de desenvolvimento do G2. O conjunto reúne **45 notícias rotuladas pelo grupo**: 14 potencialmente relevantes, 30 não relevantes e uma inconclusiva. Os resultados analisados são os arquivos já produzidos pelo módulo do integrante A em `_gp2_analise_llm/experimentos/`.

## Resultados

| Modelo e prompt | Classificações corretas | Acurácia | F1 macro | Relevantes identificadas | F1 de categorias | Tempo mediano por notícia |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3 4B, v1 simples | 14/45 | 31,1% | 15,8% | 14/14 | 30,5% | 14,7 s |
| Qwen3 4B, v2 critérios | 18/45 | 40,0% | 25,5% | 14/14 | 38,6% | 17,4 s |
| **Qwen3 4B, v3 exemplos** | **36/45** | **80,0%** | **70,8%** | **14/14** | **55,0%** | **24,9 s** |
| Qwen3 4B, v3.1 exemplos | 36/45 | 80,0% | 70,8% | 14/14 | 52,4% | 24,7 s |
| Qwen3 4B, v3.2 exemplos | 34/45 | 75,6% | 51,2% | 13/14 | 56,4% | 26,5 s |
| Qwen3 8B, v2 critérios | 20/45 | 44,4% | 28,7% | 14/14 | 42,1% | 72,6 s |
| Gemma 3 4B, v3 exemplos | 14/45 | 31,1% | 15,8% | 14/14 | 26,5% | 14,2 s |

**F1 macro** resume o desempenho nas três classes, dando peso semelhante a cada uma. **Relevantes identificadas** mostra quantas das 14 notícias potencialmente relevantes foram reconhecidas. Os resultados de diferentes modelos aparecem para dar contexto. A comparação mais direta entre prompts é a das cinco rodadas com Qwen3 4B, que mantêm o modelo fixo.

A v1 marcou todas as 45 notícias como potencialmente relevantes. Por isso encontrou as 14 relevantes, mas acertou somente 14 das 45 classificações. A v3 reduziu esses falsos positivos e manteve a identificação das 14 relevantes.

## Escolha do prompt

**Recomendação para a entrega do G2: Qwen3 4B com `v3_exemplos`.** V3 e v3.1 acertaram 36 das 45 notícias e as 14 relevantes. A v3 teve F1 de categorias um pouco maior e acertou a D045, notícia sobre ações contra incêndios em São Paulo que a v3.1 marcou como relevante. A v3.1 acertou a D001, sobre sarampo em Mato Grosso, que a v3 marcou como relevante. Nos dois casos, o critério do G2 limita o interesse a eventos em Minas Gerais. O resultado agregado é um empate de classificação, e a v3 oferece o melhor resultado de categorias entre as duas.

A v3.2 chegou a 34 acertos e deixou de identificar uma notícia relevante, a D006. Também classificou como não relevante a D027, única notícia inconclusiva do conjunto. Seu ganho em F1 de categorias não compensa essas perdas de classificação para a escolha principal.

## O que as diferenças mostram

| Notícia | Gabarito do G2 | v3 | v3.1 | v3.2 | Leitura do caso |
|---|---|---|---|---|---|
| **D001** — sarampo em Mato Grosso | Não relevante | Relevante | **Não relevante** | Relevante | O evento ocorre fora de MG. A v3.1 respeitou o limite geográfico. |
| **D045** — redução de incêndios em São Paulo | Não relevante | **Não relevante** | Relevante | **Não relevante** | A v3.1 tratou a notícia sobre prevenção e incêndios em SP como desastre relevante. |
| **D006** — óleo vazado em manancial em São João del-Rei | Relevante | **Relevante** | **Relevante** | Não relevante | A notícia relata cerca de 700 litros de óleo vazados na pista e no manancial. |
| **D027** — morte de adolescente com causa investigada | Inconclusiva | **Inconclusiva** | **Inconclusiva** | Não relevante | A causa ainda não está esclarecida. É o único exemplo dessa classe no conjunto. |

A v3 errou nove classificações, todas de notícias marcadas como não relevantes no conjunto. Os erros se distribuem assim:

| ID | Por que a v3 divergiu do gabarito |
|---|---|
| D001 | Reconheceu os casos de sarampo, mas deixou de aplicar o limite geográfico de MG. |
| D002 | Tratou o nível baixo do Lago de Furnas como possível desastre, embora o texto não relate dano ocorrido. |
| D004 | Deu peso aos dados de SRAG citados em uma matéria publicitária sobre atendimento virtual. |
| D005 | Tratou danos domésticos causados por um raio como desastre de interesse coletivo. |
| D011 | Deu peso à morte mencionada na abertura de uma matéria cujo foco são orientações para consultas odontológicas. |
| D018 | Tomou uma notícia sobre obras iniciadas nove meses após as chuvas como relato de um novo desastre. |
| D021 | Classificou uma campanha rotineira de vacinação antirrábica de animais como desassistência. |
| D028 | Interpretou uma audiência pública sobre esporotricose como ocorrência epidemiológica. |
| D039 | Situou erroneamente São José do Rio Preto em Minas Gerais e classificou a notícia paulista como relevante. |

O caso D004 ilustra a dificuldade de classificar matérias com mais de um assunto: o conteúdo é publicitário e também cita aumento de internações por SRAG e um decreto de emergência. Na comparação apresentada, foi mantido o rótulo do conjunto de desenvolvimento.

## Alcance da comparação

Os exemplos das versões v3 incluem uma morte durante tratamento odontológico e uma chuva em Juiz de Fora. **D011** aborda a mesma morte em uma matéria explicativa. **D017** cobre a chuva da noite seguinte e retoma informações do episódio usado como exemplo. Retirando somente essas duas notícias da contagem, v3 e v3.1 continuam empatadas, com **35 acertos em 43 notícias**. A v3.2 fica com **32 em 43**. Assim, a recomendação não depende desses dois casos relacionados.

O avaliador do G3 já calcula as métricas de classificação, categorias, tempo e presença textual das evidências. Os resultados do A e o conjunto de desenvolvimento são compatíveis com esse avaliador. Este documento registra a **interpretação dos resultados para a escolha do G2**. A avaliação final do projeto, com referências do professor, é uma entrega do G3.

## Arquivos de referência

- `_gp2_analise_llm/dados/conjunto_desenvolvimento_gp2.xlsx`
- `_gp2_analise_llm/experimentos/*/dev_noticias.json`
- `_gp2_analise_llm/prompts/v3_exemplos/sistema.txt`
- `_gp2_analise_llm/prompts/v3.1_exemplos/sistema.txt`
- `_gp2_analise_llm/prompts/v3.2_exemplos/sistema.txt`
- `_gp2_analise_llm/criterios/criterios_de_relevancia.md`
- `_gp3_interface_e_avaliacao/avaliacao/comparar.py`, branch `gp3-relatorio`
