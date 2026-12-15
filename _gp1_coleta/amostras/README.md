# Amostras de notícias coletadas

Amostras fixas das coletas do Grupo 1, guardadas no git para que os outros grupos possam desenvolver e testar sem precisar rodar a coleta. As coletas completas ficam em `dados/`, que não vai para o git.

Os textos das notícias pertencem aos veículos que as publicaram. Por isso o repositório deve continuar privado.

## Como carregar

```python
import json

with open("_gp1_coleta/amostras/rss_g1_zona_da_mata_2026-11-25.json", encoding="utf-8") as f:
    noticias = json.load(f)  # lista de dicts, um por notícia
```

## Formato

Cada notícia tem os campos abaixo, sempre nesta ordem. É a proposta de formato do Grupo 1, ainda a fechar com o Grupo 2.

| Campo | Conteúdo |
|---|---|
| `id` | identificador da notícia: hash SHA-1 do link |
| `link` | link da notícia |
| `fonte` | nome do site |
| `metodo_coleta` | `rss`, `api_wordpress` ou `sitemap` |
| `secao` | seção ou categoria da notícia no site, ou `null` quando o site não informa |
| `titulo` | título da notícia |
| `texto` | texto completo da notícia |
| `data_publicacao` | data e hora de publicação, ISO 8601 no horário de Brasília |
| `data_coleta` | data e hora da coleta, ISO 8601 no horário de Brasília |
| `status_extracao` | `ok`, `parcial` (texto curto ou suspeito) ou `falha` (sem texto) |
| `erro` | motivo do `parcial` ou da `falha`, ou `null` |

## Amostras disponíveis

### `rss_g1_zona_da_mata_2026-11-25.json`

- Fonte: G1 Zona da Mata, coletado pelo feed RSS em 25/11/2026, às 3h18.
- 95 notícias, publicadas entre 13/11/2026 e 25/11/2026. Todas têm texto.
- 94 com `status_extracao` "ok" e 1 "parcial": é uma matéria que o G1 publicou duas vezes, com links diferentes. O texto é igual ao de outra notícia da amostra, então ela pode ser ignorada.
- O conteúdo publicitário (links com `/especial-publicitario/`) já foi excluído na coleta.
- `secao` é sempre `null`, porque o feed do G1 não informa a seção.
- As notícias **não** passaram pelo filtro de saúde, que ainda não existe. A maioria não tem relação com saúde: uma busca rápida por palavras encontrou termos de saúde em cerca de 1 a cada 5. Isso serve para testar se o LLM classifica essas notícias como não relevantes.
- Há casos claramente relevantes para a vigilância, como as notícias sobre pacientes com Mpox em Juiz de Fora, e outros que exigem cuidado, como a morte de uma paciente durante um tratamento odontológico.

### `rss_g1_zona_da_mata_2026-12-14.json`

- Fonte: G1 Zona da Mata, pelo feed RSS. Junta as rodadas de coleta seguintes à amostra anterior: 25/11/2026 às 14h47, 26/11/2026 às 12h28 e 14/12/2026 às 13h31.
- 107 notícias, publicadas entre 25/11/2026 e 14/12/2026, todas com `status_extracao` "ok". Nenhuma se repete na amostra anterior.
- Não há notícias publicadas entre 26/11 e 03/12: nesse período a coleta não rodou, e quando voltou essas notícias já tinham saído do feed.
- Assim como na amostra anterior, o conteúdo publicitário foi excluído e `secao` é sempre `null`.

### `rss_g1_sul_de_minas_2026-12-14.json`

- Fonte: G1 Sul de Minas, coletado pelo feed RSS em 14/12/2026, às 13h57.
- 70 notícias, publicadas entre 06/12/2026 e 14/12/2026, todas com `status_extracao` "ok".
- Outra região do G1: nenhuma notícia em comum com as amostras do G1 Zona da Mata.
- O conteúdo publicitário foi excluído e `secao` é sempre `null`.

### `rss_marcelo_lopes_2026-12-14.json`

- Fonte: Marcelo Lopes, site de notícias de Cataguases e região, coletado pelo feed RSS em 14/12/2026, às 13h58.
- 30 notícias, publicadas entre 07/12/2026 e 14/12/2026, todas com `status_extracao` "ok".
- O texto vem do próprio feed do site, e não da página da notícia.
- `secao` é sempre "Notícias", a única categoria que o site usa no feed.

Nenhuma das amostras passou pelo filtro de saúde. Nas três novas, a proporção de notícias com termos de saúde é parecida com a da primeira: cerca de 1 a cada 5.
