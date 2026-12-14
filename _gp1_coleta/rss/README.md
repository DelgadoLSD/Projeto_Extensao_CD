# Método RSS

Responsável: Lucas. Mudanças nesta pasta devem ser combinadas com ele. O código usado por todos os métodos fica em [`../comum/`](../comum/).

Coleta as notícias de sites que publicam feed RSS. O site piloto é o G1 Zona da Mata. A lista dos sites do método e o motivo das escolhas estão no README do grupo.

## Como rodar

Na raiz do repositório:

```
pip install -r _gp1_coleta/requirements.txt
python -m _gp1_coleta.rss.coletar
```

Para um teste rápido, `--limite 5` processa no máximo 5 notícias novas por feed. As que ficarem de fora são coletadas na rodada seguinte.

## O que cada rodada faz

1. Lê cada feed de `fontes.py`, conferindo antes o robots.txt do site.
2. Mantém só os links de matéria (no G1, os que têm `/noticia/`), tira o conteúdo publicitário e guarda o título e a data que vêm no feed. A data é convertida para o horário de Brasília.
3. Separa as notícias que ainda não foram coletadas em rodadas anteriores.
4. Para cada notícia nova, usa o texto do próprio feed, se ele vier completo. Senão, extrai o texto da página com a trafilatura, esperando 1 s entre acessos ao site.
5. Salva as notícias novas em JSON, no formato combinado do grupo, e mostra um resumo: quantas notícias havia no feed, quantas eram novas e quantas por status de extração.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `fontes.py` | lista de feeds coletados |
| `feed.py` | `ler_feed()`: lê um feed e devolve link, título, data, seção e conteúdo de cada notícia |
| `coletar.py` | a rodada de coleta completa (os passos acima) |

## Saída

- `dados/rss/<fonte>_<AAAAMMDD_HHMMSS>.json`: as notícias novas de cada rodada. A pasta `dados/` não vai para o git.
- `dados/rss/vistos_<fonte>.json`: ids das notícias já coletadas. Apagar este arquivo faz a rodada seguinte coletar o feed inteiro de novo.
- Notícias com `status_extracao` igual a "falha" não entram no registro e são tentadas de novo na rodada seguinte.

## Como incluir outro feed

Acrescentar um item na lista `FONTES`, no arquivo `fontes.py`. O comentário no topo do arquivo explica cada campo e traz os endereços dos outros feeds regionais do G1.

## Observações sobre o G1

- O feed do G1 Zona da Mata guarda cerca de 100 notícias, de mais de uma semana. Coletando a cada 4 horas, nenhuma notícia se perde.
- O feed não traz o texto completo, só um resumo, então o texto vem da página de cada notícia.
- O título usado é o do feed, que é a manchete. O da página vem com " | G1" no final e às vezes é diferente.
- O feed traz conteúdo pago por empresas, com `/especial-publicitario/` no link (4 das 99 notícias na coleta de 25/11/2026). Esses links são excluídos pelo campo `excluir_links` em `fontes.py`.
- O G1 às vezes republica a mesma matéria com outro link. A repetida aparece com `status_extracao` "parcial" e o erro "texto idêntico ao de outra notícia".
- O campo `secao` fica vazio, porque a única categoria dos itens do feed é "G1".

## Resultados

Teste inicial, em 25/11/2026: a primeira coleta completa do G1 Zona da Mata encontrou 99 notícias. Delas, 98 ficaram com status "ok" e 1 "parcial" (a matéria republicada). Processar 93 notícias levou cerca de 1,5 minuto. Uma rodada logo em seguida encontrou 0 notícias novas. Esse teste foi feito antes do filtro de conteúdo publicitário, que tira 4 dessas 99.

Rodadas de coleta do G1 Zona da Mata (entrega da etapa):

| Data e hora | Novas | ok | parcial | falha | Publicadas entre | Observações |
|---|---|---|---|---|---|---|
| 25/11/2026, 3h18 | 95 | 94 | 1 | 0 | 13/11 e 25/11 | primeira rodada: pegou o feed inteiro; a "parcial" é a matéria republicada |
| 25/11/2026, 14h47 | 4 | 4 | 0 | 0 | 25/11 | cerca de 11 h depois da anterior |
| 26/11/2026, 12h28 | 8 | 8 | 0 | 0 | 25/11 e 26/11 | cerca de 22 h depois da anterior |
| 14/12/2026, 13h31 | 95 | 95 | 0 | 0 | 03/12 e 14/12 | 18 dias depois da anterior: houve lacuna (ver abaixo) |

Nenhuma rodada repetiu notícias de rodadas anteriores, e nenhuma teve falha de extração.

**Lacuna na última rodada.** O feed guarda só as últimas ~100 notícias, o que no G1 Zona da Mata dá cerca de 11 dias. Como a rodada de 14/12 aconteceu 18 dias depois da anterior, a notícia mais antiga que ela encontrou era de 03/12. As notícias publicadas entre 26/11 e 03/12 (cerca de uma semana, umas 60 notícias) já tinham saído do feed e não foram coletadas. Isso mostra que a coleta precisa rodar com regularidade: com o intervalo previsto de 4 horas, a folga do feed é grande, mas um período longo sem coletar faz perder notícias.
