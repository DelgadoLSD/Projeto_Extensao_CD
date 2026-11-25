# Grupo 1 - Coleta e preparação dos dados

Integrantes: Lucas, Hugo, Mari e Fernando.

Este documento registra o que o grupo decidiu sobre a coleta de notícias e o que cada integrante deve fazer na primeira etapa. Ele foi escrito para que quem não participou das discussões entenda o raciocínio e saiba por onde começar.

Os números citados vêm de testes feitos em 11/11/2026 com os sites da planilha de fontes do professor ([`docs/material_professor/possiveis_fontes_de_midias.xlsx`](../docs/material_professor/possiveis_fontes_de_midias.xlsx)). O volume de notícias muda de um dia para o outro, então tratem os números como ordem de grandeza.

## Resumo

- Vamos coletar, a cada 4 horas, as notícias mais recentes de sites jornalísticos de Minas Gerais escolhidos da planilha de fontes do professor. Redes sociais (Instagram, Facebook, YouTube) ficam de fora.
- Cada coleta tem três passos:
  1. descobrir os links das notícias novas de cada site;
  2. obter os dados de cada notícia (título, texto, data, fonte);
  3. filtrar as notícias que têm relação com saúde, para não mandar ao Grupo 2 mais notícias do que o LLM consegue analisar.
- Para descobrir os links, usaremos três recursos que os próprios sites oferecem: RSS, API do WordPress e sitemap de notícias. Assim não é preciso escrever um raspador de página para cada site.
- Para obter o texto, usaremos uma biblioteca de extração genérica (trafilatura), que funciona em qualquer site de notícias, sem LLM.
- Nesta primeira etapa, cada integrante implementa um método de descoberta e testa em um site piloto:

| Integrante | Método | Site piloto |
|---|---|---|
| Lucas | RSS | G1 Zona da Mata |
| Hugo | API do WordPress | Tribuna de Minas |
| Mari e Fernando | Sitemap de notícias | Estado de Minas |

O objetivo agora não é o pipeline completo. É ter cada método funcionando no seu site piloto e descobrir se o mesmo código serve para os outros sites do mesmo tipo.

## Conceitos básicos

**Descobrir links e extrair dados são problemas diferentes.** Descobrir é saber quais notícias novas um site publicou, ou seja, obter a lista de links. Extrair é, a partir de um link, obter o título, o texto e a data da notícia. Os três métodos abaixo resolvem a descoberta; a extração é a mesma para todos.

**RSS (feed).** Arquivo XML que muitos sites publicam com a lista das suas últimas notícias: link, título, data e, às vezes, o texto. Exemplo: `https://g1.globo.com/rss/g1/mg/zona-da-mata/`. Em Python, a biblioteca `feedparser` lê qualquer feed. Limitação: o feed guarda só as últimas N notícias (em muitos sites, 10).

**API do WordPress.** Boa parte dos sites de notícias pequenos e médios é feita em WordPress, que tem uma API pública no endereço `/wp-json/wp/v2/posts`. Com ela dá para pedir "todas as notícias publicadas depois de tal horário", e a resposta vem em JSON com link, data, título, categorias e o texto completo.

**Sitemap de notícias.** Arquivo XML que os sites publicam para o Google News, com as notícias dos últimos dias (normalmente 2): link, data e título. Não traz o texto. O endereço costuma aparecer no `robots.txt` do site, nas linhas que começam com `Sitemap:`, com nomes como `sitemap-news.xml` ou `news-sitemap.xml`.

**robots.txt.** Arquivo na raiz de cada site (ex.: `https://www.em.com.br/robots.txt`) que diz quais caminhos robôs podem acessar. A proposta pede para respeitarmos as condições de acesso dos sites, então só usamos um método num site se o robots.txt permitir. Em Python, usem a biblioteca `protego` para essa verificação. O módulo padrão `urllib.robotparser` não entende regras com curinga (`*` e `$`), que são comuns.

**trafilatura.** Biblioteca Python que recebe a página de uma notícia e separa o texto da matéria do resto (menu, propaganda, comentários), além de identificar título e data. Não precisa de código específico por site.

## Como chegamos a essas decisões

### Extração genérica, e não LLM nem um raspador por site

As primeiras ideias foram escrever um raspador para cada site escolhido ou usar um LLM para extrair o conteúdo das páginas. Antes, testamos a trafilatura nos 71 links do material do professor:

- no G1, ela trouxe texto completo, título e data em 53 de 53 notícias;
- as falhas foram em páginas sem texto de notícia: Instagram (exige login), páginas de vídeo do R7 e um site de questões de concurso;
- cada notícia levou cerca de 0,3 s para baixar e 0,15 s para extrair.

Usar um LLM para extrair não compensa:

- o HTML de uma notícia do G1 tem, na mediana, 1,1 milhão de caracteres, contra 3,9 mil do texto da matéria. Isso passa muito do que modelos gratuitos aceitam de uma vez. Para usar o LLM, seria preciso limpar o HTML antes, que é justamente o que a trafilatura já faz;
- o LLM pode resumir ou reescrever o texto, e o projeto depende do texto original: a questão Q3 verifica se as justificativas do Grupo 2 estão apoiadas no texto da notícia;
- o Grupo 2 já gasta uma chamada de LLM por notícia, e gastar outra na coleta dobraria o custo.

Um raspador por site também não compensa: cobre poucos sites, quebra quando o layout muda e a trafilatura já resolve a extração. Código específico por site só faria sentido para descobrir os links, e os três métodos abaixo tornam isso desnecessário na maioria dos sites.

### Os três métodos e qual usar em cada site

Testamos os 93 endereços da planilha, sem contar redes sociais e rádios sem site:

- 62 têm RSS funcionando;
- cerca de 40 têm a API do WordPress aberta;
- 23 têm sitemap de notícias;
- nenhum bloqueia a página inicial no robots.txt, mas 7 bloqueiam o acesso automatizado ao feed.

Para coletar de 4 em 4 horas, o mais importante é quantas horas de notícias cada método guarda. Se o site publica em 4 horas mais notícias do que o feed comporta, as mais antigas saem do feed antes da coleta seguinte e se perdem. Exemplos medidos: o feed do Estado de Minas cobre só 2,6 h, o da Tribuna de Minas 4,2 h, e os feeds regionais do G1 guardam 100 notícias, mais de uma semana.

Por isso, a regra para escolher o método de cada site é:

1. **API do WordPress**, se o site for WordPress e a API funcionar. É o método mais eficiente: uma requisição traz todas as notícias desde a última coleta, já com o texto completo, sem visitar a página de cada notícia, e não perde notícia por volume. O mesmo código serve para todos os sites WordPress.
2. **RSS**, se o feed guardar pelo menos 12 horas de notícias. É o método mais simples. As 12 horas (três vezes o intervalo) dão margem para recuperar uma coleta que falhe.
3. **Sitemap de notícias** nos demais casos. Guarda cerca de 2 dias, então também não perde notícia, mas só traz o link: o texto precisa ser extraído página por página.

Duas exceções apareceram nos testes. A API da Uai ignora os parâmetros e funciona como um feed de 10 itens, então a Uai foi para o sitemap. A API da Monte FM está aberta, mas não lista nenhum post, então ela foi para o RSS.

### Sites de cada método

Entre parênteses, o número de notícias publicadas nas 24 horas anteriores ao teste.

O robots.txt dos 53 sites destas listas foi conferido em 11/11/2026. Todos permitem o endereço do método escolhido e as páginas de notícia, e nenhum define intervalo mínimo entre acessos (crawl-delay).

- **API do WordPress (27 sites ativos):** BHAZ (38), Tribuna de Minas (34), Correio de Minas (27), De Fato Online (24), Portal Divinews (22), G37 (20), Onda Poços (18), Clube Notícia (15), Jornal Além Parayba (15), Fato Real (14), Muzambinho.com (13), Gazeta do Triângulo (13), Diário do Rio Doce (13), O Folha de Minas (12), Jornal Líder Notícias (11), Vertentes das Gerais (11), Poçoscom (8), Rádio Santana (7), Lafaiete Agora (7), Pousonet (6), Terra do Mandu (6), Jornal da Cidade (4), JP Agora (2), Mantena Online (2), Gazeta Machadense (1), Portal Rádio Aranãs (1), O Olhar (1).
- **RSS (16 sites ativos):** G1 Sul de Minas (11), G1 Zona da Mata (10), JC Notícias (10), Portal Gerais (10), G1 Triângulo Mineiro (9), Diário Tribuna (7), Barbacena Mais (6), G1 Vales de Minas (4), G1 Grande Minas (4), O Vigilante Online (4), Marcelo Lopes (4), Monte FM (4), Jornal da Savassi (3), Gazeta dos Vales (3), Itajubá Notícias (2), Jornal Agora de Além Paraíba (2).
- **Sitemap de notícias (10 sites):** O Tempo (485), Estado de Minas (224), Uai (66), Patos Online (33), Aki.uai (25), Correio Sudoeste (19), Portal VDL (17), Diário de Uberlândia (8), Gazeta de Araçuaí (5), Jornal Leopoldinense (4).

Ficaram de fora:

- 14 sites sem nenhum dos três métodos, como Hoje em Dia e Folha da Mata, que só dariam com raspagem da página;
- 9 sites fora do ar ou com erro;
- 9 sites sem nenhuma notícia nas 24 horas do teste;
- TV Alterosa e Barbacena Online, em que a descoberta funciona mas a extração não: na Alterosa a trafilatura pega o menu do site, e na Barbacena Online não vem texto;
- Agência Minas, site da Prefeitura de Mantena e Assoleste, por não serem veículos jornalísticos;
- Itatiaia e Primeiro a Saber, por decisão do grupo.

## O que cada um deve fazer nesta etapa

### Orientações para todos

**Ambiente.** Usem um ambiente virtual e instalem:

```
pip install requests feedparser beautifulsoup4 lxml trafilatura protego
```

A versão do Python do projeto ainda não foi definida.

**Boas práticas de acesso.**

- Os sites das listas já foram conferidos, mas o código deve checar o robots.txt sozinho, porque ele pode mudar e os sites novos precisam ser verificados. Se o site definir um crawl-delay, respeitar.
- O robots.txt a conferir é o do domínio onde a notícia está. Em alguns sites, o feed ou a API aponta para outro domínio: G37 (portalg37.com.br), Jornal da Cidade (jornaldacidadevalesdeminas.com), Gazeta dos Vales (guiacapelinha.com.br) e Jornal da Savassi (autoreview.jornalsavassi.com.br).
- Esperar pelo menos 1 segundo entre requisições ao mesmo site.
- Identificar o robô com um User-Agent próprio, por exemplo `Mozilla/5.0 (compatible; ColetaNoticiasAcademico/0.1)`.

**Extração do texto**, para quem precisa visitar a página da notícia:

```python
import trafilatura

html = trafilatura.fetch_url(link)
doc = trafilatura.bare_extraction(html, url=link, with_metadata=True) if html else None

if doc is None:
    ...  # registrar como falha (status_extracao = "falha")
else:
    print(doc.title, doc.date, doc.text[:200])
```

Sem `with_metadata=True`, título e data vêm vazios.

**Formato de saída.** Cada método deve produzir uma lista de notícias com os mesmos campos, salva em JSON. É uma proposta, a fechar com o Grupo 2, que no README deles indicou esperar `id`, `titulo`, `texto`, `data_publicacao`, `fonte`, `link` e um indicador de falha na extração.

| Campo | Conteúdo |
|---|---|
| `id` | identificador da notícia: hash SHA-1 do link, `hashlib.sha1(link.encode("utf-8")).hexdigest()` |
| `link` | link da notícia |
| `fonte` | nome do site (ex.: "Tribuna de Minas") |
| `metodo_coleta` | `rss`, `api_wordpress` ou `sitemap` |
| `secao` | seção ou categoria da notícia no site, quando houver (usada no filtro de saúde) |
| `titulo` | título da notícia |
| `texto` | texto completo da notícia |
| `data_publicacao` | data e hora de publicação, com fuso horário (ISO 8601) |
| `data_coleta` | data e hora da coleta |
| `status_extracao` | `ok`, `parcial` ou `falha` |
| `erro` | motivo da falha, ou `null` |

**O que cada um entrega ao fim desta etapa**, para o seu método:

1. Um script que coleta o site piloto e salva a lista de notícias no formato acima. Os arquivos de dados ficam em `dados/`, que não vai para o git; coloquem só um exemplo pequeno, de 3 a 5 notícias, na pasta do método, para os outros verem o resultado.
2. Rodar a coleta pelo menos duas vezes, com algumas horas de intervalo, e anotar quantas notícias vieram em cada rodada, quantas eram novas (não tinham vindo na rodada anterior) e quantas falharam na extração.
3. Rodar o mesmo código em 2 ou 3 outros sites do mesmo método (ver as listas acima) e anotar o que precisou mudar ou o que quebrou.
4. Um resumo curto, no README da pasta do método: o que funcionou, os problemas encontrados e o que falta para expandir para todos os sites do método.

**Pastas e branches.** Cada método fica numa subpasta, o que evita conflitos entre nós:

```
_gp1_coleta/
├── README.md          este arquivo
├── requirements.txt   bibliotecas do grupo
├── codigo_em_comum/   código compartilhado: acesso aos sites, extração, formato de saída e gravação
├── rss/               Lucas
├── api_wordpress/     Hugo
├── sitemap/           Mari e Fernando
└── amostras/          amostras de notícias coletadas, para os outros grupos
```

Todo o Grupo 1 trabalha na branch `gp1`, sem branches separadas por tarefa. No dia a dia:

```
git fetch
git checkout gp1
git pull
(trabalhar e testar)
git add <arquivos>
git commit -m "mensagem"
git pull
git push
```

- Cada um mexe só na pasta do seu método. Mudanças na `codigo_em_comum/` devem ser avisadas ao grupo antes, porque afetam os outros métodos.
- O `git pull` antes do `git push` traz o que os colegas enviaram nesse meio-tempo. Se o push for recusado, basta dar `git pull` e tentar de novo.
- Quando algo estiver funcionando e testado, abrir um pull request da `gp1` para a `main`. A `main` só recebe código que funciona.

### Lucas: RSS (piloto: G1 Zona da Mata)

Feed: `https://g1.globo.com/rss/g1/mg/zona-da-mata/`

Por que esse site: o feed guarda 100 notícias, mais de uma semana, então coletar de 4 em 4 horas não perde nada. A extração funcionou em todas as notícias do G1 testadas, é a região de Viçosa, e 51 das 68 notícias da planilha do professor são do G1.

Ponto de partida:

```python
import feedparser
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; ColetaNoticiasAcademico/0.1)"}
resp = requests.get("https://g1.globo.com/rss/g1/mg/zona-da-mata/", headers=UA, timeout=15)
feed = feedparser.parse(resp.content)

for item in feed.entries:
    print(item.published, item.title, item.link)
```

Passos:

1. Ler o feed e montar a lista de notícias (link, título, data).
2. Manter só os links de matéria. O feed do G1 também traz outras páginas (no teste, o primeiro item era a página "ao vivo" da TV Integração). As matérias têm `/noticia/` no link.
3. Para cada link, extrair o texto com a trafilatura. O feed do G1 traz só um resumo, não o texto completo.
4. Usar o título do feed, não o da trafilatura. No G1, a trafilatura devolve o título da página, que vem com " | G1" no final e às vezes é diferente da manchete.
5. A data do feed vem em UTC (`-0000`). Converter para o horário de Brasília ou guardar com o fuso.
6. Montar a saída no formato combinado e salvar em JSON.

Para expandir:

- Os outros feeds regionais do G1 seguem o mesmo padrão: `/rss/g1/mg/sul-de-minas/`, `/rss/g1/mg/triangulo-mineiro/`, `/rss/g1/mg/vales-mg/` e `/rss/g1/mg/grande-minas/`.
- Nos outros sites, verificar quantas horas o feed cobre (a diferença entre a notícia mais nova e a mais antiga). O do Portal Gerais, por exemplo, cobre só umas 8 horas.
- Muitos feeds trazem o texto completo no próprio item (campo `content`). Nesses, não é preciso visitar a página.
- Alguns feeds têm datas inconsistentes (o da JC Notícias mistura notícias muito antigas). Usem o link, e não a data, para saber se uma notícia já foi coletada.
- Conferir o robots.txt de cada site novo.

### Hugo: API do WordPress (piloto: Tribuna de Minas)

Endereço: `https://tribunademinas.com.br/wp-json/wp/v2/posts`

Por que esse site: publica cerca de 34 notícias por dia e o feed RSS dela guarda só umas 4 horas. É exatamente o caso em que a API resolve o que o RSS não resolve.

Ponto de partida:

```python
import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; ColetaNoticiasAcademico/0.1)"}
params = {
    "after": "2026-11-11T12:00:00Z",  # horário da última coleta, em UTC
    "per_page": 100,
    "page": 1,
    "_embed": "wp:term",              # inclui o nome das categorias na resposta
}
resp = requests.get("https://tribunademinas.com.br/wp-json/wp/v2/posts",
                    params=params, headers=UA, timeout=15)
print(resp.headers["X-WP-Total"], "notícias")

for post in resp.json():
    print(post["date"], post["title"]["rendered"], post["link"])
```

Passos:

1. Pedir as notícias publicadas depois da última coleta (parâmetro `after`). Usem uma margem, por exemplo uma hora antes da última coleta, e descartem as repetidas pelo `id`. Assim não dependemos de detalhes de fuso horário.
2. Se o cabeçalho `X-WP-TotalPages` for maior que 1, pedir as páginas seguintes (`page=2`, ...). Com coletas de 4 em 4 horas, deve ser raro.
3. O texto vem em HTML em `post["content"]["rendered"]`. Converter com `BeautifulSoup(html, "lxml").get_text("\n", strip=True)`. Na Tribuna, o texto começa com a legenda da foto.
4. O título vem em `post["title"]["rendered"]` com entidades HTML (ex.: `&#8211;`). Usar `html.unescape`.
5. Datas: `date` é o horário local do site e `date_gmt` é UTC.
6. Categorias, para o campo `secao`: `[t["name"] for grupo in post["_embedded"]["wp:term"] for t in grupo if t["taxonomy"] == "category"]`. Na Tribuna, o endereço de categorias (`/wp-json/wp/v2/categories`) devolve erro 403, por isso usamos o `_embed`.
7. Montar a saída no formato combinado e salvar em JSON. Aqui a trafilatura só é necessária quando o texto vier vazio.

Para expandir, testar três coisas em cada site novo, porque encontramos problemas em todas elas:

- Se a API respeita os parâmetros: pedir `per_page=5` e ver se vêm 5. A Uai devolve sempre 10, ignorando os parâmetros.
- Se a API lista as notícias: a da Monte FM está aberta, mas não lista nenhum post.
- Se o texto vem preenchido: na Terra do Mandu e na Gazeta do Triângulo, o post testado veio com texto vazio ou quase vazio. Nesses casos, usar a trafilatura no link.

E conferir o robots.txt: Aki.uai e Portal Gerais bloqueiam `/wp-json/`.

### Mari e Fernando: sitemap de notícias (piloto: Estado de Minas)

Endereço: `https://www.em.com.br/sitemap-news.xml`

Por que esse site: é o caso mais representativo das dificuldades do método. Publica cerca de 224 notícias por dia (umas 37 a cada 4 horas), o feed RSS guarda só 2,6 horas e a API não está aberta. O sitemap lista cerca de 500 notícias dos últimos 2 dias, cada uma com link, data com fuso horário e título. A extração com a trafilatura funcionou nas notícias testadas.

Este é o método mais trabalhoso dos três, por isso ficou com a dupla:

- o sitemap não traz o texto, então cada notícia exige visitar a página e extrair o conteúdo;
- os sites desse grupo têm alto volume (O Tempo e Estado de Minas somam umas 700 notícias por dia);
- o formato varia mais de um site para o outro do que nos outros métodos;
- foi nesse grupo que a extração mais falhou.

Ponto de partida:

```python
import xml.etree.ElementTree as ET

import requests

NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "news": "http://www.google.com/schemas/sitemap-news/0.9",
}
UA = {"User-Agent": "Mozilla/5.0 (compatible; ColetaNoticiasAcademico/0.1)"}
resp = requests.get("https://www.em.com.br/sitemap-news.xml", headers=UA, timeout=20)
raiz = ET.fromstring(resp.content)

for url in raiz.findall("sm:url", NS):
    link = url.findtext("sm:loc", namespaces=NS)
    data = url.findtext("news:news/news:publication_date", namespaces=NS)
    titulo = url.findtext("news:news/news:title", namespaces=NS)
    print(data, titulo, link)
```

Passos:

1. Ler o sitemap e montar a lista de notícias (link, data, título).
2. Ficar só com as publicadas depois da última coleta, com margem.
3. Extrair o texto de cada uma com a trafilatura, esperando cerca de 1 segundo entre as requisições, e registrar as falhas nos campos `status_extracao` e `erro`.
4. Seção: no Estado de Minas, é a primeira parte do caminho do link (`em.com.br/gerais/...`, `em.com.br/politica/...`). Guardar no campo `secao`, que será usado no filtro de saúde.
5. Montar a saída no formato combinado e salvar em JSON.

Sugestão de divisão entre os dois (combinem como preferirem):

- uma pessoa cuida da leitura dos sitemaps de forma genérica, para servir aos 10 sites: arquivos de índice (às vezes o sitemap é só uma lista de outros arquivos, com a tag `sitemapindex`), nomes e endereços diferentes, datas com e sem fuso horário;
- a outra cuida da extração em volume: a trafilatura em dezenas de páginas por coleta, intervalo entre requisições, tratamento de erros e verificação da qualidade do texto extraído (texto vazio, curto demais ou menu em vez da matéria).

Para expandir:

- O Tempo é o próximo candidato natural: sitemap em `https://www.otempo.com.br/sitemap-api/otempo/sitemap_news.xml`, com cerca de 485 notícias por dia.
- O endereço do sitemap muda de site para site. Procurem no robots.txt as linhas `Sitemap:` com "news" no nome do arquivo.
- Alguns sitemaps trazem páginas que não são notícia (o do Correio Sudoeste traz anúncios de vaga de emprego).
- Verifiquem a qualidade da extração, não só se ela "funcionou": na TV Alterosa, a trafilatura devolve sempre o mesmo texto, que é o menu do site.

## Filtro de saúde (próxima etapa)

Somando todos os sites, passaríamos de 1.000 notícias por dia, e só os três pilotos já dão cerca de 270. A maioria não tem relação com saúde. Por isso, antes de mandar as notícias para o Grupo 2, vamos filtrar as que têm. O filtro ainda não é tarefa desta etapa, mas já influencia o que cada um coleta.

### Por que não filtrar só pela seção "Saúde" do site

Das 64 notícias da planilha do professor (sem contar o Instagram), só 16 têm "saude" no endereço. As outras saíram em seções de cidade ou regionais, como as mortes por febre maculosa em Caeté e o caso de febre amarela em Patos de Minas. Um exemplo do dia do teste: "Enfermeira é agredida por paciente em Juiz de Fora; unidade de saúde suspende atendimento" saiu na seção regional do G1.

Além disso, "saúde" aqui é um tema amplo. As categorias da planilha do professor incluem desassistência, produtos irregulares, desastres e epizootias (doenças em animais), e não só doenças.

### Proposta: filtro em duas etapas

**Etapa 1: descartar seções que claramente não são de saúde.** A seção não serve para escolher o que entra, mas serve para tirar o que obviamente não é saúde: esporte, entretenimento, horóscopo, loterias e conteúdo patrocinado. Para ter uma ideia do volume: no O Tempo, opinião é 17% das notícias do dia, esportes 10%, política 9% e entretenimento 9%. No Estado de Minas, o conteúdo empresarial ("mundo corporativo" e "networking e negócios") é 32%. Política, economia e opinião às vezes trazem pauta de saúde, então essas seções ficam para a etapa 2.

**Etapa 2: uma LLM pequena decide o resto.** A ideia é usar um modelo de 1 a 4 bilhões de parâmetros rodando localmente com o Ollama (das famílias Qwen, Gemma ou Llama, por exemplo).

- O modelo lê só o título e os dois primeiros parágrafos e responde SIM ou NÃO.
- Em CPU, deve levar alguns segundos por notícia, o que dá poucos minutos por coleta.
- Vale testar dois tamanhos de modelo, para comparar velocidade e acerto.

Rascunho do prompt:

```
Você faz a triagem de notícias para a vigilância em saúde pública.
Leia o título e o início da notícia e responda apenas SIM ou NÃO.

Responda SIM se a notícia tiver qualquer relação com a saúde da população:
doenças, surtos, casos, vacinação; hospitais, atendimento ou falta de
atendimento; intoxicação ou contaminação de alimentos, água, medicamentos
ou produtos; desastres, clima extremo ou problemas ambientais que afetem
a saúde; doenças ou mortes de animais que possam afetar pessoas.

Responda NÃO para esporte, política, economia, entretenimento e outros
temas sem relação com a saúde.

Na dúvida, responda SIM.
```

**Alternativa, ou experimento de comparação para o relatório:** um classificador simples treinado com embeddings, usando como exemplos as notícias das categorias "Saúde" dos sites WordPress. O BHAZ tem 273 posts nessa categoria, o Correio de Minas 808 e a De Fato mais de 5.700. Ele roda em milissegundos. A desvantagem é que essas categorias têm mais matérias de bem-estar do que notícias de surtos, então seria preciso somar exemplos rotulados por nós.

### Cuidados

- **Na dúvida, a notícia passa.** O filtro é uma peneira grossa, e quem decide a relevância é o Grupo 2. Uma notícia irrelevante que passa custa uma análise a mais. Uma relevante que é barrada se perde de vez.
- **Não descartar, marcar.** Guardar todas as notícias coletadas com a decisão do filtro e mandar ao Grupo 2 só as que passaram. Assim dá para medir depois o que o filtro barrou errado e ajustar sem precisar coletar de novo.
- **Medir o filtro.** Ele é um classificador e precisa ter o acerto medido numa amostra rotulada por nós. A planilha do professor não serve como gabarito. As colunas `Resumo_IA` e `Justificativa_IA` indicam que ela é a saída de um sistema de IA, e ela tem classificações estranhas, como "Circuito Sesc de Corridas" marcado como "Alerta Epidemiológico" e uma notícia sobre exportação de ovos como "Alerta de Surto".

### O que já fazer nesta etapa

Guardar a seção ou categoria de cada notícia no campo `secao`. No RSS do G1 não há seção, porque são notícias regionais; na API do WordPress, são as categorias; no sitemap, é o caminho do link.

## Depois desta etapa

- Usar a pasta `codigo_em_comum/` nos três métodos. Ela já tem a extração, a montagem do formato de saída e o registro das notícias já coletadas, e o RSS e o sitemap já a usam. Esse registro é essencial, porque a cada coleta boa parte dos links já veio na anterior (o feed do G1 guarda uma semana). Sem ele, o Grupo 2 analisaria a mesma notícia várias vezes.
- Decidir quem roda a coleta de 4 em 4 horas. As opções:
  - um computador sempre ligado, com o script em loop ou no Agendador de Tarefas do Windows;
  - o GitHub Actions, que roda scripts agendados na nuvem e tem cota gratuita para repositório privado. Nesse caso, é preciso definir onde os JSONs ficam guardados.
- Implementar e medir o filtro de saúde.
- Fechar o formato de saída com o Grupo 2.
- Fazer a análise exploratória das notícias coletadas, que a proposta pede ao Grupo 1: volume por site e por seção, tamanho dos textos, taxa de falhas de extração.

## Decisões em aberto

- Formato final de saída, a combinar com o Grupo 2.
- Quem roda a coleta periódica, e em qual máquina.
- Modelo do filtro de saúde e onde ele roda. Vale combinar com o Grupo 2, que também vai rodar um LLM.
- Se política, economia e opinião são descartadas já na etapa 1 do filtro ou ficam para a LLM.
