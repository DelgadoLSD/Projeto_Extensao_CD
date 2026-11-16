# Grupo 2 - LLM e análise textual

Configuração do modelo, engenharia de prompts, classificação de relevância e extração estruturada de informações.

Segundo a proposta, a análise de cada notícia deve conter no mínimo: classificação (potencialmente relevante, não relevante ou inconclusiva), evento identificado, doença ou agravo, localidade e data quando mencionados, justificativa com trechos do texto e registro de incertezas. A saída deve ter formato estruturado.

Entregas: módulo de análise com LLM; resultados estruturados (entrada do Grupo 3). A proposta sugere fornecer cedo uma função simulada com o formato combinado, para o Grupo 3 trabalhar em paralelo.

Este documento organiza o trabalho do grupo. Tudo aqui é **proposta inicial**, a ser ajustada nas reuniões do grupo e com os outros grupos.

---

## 1. O que o grupo precisa entregar

| # | Entrega | Para quem | Quando (semana) |
|---|---|---|---|
| E1 | Formato de saída do LLM (campos, tipos, valores permitidos), acordado com G1 e G3 | G1, G3 | 1 |
| E2 | Função simulada (*mock*) que recebe uma notícia no formato do G1 e devolve uma análise falsa no formato E1 | G3 | 1 (no máximo no início da 2) |
| E3 | Definição escrita do que é "notícia relevante para a vigilância" (critérios de classificação) | todos, professor | 2 |
| E4 | Modelo escolhido e rodando (local ou API), com justificativa da escolha | — | 2 |
| E5 | Prompts versionados: pelo menos um simples e um com critérios e exemplos | — | 2–3 |
| E6 | Módulo de análise real, com a mesma interface da função simulada (o G3 só troca uma pela outra) | G3 | 3 (integração na 4) |
| E7 | Resultados estruturados para todo o conjunto de notícias do G1, guardando a versão do modelo e do prompt usados | G3 | 4–5 |
| E8 | Documentação do módulo e seção do relatório final sobre modelo, prompts e limitações | relatório | 6 |

---

## 2. Pontos de partida no material do professor

Antes de escrever prompts, vale ler com atenção os arquivos em [`docs/material_professor/`](../docs/material_professor/):

- **`resumo_das_noticias_identificadas.xlsx`**: 68 notícias já analisadas pela CRIS atual, com as colunas `Classificacao`, `Resumo_IA`, `Justificativa_IA` e `Territorio`. As justificativas citam **critérios de relevância** que podem servir de base para a nossa definição (E3):
  - a) Alterações do Perfil Epidemiológico
  - b) Irregularidades de Produtos/Serviços
  - c) Doenças Inusitadas ou Desconhecidas
  - d) Epizootias
  - e) Desastres
  - f) Desassistência

  Também há erros claros da IA atual, que servem como exemplos negativos e casos de teste: previsão de frente fria classificada como "Alerta de Surto", página de questão de concurso (Passei Direto) tratada como notícia, e `Territorio` quase sempre preenchido como "Minas Gerais, MG, Belo Horizonte", mesmo quando a notícia é de outro lugar.
- **`variaveis_e_doencas_buscadas.xlsx`**: lista de cerca de 100 doenças e agravos de interesse. Pode ser usada como vocabulário de referência para o campo "doença ou agravo" e incluída no prompt.
- **`exemplos_visuais/`**: alertas no formato da CRIS atual (categoria, título, resumo, local, fonte, data). Mostram o que o usuário final espera ver. Uma notícia de alerta de chuvas aparece como "ALERTA CIEVS | DESASTRES", ou seja, desastres climáticos contam como relevantes.
- **`exemplos_de_links_confirmados.txt`**: três links de exemplo (um sobre dengue, um sobre previsão do tempo e um do Instagram).

**Pergunta para o professor (via líder):** as referências que ele vai fornecer seguirão as categorias a–f acima? Se sim, convém que a saída do LLM traga também a categoria, além da classificação em três níveis exigida pela proposta.

---

## 3. Proposta de formato de saída (rascunho para E1)

Uma análise por notícia. Os campos abaixo cobrem o mínimo da proposta, mais o que facilita a avaliação do G3 e os experimentos (Q4).

| Campo | Conteúdo | Observação |
|---|---|---|
| `id_noticia` | identificador vindo do G1 | chave para juntar com a notícia e com a referência |
| `classificacao` | `potencialmente_relevante` / `nao_relevante` / `inconclusiva` | valores fixos |
| `categoria` | uma das categorias a–f, ou vazio | confirmar com o professor |
| `evento` | descrição curta do evento | vazio se não houver |
| `doenca_agravo` | lista; usar nomes da lista do professor quando possível | |
| `localidade` | município / UF **mencionados no texto** | nunca inferir; vazio se ausente |
| `data_evento` | data mencionada no texto | diferente da data de publicação (que vem do G1) |
| `justificativa` | explicação da classificação | |
| `evidencias` | lista de trechos **copiados literalmente** da notícia | permite checar a fundamentação (Q3) |
| `incertezas` | o que falta ou é ambíguo | |
| `metadados` | modelo, versão do prompt, data/hora, tempo de inferência, se houve erro de formato | essencial para comparar experimentos |

A entrada esperada do G1 é: `id`, `titulo`, `texto`, `data_publicacao`, `fonte`, `link` (e algum indicador de falha na extração). O módulo do G2 deve tratar notícias sem texto, por exemplo devolvendo `inconclusiva` com a incerteza "texto não extraído", sem chamar o LLM.

---

## 4. Divisão do trabalho

O trabalho se divide em três frentes que andam em paralelo e se encontram nos prompts e nos testes. Cada frente tem um responsável, mas as revisões são cruzadas (ver seção 6).

### Integrante A: Modelo e infraestrutura

Responsável por **fazer o LLM rodar** e por **garantir que a saída tenha sempre o formato combinado**.

- Levantar os recursos disponíveis (GPU, RAM, máquinas do DPI/UFV, Colab) e decidir entre execução local e API.
- Testar 2 ou 3 modelos candidatos, abertos e com bom desempenho em português, comparando qualidade em poucas notícias, tempo por notícia, memória e capacidade de gerar JSON válido.
- Configurar a geração com saída estruturada (modo JSON ou gramática do *runtime*) e temperatura baixa, para ter resultados reprodutíveis.
- Implementar a **função simulada (E2) na semana 1** e, depois, o módulo real com a mesma interface (E6).
- Validar a saída: checar o esquema, tentar de novo ou marcar como erro quando o JSON vier inválido, e guardar os metadados.
- Processar o conjunto completo em lote, com cache para não reprocessar o que já foi analisado (E7).

### Integrante B: Prompts e critérios de relevância

Responsável pelo **conteúdo** da análise: o que o modelo deve considerar relevante e como explicar isso a ele.

- Redigir a definição de relevância (E3) a partir dos critérios a–f e da proposta, deixando claro que **relevante ≠ surto confirmado**. Validar com o professor.
- Escrever as versões de prompt, numeradas e guardadas no repositório (E5):
  - `v1`: prompt simples (só a tarefa e o formato);
  - `v2`: com definição dos critérios e das categorias;
  - `v3`: `v2` com exemplos (*few-shot*), incluindo exemplos negativos, como os erros da CRIS atual.
- Definir regras de extração: não inventar localidade nem data, copiar trechos literalmente e preencher as incertezas.
- Acompanhar os erros encontrados pelo integrante C e ajustar os prompts.

### Integrante C: Conjunto de desenvolvimento e qualidade

Responsável por **medir se as mudanças melhoram ou pioram** a análise, antes de entregar ao G3.

- Montar um **conjunto de desenvolvimento** pequeno (30 a 50 notícias), rotulado pelo próprio grupo segundo E3, a partir da planilha do professor e das primeiras coletas do G1. Incluir casos fáceis, difíceis e "pegadinhas" (clima, campanhas de vacinação, matérias genéricas sobre doenças, notícias de fora de MG).
- Criar checagens automáticas simples da saída:
  - os trechos em `evidencias` aparecem de fato no texto (fundamentação, Q3);
  - os campos obrigatórios estão preenchidos e os valores são válidos;
  - a localidade extraída é mencionada no texto.
- Rodar cada combinação de modelo e prompt no conjunto de desenvolvimento e registrar os resultados numa tabela simples (acertos, erros de formato, tempo), para apoiar as escolhas de A e B (Q4).
- Escrever a documentação do módulo e a seção do relatório (E8), com apoio de A e B.

> **Separação em relação ao G3:** a avaliação do integrante C é **interna**, feita para iterar rápido com rótulos do próprio grupo. A avaliação oficial, com as referências do professor, métricas e análise de erros, é do G3. Convém combinar com o G3 que as checagens de C (por exemplo, a de evidências literais) possam ser reaproveitadas por eles.

### Liderança

Um dos três é o líder (sugestão: quem ficar com a frente A, por ser o ponto de contato com G1 e G3 sobre formatos). O líder:

- representa o grupo na definição dos formatos (semana 1) e nas reuniões com o professor;
- leva as perguntas em aberto ao professor (seção 7);
- acompanha o andamento das entregas da seção 1.

---

## 5. Cronograma do grupo

| Semana | A: modelo e infra | B: prompts e critérios | C: dados de dev e qualidade |
|---|---|---|---|
| 1 | Levantar a infraestrutura; definir E1 com G1/G3; **entregar o mock (E2)** | Estudar a planilha do professor; primeiro rascunho dos critérios | Escolher as notícias do conjunto de dev; esboçar o guia de rotulagem |
| 2 | Testar modelos candidatos; escolher o modelo (E4) | Fechar os critérios (E3); prompts `v1` e `v2` | Rotular o conjunto de dev (com B); checagens automáticas |
| 3 | Módulo real (E6) com validação e metadados | Prompt `v3` (*few-shot*); ajustes a partir dos erros | Rodar a comparação v1 × v2 × v3 (e modelos, se houver dois) |
| 4 | **Integração** com G1 (entrada real) e G3 (troca do mock); processamento em lote | Ajustes finais de prompt; congelar a versão principal | Testes de ponta a ponta; registrar os erros recorrentes |
| 5 | Gerar os resultados finais (E7) para a avaliação do G3 | Apoiar o G3 na análise de erros (por que o modelo errou?) | Consolidar os resultados dos experimentos internos |
| 6 | Instruções de execução; limpeza | Documentar critérios e prompts | Documentação e seção do relatório (E8); apresentação |

**Marco crítico:** o mock (E2) na semana 1. Sem ele, o G3 fica bloqueado.

---

## 6. Forma de trabalho

- **Branches e PRs:** a branch do grupo é a `gp2`. Cada tarefa ganha uma branch própria criada a partir da `gp2`, com o prefixo `gp2-` (ex.: `gp2-mock`, `gp2-prompt-v2`, `gp2-conjunto-dev`). A tarefa volta para a `gp2` por PR, revisado por **outro integrante do grupo**. Quando houver uma versão estável, a `gp2` vai para a `main` por PR. Mudanças no formato de saída precisam também de aprovação de alguém do G3.
- **Prompts versionados:** prompts ficam em arquivos próprios, com número de versão, e nunca são sobrescritos. Cada resultado registra qual versão gerou aquela saída.
- **Formato de saída congelado:** depois de acordado (E1), o formato só muda com aviso aos outros grupos.
- **Sem segredos no repositório:** chaves de API em `.env` (já ignorado); pesos de modelos fora do git.
- **Reunião curta semanal do grupo:** o que cada um fez, o que vem a seguir e o que está bloqueado. As decisões tomadas vão para a seção 8 deste arquivo.

Sugestão de organização da pasta (a confirmar quando começar o código):

```
_gp2_analise_llm/
├── README.md          este arquivo
├── prompts/           v1, v2, v3... (texto dos prompts)
├── criterios/         definição de relevância, guia de rotulagem
├── modulo/            código do módulo (mock + real)
├── experimentos/      configurações e resultados dos testes internos
└── notebooks/         explorações
```

---

## 7. Decisões em aberto

- [ ] Formato exato de entrada (com o G1) e de saída (com o G3)
- [ ] Incluir ou não a categoria a–f na saída (pergunta ao professor)
- [ ] Execução local ou via API; qual máquina
- [ ] Modelo principal (e um segundo, se houver recursos, para o experimento 3)
- [ ] Definição final de "relevante", "não relevante" e "inconclusiva"
- [ ] Tratamento de posts de redes sociais (Instagram), que podem não ter texto extraível
- [ ] Notícias de fora de MG: são relevantes? (a planilha tem casos de MT e BA)
- [ ] Quem é o líder e quem fica com cada frente

## 8. Riscos

| Risco | Mitigação |
|---|---|
| Modelo local lento ou pesado demais para as máquinas disponíveis | Testar cedo (semana 2); ter um modelo menor ou uma API como plano B |
| Saída com JSON inválido | Saída estruturada/gramática, validação e nova tentativa; contabilizar a taxa de falhas |
| Modelo inventa localidade, data ou trechos | Regras explícitas no prompt; checagem automática de evidências literais |
| Referências do professor chegam tarde | Conjunto de desenvolvimento próprio permite iterar sem elas |
| G1 atrasa a entrega das notícias | Usar os títulos e resumos da planilha do professor e alguns textos copiados manualmente como entrada provisória |

## 9. Registro de decisões

| Data | Decisão | Quem |
|---|---|---|
| | | |
