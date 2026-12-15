# Método API do WordPress

Responsável: Hugo. Mudanças nesta pasta devem ser combinadas com ele. O código usado por todos os métodos fica em [`../comum/`](../comum/).

Coleta as notícias de sites feitos em WordPress pela API pública deles (`/wp-json/wp/v2/posts`). O site piloto é a Tribuna de Minas. A lista dos sites do método e o motivo das escolhas estão no README do grupo.

## Como rodar

Na raiz do repositório:

```
pip install -r _gp1_coleta/requirements.txt
python -m _gp1_coleta.wordpress.coletar
```

Rodar o arquivo direto (`python coletar.py` ou o botão "Run" do VS Code) não funciona: o código importa o `comum/` pelo caminho completo (`_gp1_coleta.comum...`), que o Python só encontra quando o comando é dado na raiz do repositório, com `-m`.

Para um teste rápido, `--limite 5` processa no máximo 5 notícias novas por site. As que ficarem de fora são coletadas na rodada seguinte, se ainda estiverem na janela de busca (ver abaixo).

## Como testar um site novo

```
python -m _gp1_coleta.wordpress.api https://site.com.br
```

Faz os testes que o README do grupo pede antes de incluir um site, sem salvar nada:

- se o robots.txt permite acessar a API e as páginas das notícias;
- se a API respeita os parâmetros (pede 5 posts e confere quantos vieram);
- se a API lista os posts (total de posts no site);
- se o texto vem preenchido (tamanho do texto dos 5 posts mais recentes);
- quantos posts o site publicou nas últimas 24 horas.

## O que cada rodada faz

1. Calcula a partir de quando pedir os posts (a janela de busca, abaixo).
2. Pede à API os posts publicados desde então (parâmetro `after`), 100 por página, com as categorias (`_embed=wp:term`). Se houver mais de uma página, pede as seguintes. O robots.txt é conferido antes de cada acesso, e há 1 s de espera entre acessos ao mesmo site.
3. Separa as notícias que ainda não foram coletadas em rodadas anteriores nem entregues por outro método (ex.: um site coletado também pelo RSS).
4. Para cada notícia nova, usa o texto que veio da API. Só visita a página da notícia, com a trafilatura, quando o texto da API vem vazio ou curto (menos de 300 caracteres).
5. Confere se o texto é igual ao de uma notícia já entregue, por qualquer método. É a mesma regra do RSS: com o mesmo título, a notícia é uma cópia (status "repetida"); com outro título, a extração provavelmente pegou um aviso ou o menu do site (status "falha").
6. Salva em JSON, no formato combinado do grupo, só as notícias entregues: as que têm texto e não são cópia (status "ok" ou "parcial"). As falhas e as repetidas ficam anotadas em `descartadas_<site>.jsonl`, com o motivo.
7. Mostra um resumo: quantos posts a API devolveu, quantos eram novos, quantos foram entregues e quantos por status.

### Janela de busca

A busca começa no mais antigo destes dois instantes:

- **24 horas antes de agora.** Com coletas de 4 em 4 horas, é este que vale. As notícias que falharam ficam na janela por até 24 horas e são tentadas de novo nas rodadas seguintes, como no RSS, em que elas são tentadas de novo enquanto estiverem no feed. As 24 horas também cobrem eventuais diferenças de fuso horário entre o nosso pedido e o site.
- **1 hora antes da última coleta.** Vale quando a coleta fica mais de um dia sem rodar: a API devolve tudo o que foi publicado desde a última coleta, então nada se perde. É a vantagem da API sobre o RSS, que só guarda as últimas N notícias.

A última coleta é tirada do nome do arquivo mais recente da pasta do site. Uma rodada sem notícias novas não salva arquivo, então a busca pode começar um pouco antes do necessário. Isso não traz problema: as notícias repetidas são descartadas pelo registro.

### Texto vazio ou curto na API

Quando o texto da API tem menos de 300 caracteres, a coleta tenta a página da notícia com a trafilatura. O texto da página só substitui o da API se tiver pelo menos o dobro do tamanho, porque a página sempre traz algo a mais (título, avisos do site) e o texto da API é mais limpo. Exemplo: um obituário da Tribuna tinha cerca de 260 caracteres na API e 430 na página. A diferença era só o título e o aviso "Veja mais da Tribuna no Google / Adicione a Tribuna de Minas como fonte preferencial...", parecido com o que aparece no G1.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `fontes.py` | lista de sites coletados |
| `api.py` | `ler_posts()`: pede à API os posts publicados depois de um instante e devolve link, título, data, seção e texto de cada um. Rodado direto, testa um site novo |
| `coletar.py` | a rodada de coleta completa (os passos acima) |

Do `comum/`, este método usa: `baixar` e `pode_acessar` (acesso aos sites), `html_para_texto`, `extrair_texto` e `avaliar_texto` (texto), `montar_noticia`, `gerar_id` e `agora` (formato de saída), `carregar_vistos`, `salvar_vistos` e `salvar_coleta` (gravação), e `carregar_entregues`, `chave_texto` e `registrar_descartadas` (o que é entregue e o que é descartado, as mesmas do RSS).

## Saída

Cada site tem a sua pasta em `dados/api_wordpress/` (a pasta `dados/` não vai para o git). O nome vem do campo `metodo_coleta`, que no formato combinado é `api_wordpress`:

```
dados/api_wordpress/tribuna_de_minas/
├── 2026-12-15_092813.json              notícias entregues numa rodada
├── vistos_tribuna_de_minas.json        ids das notícias já coletadas
└── descartadas_tribuna_de_minas.jsonl  notícias que não foram entregues, com o motivo
```

- Os arquivos das rodadas só têm notícias com texto e sem repetição, como no RSS. O arquivo de descartadas é `.jsonl`, e não `.json`, para ninguém lê-lo como se fosse de notícias.
- As entregues e as repetidas entram no registro de vistos. As falhas não: são tentadas de novo nas rodadas seguintes, enquanto estiverem na janela de busca. A mesma notícia com o mesmo motivo é anotada uma vez só nas descartadas.
- Se o arquivo `vistos_...` estiver corrompido, a coleta avisa e o refaz. Não há risco de entregar de novo o que já foi entregue, porque isso é conferido nos arquivos das rodadas.

## Como incluir outro site

Testar o site com `python -m _gp1_coleta.wordpress.api <endereço do site>` e, se ele passar, acrescentar um item na lista `FONTES`, no arquivo `fontes.py`, com o nome e o endereço da API.

## Observações sobre a Tribuna de Minas

- A API respeita os parâmetros `after`, `per_page` e `page`. O `after` foi testado em três formatos (com fuso, com "Z" e sem fuso), e a API interpretou os três certo. A coleta manda o horário de Brasília com o fuso explícito.
- `date_gmt` vem em UTC, sem o "Z" no final. A coleta usa esse campo e converte para o horário de Brasília.
- O texto vem em HTML limpo (parágrafos, listas e legendas de foto), sem menu nem propaganda. As legendas das fotos ficam no texto.
- O endereço de categorias da API devolve erro 403, mas o `_embed=wp:term` traz o nome das categorias em cada post. Elas vão para o campo `secao`, separadas por vírgula (ex.: "Antena 1 JF, Tribuna no Ar").
- Algumas categorias são candidatas a descarte na etapa 1 do filtro de saúde, como "Horóscopo" e "Esportes". "Marketing e Negócios" parece reunir conteúdo patrocinado, mas exige cuidado: na coleta de teste, a matéria "Mpox: o que é a doença que causou mais uma morte no Brasil e quais são os sintomas" estava nessa categoria.

## Resultados

Teste inicial, em 15/12/2026, por volta das 9h30: a primeira coleta da Tribuna encontrou 20 notícias publicadas nas 24 horas anteriores. Delas, 19 ficaram com status "ok" e 1 "parcial" (o obituário, com texto curto). A rodada inteira levou cerca de 4 segundos, porque o texto vem da própria API e só uma página de notícia foi visitada. Uma rodada logo em seguida encontrou 0 notícias novas.

### Teste da ferramenta de diagnóstico em outros sites (15/12/2026)

| Site | Respeita os parâmetros | Texto na API | Posts em 24 h | Observações |
|---|---|---|---|---|
| BHAZ | sim | completo | 52 | nenhum problema |
| Terra do Mandu | sim | vazio nos posts de vídeo | 9 | servidor lento: a mesma consulta levou de 8 a 46 s, e o limite de espera do `comum/acesso.py` é 20 s |
| Uai | não (devolve sempre os mesmos 10 posts) | completo | 10 | já está no método sitemap pelo README do grupo; a coleta detecta o problema e para após 2 requisições |

Na Terra do Mandu, o post de vídeo veio com texto vazio na API. Na página, a trafilatura pegou só o rodapé e o aviso de cookies (283 caracteres), e a notícia ficou "parcial" com o erro "texto curto".

### Coleta de teste em outros sites (15/12/2026)

Para saber se o código serve para outros sites do método, dois sites foram acrescentados ao `fontes.py`, depois de passarem no diagnóstico, e coletados sem nenhuma mudança no código:

| Site | Notícias (24 h) | ok | parcial | falha | Texto (mediana) | O que o site testa |
|---|---|---|---|---|---|---|
| BHAZ | 51 | 51 | 0 | 0 | 2.633 caracteres | o maior volume do método |
| G37 | 28 | 28 | 0 | 0 | 3.386 caracteres | API em um domínio (g37.com.br) e notícias em outro (portalg37.com.br) |

A coleta dos três sites (Tribuna, BHAZ e G37, 100 notícias) levou cerca de 15 segundos.

- No G37, todos os links vieram com o domínio portalg37.com.br. O robots.txt dos dois domínios permite o acesso.
- No BHAZ, quase toda notícia tem a categoria "Últimas Notícias", que não indica o assunto. O filtro de saúde deve ignorá-la ao usar o campo `secao`.

Também passaram no diagnóstico, mas não foram coletados: Correio de Minas (23 notícias em 24 h), De Fato Online (30) e Gazeta do Triângulo (16). Na Gazeta do Triângulo, os 5 posts testados vieram com texto preenchido, ao contrário do que o grupo tinha visto em 11/11/2026.

### O que falta

- Rodar a coleta pelo menos duas vezes, com algumas horas de intervalo, e registrar as rodadas aqui.
- Terra do Mandu: o tempo de espera de 20 s, definido no `comum/acesso.py`, não basta para esse servidor. Aumentar esse limite afeta os outros métodos e precisa ser combinado com o grupo.
