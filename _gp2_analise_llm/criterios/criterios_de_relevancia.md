# Critérios de relevância para a Vigilância Baseada em Eventos

**Status:** rascunho v0.1, para discussão no Grupo 2 e validação com o professor
**Responsável:** integrante B (Grupo 2)
**Usado por:** prompts do LLM (a partir da v2), rotulagem do conjunto de desenvolvimento (integrante C), análise de erros (Grupo 3)

Este documento define quando uma notícia deve ser classificada como **potencialmente relevante**, **não relevante** ou **inconclusiva**. O objetivo é que duas pessoas diferentes, lendo a mesma notícia com este documento em mãos, cheguem ao mesmo rótulo, e que o LLM, recebendo uma versão resumida destas regras, faça o mesmo.

Trechos marcados com **[A DECIDIR]** ainda não foram fechados pelo grupo.

---

## 1. Princípios

1. **Relevante não é surto confirmado.** A pergunta é "um profissional de vigilância deveria olhar esta notícia?", e não "existe um surto?". Uma suspeita, um aumento de casos ou um caso incomum já bastam.
2. **Só vale o que está no texto.** A classificação se baseia no conteúdo da notícia. O modelo e o anotador não devem completar com conhecimento externo (por exemplo, supor a cidade pelo nome do portal).
3. **É preciso haver um evento.** Relevância depende de algo que *aconteceu ou está acontecendo* com pessoas, animais ou o ambiente, num lugar identificável. Explicações gerais sobre doenças, estudos, projeções e opiniões não são eventos.
4. **O interesse é coletivo, não individual.** Um caso individual só é relevante quando sinaliza risco para outras pessoas: doença transmissível, doença grave ou incomum, produto contaminado, falha de um serviço que atende muita gente.
5. **Na dúvida, não descartar.** Num sistema de triagem, perder um evento real (falso negativo) custa mais que mostrar uma notícia a mais (falso positivo). Quando a notícia se encaixa plausivelmente em uma categoria mas falta informação, prefira **inconclusiva** a **não relevante**.
---

## 2. Definições das classes

| Classe | Definição | Condição |
|---|---|---|
| **Potencialmente relevante** | A notícia relata um evento concreto que se enquadra em pelo menos uma das categorias da seção 4. | Há evento (seção 3, passo 1) **e** há enquadramento (passo 2). |
| **Não relevante** | A notícia não relata um evento de saúde pública, ou relata algo que está fora das categorias. | Falha no passo 1 ou no passo 2, sem dúvida razoável. |
| **Inconclusiva** | A notícia pode ser relevante, mas o texto não permite decidir. | Dúvida no passo 1 ou 2 por **falta de informação no texto** (e não por dúvida sobre a regra). |

> **Atenção:** "inconclusiva" serve para falta de informação **na notícia**. Se a dúvida é sobre **como aplicar a regra**, o caso vai para a seção 6 (zonas cinzentas) e o grupo decide.

---

## 3. Procedimento de decisão

Aplicar os passos em ordem.

**Passo 0. Há texto de notícia?**
- Texto não extraído, vazio ou só uma imagem ou vídeo (ex.: post do Instagram) → **inconclusiva**, com a incerteza "texto indisponível".
- A página não é uma notícia (questão de concurso, página de produto, anúncio) → **não relevante**.

**Passo 1. A notícia relata um evento concreto?**
Um evento tem: *o quê* (doença, agravo, contaminação, desastre, falha de serviço) **+** *onde* (local identificável) **+** *quando* (recente ou em andamento).
- **Não**, é texto explicativo, estudo, projeção, opinião, campanha de rotina, perfil pessoal ou avanço científico → **não relevante** (ver seção 5).
- **Sim** → passo 2.
- **Talvez**, porque o texto menciona algo que pode ser um evento mas é vago demais → **inconclusiva**.

**Passo 2. O evento se enquadra em alguma categoria (seção 4)?**
- **Sim**, em pelo menos uma → **potencialmente relevante**, registrando a(s) categoria(s).
- **Não** → **não relevante**.
- **Talvez**, porque se enquadraria dependendo de uma informação ausente (ex.: causa da morte ainda desconhecida) → **inconclusiva**.

**Passo 3. Registrar as incertezas.**
Mesmo quando a classificação é clara, listar o que falta: número de casos, agente etiológico, data, local exato, confirmação laboratorial etc.

---

## 4. Categorias

As categorias a–f vêm das justificativas da CRIS atual (planilha `resumo_das_noticias_identificadas.xlsx`). As definições, inclusões e exclusões abaixo são **proposta do grupo**, ainda não validadas pelo professor.

Os números de linha se referem à planilha (a linha 1 é o cabeçalho).

### a) Alterações do perfil epidemiológico

**Definição:** mudança na ocorrência de uma doença ou agravo **já conhecido** no local: aumento de casos, surto, aglomerado de casos, óbitos acima do esperado, ou indicador de risco que antecipa aumento.

- **Inclui:** surtos declarados; aumento de casos relatado por autoridade ou com números; mortes por doença transmissível; decretos de emergência em saúde; indicadores oficiais de risco (ex.: LIRAa alto para *Aedes aegypti*); aumento de acidentes por animais peçonhentos.
- **Não inclui:** queda de casos; rankings ou estatísticas sem mudança recente; projeções de longo prazo; estudos sobre fatores de risco.
- **Sinais no texto:** "surto", "aumento de casos", "epidemia", "decreta emergência", "investiga casos", "óbitos por", números comparados com período anterior.
- **Exemplos:** surto de mão-pé-boca em BH; mortes por febre maculosa em Caeté; escorpiões +40% em Passos; risco de epidemia de dengue em Divinópolis.

### b) Irregularidades de produtos e serviços

**Definição:** produto ou serviço de consumo (alimento, bebida, água, medicamento, cosmético, serviço de saúde) contaminado, adulterado ou irregular, com risco ou dano à saúde.

- **Inclui:** intoxicação alimentar (inclusive suspeita); contaminação de água de abastecimento; produtos proibidos ou recolhidos pela Anvisa; bebidas adulteradas (metanol); interdição sanitária de estabelecimentos; uso de medicamento irregular com dano à saúde.
- **Não inclui:** problemas apenas econômicos ou comerciais (preço, exportação); fiscalizações de rotina sem achado.
- **Sinais no texto:** "intoxicação", "contaminação", "Anvisa proíbe", "recolhimento", "interditada", "vigilância sanitária", "adulterado".
- **Exemplos:** suspeita de botulismo; Anvisa proíbe café e suplementos; mortes por metanol; fábricas de temperos interditadas.

### c) Doenças inusitadas ou desconhecidas

**Definição:** ocorrência **fora do padrão esperado**: doença sem diagnóstico, doença rara no local, primeiro caso registrado, reaparecimento após longa ausência, apresentação clínica incomum.

- **Inclui:** primeiro caso de uma doença num município ou estado; doença eliminada que reaparece (sarampo, pólio); doença de causa desconhecida com casos graves; síndromes graves raras.
- **Não inclui:** doenças raras **não transmissíveis e sem relação com exposição** (câncer em gêmeas, doença genética de uma celebridade); avanços de tratamento; doenças crônicas comuns.
- **Diferença em relação a (a):** (a) é **mudança de frequência** de algo esperado; (c) é **algo que não era esperado ali**. Na dúvida, registrar as duas categorias.
- **Exemplos:** sarampo em MT após cinco anos sem casos; primeiro caso humano de febre amarela em Patos de Minas.

### d) Epizootias

**Definição:** doença ou morte de animais (domésticos, de produção ou silvestres) com potencial de afetar a saúde humana.

- **Inclui:** casos de raiva animal; morte de macacos (sinal de febre amarela); gripe aviária em aves; zoonoses em animais domésticos; mortandade de animais sem causa conhecida.
- **Não inclui:** campanhas de vacinação animal de rotina; dicas de cuidados com animais; doenças animais sem risco humano.
- **Exemplos:** caso de "nova varíola" num cachorro em Juiz de Fora. Contraexemplos: vacinação antirrábica de rotina e dicas de proteção no frio.

### e) Desastres

**Definição:** evento natural ou causado pelo homem com dano ou **risco iminente** à saúde da população.

- **Inclui:** enchentes, deslizamentos, rompimento de barragens, incêndios de grande porte, acidentes com produtos perigosos; **alertas oficiais** de eventos climáticos extremos (Inmet, Defesa Civil) para áreas definidas.
- **Não inclui:** previsão do tempo comum; reportagens sobre mudança climática ou limites planetários; balanços de redução de focos de incêndio.
- Onde fica a linha entre "alerta" e "previsão"? Proposta: vale **alerta oficial com área e período definidos**; não vale previsão genérica.
- **Exemplos:** alerta de chuvas intensas em 60 cidades da Bahia.

### f) Desassistência

**Definição:** falha, interrupção ou sobrecarga de serviços de saúde que **deixa a população sem atendimento** e gera risco coletivo.

- **Inclui:** hospitais ou UPAs lotados; falta de medicamentos, vacinas ou insumos; suspensão de serviços essenciais; colapso de atendimento durante epidemia.
- **Não inclui:** caso individual de erro médico, salvo se indicar falha sistêmica; carências estruturais antigas sem fato novo (ex.: "Piauí não faz transplantes há 20 anos"); campanhas de conscientização; inauguração de serviços.
- **Exemplos:** demanda alta por síndromes gripais em Uberlândia.

### Outros **[A DECIDIR]**

O exemplo visual 3 mostra um alerta "CIEVS | OUTROS" (Guillain-Barré após uso de caneta emagrecedora sem prescrição). Isso indica que a CRIS tem uma categoria além de a–f. Precisamos saber do professor se existe uma lista oficial ou se "outros" é uma categoria aberta.

---

## 5. Exclusões gerais: o que normalmente é **não relevante**

Os padrões abaixo aparecem com frequência e devem ser descartados, salvo se a notícia **também** relatar um evento concreto:

| Tipo de conteúdo | Exemplos na planilha |
|---|---|
| Texto explicativo ou educativo sobre uma doença | 14 e 20 (questões de concurso), 36 (dengue e clima) |
| Estudos científicos, projeções, tendências de longo prazo | 22, 23, 40, 45 |
| Avanços de tratamento, novas diretrizes clínicas | 38, 56, 61 |
| Histórias pessoais e de celebridades sem risco coletivo | 39, 43, 48 |
| Campanhas, eventos e ações de rotina (vacinação, feiras, inaugurações) | 2, 28, 29, 33, 52, 53, 63 |
| Notícias econômicas, esportivas, políticas e de premiações | 27, 57, 62, 64 |
| Previsão do tempo comum | 13, 30 |
| Conteúdo publicitário ("especial publicitário") | 33, 35 **[A DECIDIR: a 35 relata aumento real de casos]** |

---

## 6. Zonas cinzentas **[A DECIDIR]**

Casos em que a regra ainda não está clara. 

| # | Caso | Pergunta | Proposta inicial |
|---|---|---|---|
| Z1 | Avó envenena a neta com bolo (linhas 9–11) | Crime intencional e individual é evento de saúde pública? (Intoxicação exógena está na lista de agravos.) | Não relevante, salvo se o texto apontar risco a outras pessoas (ex.: venda ilegal de agrotóxico). |
| Z2 | Adolescente morre após passar mal, causa desconhecida (linhas 7–8) | Morte individual sem causa definida | Inconclusiva, com a incerteza "causa não informada". |
| Z3 | Exames descartam botulismo (linha 17) | A suspeita foi descartada: continua relevante? | Relevante (b) se ainda houver intoxicação alimentar investigada; não relevante se o caso foi totalmente esclarecido. |
| Z4 | Lago de Furnas baixo favorece mosquitos (linha 12); risco de esquistossomose na Pampulha (linha 26) | Condição de risco sem casos | Relevante (a) se houver indicador ou alerta de autoridade, como no caso de Divinópolis; senão, não relevante. |
| Z5 | Notícias de fora de MG (MT, BA, SP, PI…) | O escopo é só MG ou o Brasil todo? | Perguntar ao professor. As fontes da planilha são de MG, mas os links confirmados incluem a Bahia. |
| Z6 | Notícias antigas (surto de 2018 na linha 19; matéria de 2023 na linha 15) | A data de publicação importa? | Classificar pelo conteúdo e registrar "notícia antiga" nas incertezas; o filtro por data fica para o G1 ou G3. |
| Z7 | Queda de casos (linha 51) | Uma melhora conta como mudança de perfil? | Não relevante. |
| Z8 | Violência (feminicídios, linha 67) | Violência entra no escopo? | Não relevante. |
| Z9 | Gripe aviária mencionada em notícia econômica (linha 27) | Menção a uma epizootia em contexto econômico | Relevante (d) só se houver foco ou caso recente relatado. |
| Z10 | Certificado de país livre de sarampo que cita casos recentes em MG (linha 24) | Notícia positiva com menção secundária a casos | Não relevante, salvo se os casos forem o foco. |
| Z11 | Caso individual de erro médico (linha 41) | Desassistência individual conta? | Não relevante. |

---

## 7. Exemplos de referência

Classificação proposta para a primeira rodada de rotulagem. A coluna "CRIS" mostra o que a CRIS atual fez; as divergências são intencionais.

| Linha | Notícia (resumo) | CRIS | Proposta | Categoria | Motivo |
|---|---|---|---|---|---|
| 15 | Surto de mão-pé-boca em BH | Alerta de Surto | Relevante | a | Surto declarado, local definido |
| 31 | Caeté decreta emergência por febre maculosa | Alerta de Surto | Relevante | a | Óbitos e decreto de emergência |
| 34 | Sarampo em MT após cinco anos sem casos | Doença Inusitada | Relevante | c | Reaparecimento de doença (ver Z5) |
| 65 | Primeiro caso humano de febre amarela em Patos de Minas | Alerta Epidemiológico | Relevante | c (a) | Primeiro registro no município |
| 18 | Suspeita de botulismo notificada em MG | Alerta de Surto | Relevante | b | Suspeita de intoxicação alimentar |
| 60 | Anvisa proíbe café e suplementos | Risco de Produto | Relevante | b | Produto irregular com risco |
| 68 | Mortes por metanol em bebidas | Irregularidade | Relevante | b | Bebida adulterada com óbitos |
| 25 | Nova varíola em cachorro em Juiz de Fora | Alerta de Surto | Relevante | d | Zoonose em animal doméstico |
| 44 | Acidentes com escorpiões +40% em Passos | Doença Inusitada | Relevante | a | Aumento de agravo da lista |
| 7 | Adolescente morre após passar mal em acampamento | Caso Clínico Grave | Inconclusiva | — | Causa não informada (Z2) |
| 3 | Post do Instagram sobre Covid | Mídia Social | Inconclusiva | — | Sem texto extraível |
| 14 | Questão de concurso sobre DDA | Alerta de Surto | Não relevante | — | Não é notícia |
| 23 | Mudanças climáticas aumentam zika e dengue | Alerta de Surto | Não relevante | — | Estudo e projeção, sem evento |
| 13 | Frente fria e chuva forte | Alerta de Surto | Não relevante | — | Previsão comum (ver e) |
| 38 | Primeiro tratamento para Huntington | Doença Inusitada | Não relevante | — | Avanço de tratamento |
| 61 | Nova diretriz de colesterol | Alerta Epidemiológico | Não relevante | — | Diretriz clínica |
| 64 | Circuito Sesc de Corridas | Alerta Epidemiológico | Não relevante | — | Evento esportivo |
| 52 | Vacinação antirrábica em Feira de Santana | Epizootia | Não relevante | — | Campanha de rotina |
| 42 | Piauí sem transplantes há 20 anos | Desassistência | Não relevante | — | Carência estrutural, sem fato novo |

---

## 8. Como validar este documento

1. B e C rotulam **separadamente** as mesmas ~20 notícias usando este documento.
2. Comparar os rótulos. Cada divergência vira uma regra nova, um ajuste de regra ou uma linha na seção 6.
3. Repetir com outras ~20 notícias até as divergências ficarem raras.
4. Enviar ao professor (via líder) junto com as perguntas da seção 8.
5. Congelar a versão usada no prompt e registrar abaixo.

## 9. Histórico de versões

| Versão | Data | Mudança |
|---|---|---|
| 0.1 | 2026-11-16 | Rascunho inicial: princípios, procedimento, categorias a–f, zonas cinzentas e exemplos |
