# Grupo 3 - Interface e avaliação

O G3 responde a uma pergunta: **o LLM do G2 é bom em analisar notícias?** O código funciona como um corretor de prova:

1. As **notícias** do G1 são as questões.
2. O **LLM** do G2 responde. O módulo do G2 já existe (Qwen3 4B, via Ollama). Quando ele não está disponível, um **mock** (análise simulada por palavras-chave) responde no lugar, só para desenvolver e testar.
3. A **avaliação** corrige as respostas e dá as notas.

```
G1: notícias ──> executar.py ──> respostas.json ──┐
                 (mock ou LLM)                    ├─> avaliar.py ──> notas e erros
gabarito (feito por pessoas) ─────────────────────┘
                                                     comparar.py ──> rodada A x rodada B
```

Responder e corrigir são passos separados: dá para corrigir de novo sem rodar o LLM outra vez. Cada execução do `executar.py` é uma **rodada**.

## Situação

| Parte | Situação |
|---|---|
| Q1. Classificação, Q2. extração, Q3. fundamentação, Q4. comparação | Código pronto |
| Relatório automático (`relatorio.md`) | Pronto, menos as conclusões, que o grupo escreve |
| Interface web | Pronta, em HTML (não em Streamlit) |
| Resultados | Dependem do LLM do G2 e das referências do professor |

> **Só valem as rodadas reais do G2.** Rodadas do mock (modelo `mock-...`) não medem nenhum LLM, e a interface e o relatório avisam isso. O formato da análise foi confirmado com o G2 no PR #7 (nomes dos campos, classes, categorias e `metadados`).
>
> **O gabarito disponível é o do próprio G2** (45 notícias do conjunto de desenvolvimento, só classificação e categorias), não a referência do professor. Ele serve para iterar, e o G2 usou duas dessas notícias (D011 e D017) como base de exemplos do prompt v3.
>
> **Notícia sem texto** (`status_extracao = "falha"` ou texto vazio) não vai ao modelo: o G2 devolve `inconclusiva` sem chamá-lo. Por isso ela fica fora de Q1 a Q3 e da comparação, e aparece numa contagem à parte (`cobertura.sem_texto`, no resumo, no relatório e na tela Avaliação).
>
> Para medir a Q2, é preciso um gabarito com doença, local e data, que hoje não existe. Se o do professor não trouxer esses campos, o G3 terá que anotar algumas notícias, na tela Anotar da interface.

## Como rodar

Na raiz do repositório (só biblioteca padrão, Python 3.10+):

```
# 1. gerar as respostas (mock, sobre a amostra do G1)
python -m _gp3_interface_e_avaliacao.executar
python -m _gp3_interface_e_avaliacao.executar --falhas realistas    # com erros simulados

# 2. corrigir uma rodada
python -m _gp3_interface_e_avaliacao.avaliacao.avaliar --analises dados/gp3/analises/<rodada>.json --referencias <arquivo>

# 3. comparar rodadas
python -m _gp3_interface_e_avaliacao.avaliacao.comparar --analises <v1>.json <v2>.json --referencias <arquivo>

# 4. escrever o relatório
python -m _gp3_interface_e_avaliacao.avaliacao.relatorio --analises <rodada>.json --referencias <arquivo>

# 5. abrir a interface
python -m _gp3_interface_e_avaliacao.interface --referencias <arquivo>

# testes
python -m unittest discover -s _gp3_interface_e_avaliacao/testes -t .
```

Tudo é salvo em `dados/gp3/` (fora do git), e nada sobrescreve uma execução anterior.

## Organização do código

| Arquivo | Papel |
|---|---|
| **Gerar as respostas** | |
| `contrato.py` | Campos, classes e categorias da análise |
| `mock/` | O LLM simulado |
| `analisador.py` | Troca o mock pelo LLM real |
| `executar.py` | Comando que gera uma rodada |
| **Traduzir o que vem dos outros grupos** | |
| `integracao/modelos.py` | As classes `Noticia`, `Analise` e `Referencia`, usadas no resto do G3 |
| `integracao/grupo1.py`, `grupo2.py`, `referencias.py` | Um tradutor por fornecedor |
| `integracao/leitura.py` | Abre JSON, CSV e Excel |
| **Corrigir** | |
| `avaliacao/alinhamento.py` | Junta notícia, análise e referência, pelo id ou pelo link |
| `avaliacao/classificacao.py` | Q1: o LLM acertou a classe? |
| `avaliacao/extracao.py`, `sinonimos.py` | Q2: tirou as informações certas? |
| `avaliacao/fundamentacao.py` | Q3: inventou alguma coisa? |
| `avaliacao/comparar.py` | Q4: qual modelo ou prompt é melhor? |
| `avaliacao/texto.py` | Padroniza textos antes de comparar |
| `avaliacao/avaliar.py` | Comando que roda Q1, Q2 e Q3 |
| `avaliacao/relatorio.py` | Comando que escreve o relatório |
| **Mostrar** | |
| `interface/servidor.py` | O servidor web |
| `interface/dados.py` | O que cada tela mostra |
| `interface/estatico/` | As telas (HTML, CSS e JavaScript) |
| `integracao/coleta.py` | Busca a notícia de um link, com o código do G1 |

## Interface

```
python -m _gp3_interface_e_avaliacao.interface
```

Abre em `http://localhost:8000`. Antes, é preciso gerar pelo menos uma rodada com o `executar.py`.

| Tela | O que faz |
|---|---|
| Notícias | As notícias analisadas de um dia, uma semana, um mês, um ano ou das datas escolhidas, com filtros de classe, site e busca. Abre no mês mais recente, com todas |
| Detalhe | Mostra a análise ao lado do texto, com os trechos citados destacados, e passa para a notícia anterior ou a próxima da lista. Quem lê confirma a análise ou corrige os campos, e a notícia passa a constar como revisada |
| Desempenho | Compara o que a IA disse com o que foi respondido nas revisões: acertos por classe, precisão, revocação e F1, acertos por período, informações mais corrigidas e a lista de erros |

- **Opções:** `--analises` (pasta das análises; padrão: `dados/gp2/analises_diarias`, as análises diárias do pipeline), `--referencias` (gabarito), `--noticias` (arquivo ou pasta do G1), `--analisador gp2 --alvo modulo:funcao` (quem analisa os links), `--porta`, `--sem-navegador`.
- **De onde vêm as notícias:** sem `--noticias`, das amostras do G1 e de tudo o que há em `dados/rss`, `dados/api_wordpress` e `dados/sitemap`. Coletas e rodadas novas aparecem ao recarregar a página. O rodapé da lista diz quantas notícias ainda não foram analisadas.
- **Várias rodadas:** a tela Notícias junta todas. Se uma notícia tiver mais de uma análise, vale a da rodada mais nova; as do mock só aparecem se não houver nenhuma de verdade.
- **Período:** as setas dos dois lados do gráfico (ou as do teclado) vão para o período anterior e o seguinte que têm notícia. Clicar no nome do período ou em "Escolher datas" abre o calendário, que marca os dias com notícia. A semana vai de domingo a sábado e mostra o número da semana epidemiológica.
- **Gráfico:** clicar em um dia mostra só as notícias dele; arrastar escolhe vários; clicar no vazio ou apertar Esc desfaz. O número de colunas é limitado (dias até 45 dias, depois semanas, meses e anos), para as datas nunca se sobreporem.
- **Lista de anotação:** sem `--noticias`, é a da amostra `rss_g1_zona_da_mata_2026-11-25.json`, para ser a mesma em todos os computadores.
- **No celular:** abrir com `--rede`, que mostra o endereço. O celular precisa estar na mesma rede. Não há senha: quem estiver na rede também consegue abrir, então só usar em rede de confiança.
- **Revisões:** a confirmação ou a correção feita na tela da notícia fica em `dados/gp3/revisoes.csv`, com a resposta certa, o que foi corrigido, a rodada e o modelo. O que a pessoa corrigiu vale na lista. Não entra no gabarito, porque quem responde ali já viu a resposta do modelo; a tela Desempenho usa só essas respostas. O arquivo tem as colunas do gabarito e também serve em `--referencias`.
- **Desempenho:** a conta usa todas as notícias revisadas, de qualquer data. A revocação só aparece depois que alguém revisar notícias que a IA deu como não relevantes: sem elas, não dá para saber o que a IA deixou passar.
- **Telas fora do menu:** Analisar link, Avaliação, Comparação e Anotar saíram do menu, e o código delas continua no projeto. As métricas por gabarito seguem disponíveis nos comandos `avaliar`, `comparar` e `relatorio`.
- **Julgamentos:** o que a revisão diz da explicação do modelo fica em `dados/gp3/julgamentos/<rodada>.csv`, que o `avaliar.py` aceita em `--julgamentos`.
- **Eventos:** o link "Julgar os eventos", na Avaliação, mostra lado a lado o evento do gabarito e o do modelo. As respostas ficam em `dados/gp3/julgamentos_eventos/<rodada>__<gabarito>.csv`, que o `avaliar.py` aceita em `--julgamentos-eventos`. Se o gabarito ou a resposta do modelo mudar, o julgamento antigo deixa de valer.
- **Anotações:** ficam em `dados/gp3/anotacoes.csv`, no [formato do G3](#referências-gabarito). A tela de Avaliação as usa quando a interface é aberta sem `--referencias`; nos outros comandos, usar `--referencias dados/gp3/anotacoes.csv`.
  - A tela não mostra a resposta do modelo, para não influenciar quem anota.
  - A ordem é sorteada, igual em todos os computadores: quem anotar só as primeiras já tem uma amostra.
  - Numa notícia não relevante basta a classe; os campos em branco ficam fora da conta.
  - A pasta `dados/` não vai para o git: para juntar o trabalho de várias pessoas, é preciso combinar quem anota o quê e unir os arquivos.
- **Analisar link** usa as bibliotecas do G1: `pip install -r _gp1_coleta/requirements.txt`. Sem elas, o resto funciona e o texto pode ser colado.
- **Sem internet**, muda só a fonte das letras.

## Mock da análise do LLM

Enquanto o módulo do Grupo 2 não fica pronto, o G3 usa um analisador simulado próprio (mock), que devolve análises no formato que o G2 definiu nos prompts. Assim a interface e a avaliação andam em paralelo.

As análises vão para `dados/gp3/analises/<analisador>_<data>.json`, exatamente como o analisador devolveu.

### Como o código se protege de mudanças do G2

O formato do G2 ainda pode mudar (categoria "outros", campos novos, nomes). Por isso o código é dividido em camadas:

| Arquivo | Papel | Quando mexer |
|---|---|---|
| `integracao/` | Camada entre o G3 e os outros grupos (ver abaixo). Um arquivo por fornecedor, o único que conhece o formato dele. | Quando um grupo renomear um campo ou mudar o formato do arquivo. |
| `contrato.py` | Nomes dos campos, classes e categorias usados pelo G3. `normalizar()` aceita pequenas variações (campo ausente, texto em vez de lista, maiúsculas) e registra os problemas em `_problemas`, em vez de quebrar. | Quando surgir ou sumir um campo, classe ou categoria. |
| `analisador.py` | Ponto de troca: `obter_analisador("mock")` ou `obter_analisador("gp2", alvo="modulo:funcao")`. Aceita do G2 uma função, uma classe com `analisar`, JSON em texto ou objeto pydantic. Um erro numa notícia não para o lote. | Só se o G2 entregar algo muito diferente de "recebe notícia, devolve dict". |
| `mock/` | O analisador simulado. As regras de palavras-chave ficam em `mock/regras.py`, separadas da lógica. | Para ajustar o comportamento do mock. |
| `executar.py` | Linha de comando: lê notícias do G1, roda o analisador e salva. | — |

Interface e avaliação devem **sempre** ler os dados por `integracao/` e usar as classes `Noticia`, `Analise` e `Referencia`, nunca os dicionários dos outros grupos:

| Arquivo | Converte | De onde vem |
|---|---|---|
| `integracao/grupo1.py` | notícia do G1 -> `Noticia` | JSON da coleta |
| `integracao/grupo2.py` | análise do G2 -> `Analise` | JSON salvo pelo `executar.py` |
| `integracao/referencias.py` | gabarito -> `Referencia` | CSV do G3, planilha de rotulagem do G2 e, no futuro, o arquivo do professor |

Exemplo: se o G2 trocar `classificacao` por `resultado.classe`, basta mudar uma linha do `MAPA` em `grupo2.py` (`"classificacao": "resultado.classe"`). O mock e as rodadas antigas continuam funcionando. Se o formato mudar sem que o `MAPA` mude, a leitura para com uma mensagem dizendo qual arquivo ajustar (no caso do id) ou a avaliação mostra o problema em "com problema de formato" (nos outros campos do G2). No G1, se sumir um campo ou surgir um `status_extracao` desconhecido, a leitura para e diz o que mudou.

**Alarmes de mudança.** Dois testes falham se outro grupo mudar o formato, e mostram a diferença. O GitHub roda todos os testes a cada PR e a cada merge na `main` (`.github/workflows/testes.yml`), então o alarme aparece no próprio PR.

- **G1:** `test_codigo_do_g1_bate_com_o_mapa` compara o `MAPA` com os campos e status de `_gp1_coleta/comum/noticia.py`.
- **G2:** o teste `test_prompts_do_gp2_batem_com_o_contrato` lê o bloco "FORMATO DA RESPOSTA" de cada `_gp2_analise_llm/prompts/*/sistema.txt`, traduz pelo `MAPA` e compara com o `contrato.py`.

**Troca pelo módulo real.** Quando o G2 entregar o módulo, não é preciso mudar código do G3:

```
python -m _gp3_interface_e_avaliacao.executar --analisador gp2 --alvo <modulo>:<funcao>
# ou: GP3_ANALISADOR=<modulo>:<funcao> python -m _gp3_interface_e_avaliacao.executar
```

### O que o mock faz

- **Regras simples por palavras-chave**, inspiradas nos critérios v0.2 do G2: clima sem dano e violência no título viram `nao_relevante`; termos de uma categoria viram `potencialmente_relevante`; termos de saúde sem categoria viram `inconclusiva`. O mock **não** é um bom classificador e não deve ser avaliado como tal. Na amostra do G1, a distribuição é de 74 não relevantes, 13 relevantes e 8 inconclusivas, com erros óbvios. Isso é bom para testar a análise de erros.
- **Cópia literal:** evidências, doenças e locais são trechos exatos do texto, como o G2 pede ao LLM.
- **Determinístico:** a mesma notícia com a mesma `--semente` dá a mesma saída.
- **Notícia sem texto** (`status_extracao = "falha"`) vira `inconclusiva` com a incerteza "texto não extraído", como o G2 definiu.
- **Falhas injetáveis** (`--falhas realistas`: 10% de evidência inventada, 5% de erro de formato e 10% de classe trocada). Elas servem para conferir se a validação e as métricas do G3 detectam os problemas. As falhas injetadas ficam registradas em `metadados.falhas_injetadas`, campo que só existe no mock.

### Saída (uma por notícia)

`id_noticia`, os 9 campos do LLM na ordem do prompt do G2 (`evento`, `evidencias`, `doenca_agravo`, `localidade`, `data_evento`, `incertezas`, `categorias`, `justificativa`, `classificacao`) e `metadados` (`modelo`, `versao_prompt`, `data_hora`, `tempo_inferencia_s`, `erro_formato`).

### Pontos a confirmar com o G2

Confirmado pelo G2 (PR #7): nomes dos campos, `id_noticia`, classes e categorias (a categoria "outros" não entra) e os subcampos de `metadados`. O módulo do G2 tem `analisar(noticia, modelo=None, versao_prompt=None)`, que o `analisador.py` chama só com a notícia. O G3 lê `data_hora` e `erro_formato` dos metadados, e `erro_formato` entra na comparação de rodadas.

Ainda em aberto: a categoria "outros", se o professor pedir (basta acrescentar em `CATEGORIAS` e `ROTULOS_CATEGORIA`).

## Avaliação

O `avaliar.py` só lê arquivos; não roda o LLM.

Salva `metricas.json` e as planilhas `erros.csv`, `extracao.csv` e `fundamentacao.csv` (abrem no Excel) em `dados/gp3/avaliacao/`. Mede a classificação (Q1), a extração (Q2) e a fundamentação (Q3). Sem `--referencias`, mede só a fundamentação, que não precisa de gabarito.

### Referências (gabarito)

- **CSV do G3:** tem as colunas `id_noticia`, `link`, `classificacao`, `categorias`, `doenca_agravo`, `localidade`, `data_evento`, `evento`. Basta ter o id ou o link. Vários valores numa célula são separados por `|`; em `data_evento` e `evento`, são alternativas aceitas. Célula vazia é "não anotado" e fica fora da conta; `NENHUM` é "a notícia não traz a informação".
- **Planilha de rotulagem do G2** (`.xlsx`): também é aceita, usando só as notícias em que B e C deram a mesma classe. Serve para testes, não substitui as referências do professor.

### Classificação

- **Precisão:** das que o LLM chamou de relevantes, quantas eram. **Recall:** das relevantes, quantas ele achou. **F1:** resume as duas. O recall das relevantes é o mais importante, porque perder um surto é pior que um alarme falso.
- **Resposta inválida do LLM** conta como erro.
- **Recall de triagem:** entre as notícias relevantes, quantas o LLM marcou como relevantes **ou** inconclusivas, isto é, quantas chegariam a uma pessoa.

### Extração

Compara cada campo com a referência, só nas notícias em que aquele campo foi anotado.

| Campo | Como compara |
|---|---|
| `doenca_agravo`, `localidade`, `categorias` | valor a valor: o que o LLM acertou, o que faltou e o que sobrou |
| `data_evento` | uma resposta só; "15/11" e "15 de novembro" são iguais, e "nesta segunda-feira" e "segunda" também |
| `evento` | texto livre: se a referência e o LLM têm resposta, uma pessoa julga |

- **Acurácia:** em quantas notícias o campo inteiro está certo. **Precisão:** do que o LLM extraiu, quanto está certo. **Recall:** do que devia extrair, quanto ele achou.
- Maiúsculas, acentos e pontuação não contam, e "Viçosa/MG" é igual a "Viçosa". Nomes diferentes da mesma doença ficam em `avaliacao/sinonimos.py`, que deve ser completado a partir dos erros que são só diferença de nome.
- **Evento:** na `extracao.csv`, preencher a coluna `julgamento` das linhas `a_julgar` com `correto`, `parcial` ou `incorreto` e rodar de novo com `--julgamentos-eventos <planilha>` (e as mesmas referências). Também dá para julgar na interface.

**Ao anotar a referência:** escrever a data como está na notícia, sem converter "nesta segunda-feira" em dia do mês, porque o prompt do G2 pede a cópia. Se a notícia traz as duas formas, colocar ambas, separadas por `|`.

### Fundamentação

Feita sobre todas as análises da rodada, em três partes:

1. **Evidências** (automática). Cada trecho é procurado na notícia, sem diferenciar maiúsculas, espaços e tipo de aspas:

   | Situação | Significado |
   |---|---|
   | `literal` | cópia exata do texto, como o prompt pede |
   | `no_titulo` | cópia exata, mas do título |
   | `aproximada` | pelo menos 80% de semelhança com um trecho e os mesmos números: paráfrase ou cópia com erro |
   | `nao_encontrada` | nada parecido: provável invenção |

   Também são contadas as análises relevantes ou inconclusivas sem nenhuma evidência.
2. **Doença, local e data** (automática). Lista os valores que não aparecem na notícia. É um alerta, não um erro certo: "Viçosa/MG" é acusado se o texto diz só "Viçosa".
3. **Justificativa** (por uma pessoa). Abrir a `fundamentacao.csv`, ler o texto e preencher a coluna `julgamento`:
   - `sustentada`: tudo o que a justificativa afirma está no texto;
   - `parcial`: parte está no texto, e parte não está ou é exagerada;
   - `nao_sustentada`: o principal não está no texto ou o contradiz.

   Julgar se a justificativa é apoiada pelo texto, **não** se a classificação está certa. Dentro de cada classe as linhas já estão sorteadas: para julgar só uma amostra, pegar as primeiras de cada classe. Depois, rodar de novo com `--julgamentos <caminho da planilha preenchida>`. A planilha só vale para a rodada que a gerou.

Uma evidência literal não garante que ela sustente a conclusão. Por isso as partes 1 e 3 são relatadas separadas.

### Comparação entre rodadas

Compara modelos ou prompts (Q4). A primeira rodada é a base:

```
python -m _gp3_interface_e_avaliacao.avaliacao.comparar --analises <v1>.json <v2>.json --referencias <arquivo> --nomes v1 v2
```

Salva em `dados/gp3/comparacao/`: `comparacao.csv` (as métricas lado a lado), `diferencas.csv` (notícias em que as rodadas deram classes diferentes) e `comparacao.json`. Para incluir os julgamentos manuais, usar `--julgamentos` e `--julgamentos-eventos` com as planilhas preenchidas; o programa descobre de qual rodada é cada uma.

- **Mudar uma coisa por vez:** para comparar prompts, usar o mesmo modelo; para comparar modelos, o mesmo prompt.
- **Só entram as notícias analisadas por todas as rodadas.** Análise com erro do LLM entra e conta como erro.
- **Cuidado com conjuntos pequenos:** com 12 notícias, cada acerto vale 8 pontos percentuais. Olhar a linha "passou a acertar / a errar" antes de dizer que um prompt é melhor.
- **Justificativas julgadas:** a comparação só é justa se a quantidade e a escolha das notícias julgadas forem parecidas entre as rodadas.

### Relatório

Junta as quatro questões num documento, com exemplos de cada tipo de erro e as limitações:

```
python -m _gp3_interface_e_avaliacao.avaliacao.relatorio --analises <v1>.json <v2>.json --referencias <arquivo> --nomes v1 v2
```

Salva o `relatorio.md` e as planilhas em `dados/gp3/relatorio/`. A primeira rodada é avaliada em detalhe; as outras são opcionais e entram só na Q4.

- **Julgamentos:** os das justificativas feitos na interface entram sozinhos. Se `--julgamentos` for usado, valem só as planilhas indicadas. Os dos eventos precisam de `--julgamentos-eventos`.
- **Margem:** as proporções da Q1 trazem um intervalo de confiança de 95% (Wilson), para não tirar conclusões de poucas notícias.
- **Conclusões:** ficam em branco, com sugestões do que discutir, porque dependem de ler os erros. Como cada execução cria uma pasta nova, o que o grupo escrever não se perde.
