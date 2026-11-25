# Método RSS

Responsável: Lucas. Mudanças nesta pasta devem ser combinadas com ele. O código usado por todos os métodos fica em [`../codigo_em_comum/`](../codigo_em_comum/).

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

Rodadas com algumas horas de intervalo (entrega da etapa):

| Data e hora | Fonte | No feed | Novas | ok | parcial | falha | Observações |
|---|---|---|---|---|---|---|---|
| | | | | | | | |
