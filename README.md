# CRIS: Análise de Notícias para Vigilância Baseada em Eventos com LLMs

Projeto de extensão da disciplina INF 372 - Tópicos Especiais em Extensão II (Ciência de Dados), UFV.

A proposta completa e o material disponibilizado pelo professor estão em [`docs/`](docs/).

## Sobre o projeto

A Vigilância Baseada em Eventos em Saúde Pública busca identificar informações que possam indicar eventos relevantes para a saúde da população. Notícias de portais jornalísticos podem conter indícios de surtos, aumento de casos de doenças, contaminações e emergências sanitárias que merecem investigação por profissionais de vigilância.

O objetivo é desenvolver e avaliar um protótipo baseado em um LLM, preferencialmente executado localmente, que receba links de notícias, extraia o texto e produza para cada notícia uma análise estruturada contendo:

- classificação de relevância: potencialmente relevante, não relevante ou inconclusiva;
- evento identificado;
- doença ou agravo, localidade e data, quando mencionados no texto;
- justificativa da classificação, com os trechos da notícia que a sustentam;
- incertezas: informações ausentes, ambiguidades ou limitações.

Os resultados devem ser apresentados em uma interface simples e comparados com referências que o professor vai fornecer posteriormente. O protótipo é uma ferramenta de apoio à análise humana, não um sistema de confirmação de surtos ou de emissão de alertas oficiais.

A proposta também sugere tratar o trabalho como uma avaliação experimental do uso de LLMs, guiada por quatro questões:

- Q1. Identificação: o LLM consegue identificar notícias relevantes para a vigilância?
- Q2. Extração: o modelo extrai corretamente as informações que caracterizam o evento?
- Q3. Fundamentação: as justificativas são sustentadas pelo conteúdo da notícia?
- Q4. Robustez: como o desempenho varia conforme o modelo, o prompt e o tipo de notícia?

Não fazem parte do escopo obrigatório: treinar um modelo de linguagem, construir uma arquitetura RAG ou implantar uma plataforma operacional de vigilância.

## O que cada grupo faz

### Grupo 1 - Coleta e preparação dos dados ([`_gp1_coleta/`](_gp1_coleta/))

Implementar o processamento dos links, extrair o conteúdo das notícias, organizar os metadados (título, texto, data de publicação, fonte e link original) e fazer a análise exploratória. A coleta precisa lidar com páginas inacessíveis, conteúdo dinâmico e bloqueios de acesso, e pode ser restrita a alguns portais ou a links previamente selecionados.

Entregas: módulo de coleta e preparação textual; conjunto de notícias processadas.

### Grupo 2 - LLM e análise textual ([`_gp2_analise_llm/`](_gp2_analise_llm/))

Configurar o modelo, desenvolver os prompts e implementar a classificação de relevância e a extração estruturada das informações. A escolha do modelo deve levar em conta o desempenho em português, os recursos computacionais disponíveis, o tempo de inferência e a capacidade de gerar respostas estruturadas. A proposta sugere que o grupo forneça cedo uma função simulada, que retorne resultados no formato combinado, para o Grupo 3 poder trabalhar em paralelo.

Entregas: módulo de análise com LLM; resultados estruturados.

### Grupo 3 - Interface e avaliação ([`_gp3_interface_e_avaliacao/`](_gp3_interface_e_avaliacao/))

Desenvolver a interface (a proposta sugere Streamlit), comparar os resultados do LLM com as referências, calcular métricas (precisão, recall e F1 para a classificação; acurácia por campo para a extração) e analisar os erros: falsos positivos, falsos negativos, erros de extração e justificativas sem fundamento no texto.

Entregas: interface do protótipo; métricas e relatório de avaliação.

### Pontos em comum

- O formato dos dados trocados entre os grupos (notícia coletada e saída do LLM) deve ser definido em conjunto na primeira semana.
- Cada grupo terá um líder, responsável pela comunicação entre os integrantes e o professor.

## Cronograma sugerido na proposta

| Semana | Atividades |
|---|---|
| 1 | Definição do escopo, escolha do LLM, formatos de entrada e saída |
| 2 | Extração do conteúdo dos links, preparação dos dados, primeiros prompts |
| 3 | Análise com LLM: classificação e extração estruturada |
| 4 | Integração dos módulos, interface e testes funcionais |
| 5 | Comparação com as referências, métricas e análise dos erros |
| 6 | Finalização, documentação e apresentação |

## Entregáveis

1. Protótipo funcional
2. Módulo de análise textual
3. Interface de consulta
4. Avaliação experimental
5. Relatório final, incluindo a documentação técnica
6. Apresentação final

## Estrutura de pastas

| Pasta | Responsável | Conteúdo |
|---|---|---|
| [`_gp1_coleta/`](_gp1_coleta/) | Grupo 1 | Coleta dos links, extração e preparação do texto das notícias |
| [`_gp2_analise_llm/`](_gp2_analise_llm/) | Grupo 2 | Configuração do LLM, prompts, classificação e extração estruturada |
| [`_gp3_interface_e_avaliacao/`](_gp3_interface_e_avaliacao/) | Grupo 3 | Interface, métricas, comparação com as referências e análise de erros |
| [`dados/`](dados/) | Todos | Dados locais (não versionados por padrão) |
| [`docs/`](docs/) | Todos | Proposta, material do professor, decisões e relatório |

## Como trabalhar (sugestão, a confirmar no grupo)

- Cada grupo trabalha na sua pasta.
- Não fazer commit direto na `main`: criar uma branch para cada tarefa e abrir um pull request.
- Não versionar chaves de API (`.env`) nem arquivos de modelos.

## A definir em grupo

- Formato de entrada e saída dos dados
- LLM a ser utilizado e forma de execução (local ou API)
- Portais e fontes de notícias
- Versão do Python e dependências
- Líder de cada grupo
