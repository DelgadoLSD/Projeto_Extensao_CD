# Método sitemap de notícias

Responsáveis: Mari e Fernando. O código usado por todos os métodos (acesso aos sites, extração do texto, formato de saída e gravação) fica em [`../comum/`](../comum/).

## Como rodar

Na raiz do repositório:

```
python -m _gp1_coleta.sitemap.sitemap                 teste rápido: lê o sitemap do Estado de Minas e mostra 5 notícias
python -m _gp1_coleta.sitemap.coletar                 coleta completa dos sites de fontes.py
python -m _gp1_coleta.sitemap.coletar --limite 3      no máximo 3 notícias novas por site (para testar)
```

## O que cada rodada faz

Para cada site de `fontes.py`, segue o mesmo fluxo do método RSS:

1. Lê o sitemap de notícias (link, título, data e, quando o link traz, a seção) e tira o que não é notícia (`eh_noticia()` em `sitemap.py`) e as seções que não interessam (`excluir_secoes` em `fontes.py`).
2. Separa as notícias novas: as que não estão no registro de vistas do site nem já foram entregues por outro método. Na primeira coleta de um site, só entram as das últimas 4 horas, e as mais antigas são marcadas como vistas.
3. Baixa a página de cada notícia nova e extrai o texto com a trafilatura, esperando 1 segundo entre os acessos ao mesmo site.
4. Salva em `dados/sitemap/<site>/AAAA-MM-DD_HHMMSS.json` só as notícias com texto e que não são cópia de outra já entregue. As falhas vão para `descartadas_<site>.jsonl` e são tentadas de novo na rodada seguinte, enquanto estiverem no sitemap.

Um site com problema (fora do ar, bloqueado) não impede os outros.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `fontes.py` | os sites coletados, com o endereço do sitemap de cada um e o motivo de cada site que ficou de fora |
| `sitemap.py` | `ler_sitemap()`: lê um sitemap de notícias (simples ou índice); `eh_noticia()`: regras para tirar o que não é notícia |
| `coletar.py` | a rodada de coleta |

## Sites

O README do grupo previa 10 sites. Ficaram 6:

| Site | Sitemap | Seção | Cobertura do sitemap (17/12/2026) |
|---|---|---|---|
| Estado de Minas | `em.com.br/sitemap-news.xml` | pelo link | cerca de 480 notícias, uns 2 dias |
| O Tempo | `otempo.com.br/sitemap-api/otempo/sitemap_news.xml` | pelo link | 1.000 notícias (parece ser o limite), cerca de 34 h |
| Correio Sudoeste | `correiosudoeste.com.br/sitemap-news.xml` | não tem | cerca de 35 notícias, 33 h |
| Diário de Uberlândia | `diariodeuberlandia.com.br/sitemap-news.xml` | não tem | 16 notícias, 36 h |
| Gazeta de Araçuaí | `gazetadearacuai.com.br/sitemap-news.xml` | não tem | 6 notícias, 22 h |
| Jornal Leopoldinense | `leopoldinense.com.br/sitemap_gn.php` | não tem | 7 notícias, 33 h |

Todos guardam bem mais que 12 horas, então a coleta de 4 em 4 horas não perde notícia.

Ficaram de fora:

- **Uai:** o sitemap de notícias fica em `wp-uai.com.br/news_index.xml`, e o robots.txt desse domínio não permite o acesso.
- **Aki.uai:** não tem sitemap de notícias, só os sitemaps comuns do WordPress.
- **Portal VDL:** o sitemap de notícias responde 403 Forbidden ao nosso robô.
- **Patos Online:** a planilha do professor diz Patos de Minas, mas o site cobre Patos, na **Paraíba** (as notícias coletadas eram de Cabedelo, Pombal etc.). Fora do escopo, que é Minas Gerais. Na mesma planilha há o Patos Hoje (`patoshoje.com.br`), que não foi testado.

Nos 4 sites marcados com "não tem", o link não traz a seção (`/noticia/42138/...`, ou só o nome da matéria), então o campo `secao` fica `null`.

## O que não é notícia (`eh_noticia()`)

Regras por trecho do link, cada uma vinda de um caso visto na coleta:

- `/redirect/` (Estado de Minas): atalho para uma matéria que já está no sitemap com o link verdadeiro; dá erro 404;
- `charge-do-jornal-estado-de-minas`: a charge do dia é uma imagem, sem texto;
- `/vaga-`, `/vagas-` e `/falecimento-` (Correio Sudoeste): anúncios de emprego (13 de 50 itens do sitemap) e avisos fúnebres (4 de 50). Os avisos fúnebres saíram por decisão nossa, por não serem matéria nem informarem causa da morte; dá para voltar atrás tirando a regra.
- `otempo.com.br/tempo/` (O Tempo): alertas automáticos do Inmet para cidades do Brasil inteiro, com texto padrão (303 de 1.000 itens do sitemap). Clima e o que é de fora de Minas estão fora do escopo nos critérios do Grupo 2, e o RSS já descarta as previsões automáticas do G1 do mesmo jeito.

## Seções que ficam de fora

O Estado de Minas e o O Tempo publicam centenas de notícias por dia, e a análise leva cerca de 22 s por notícia. Por isso, as seções da lista `SEM_INTERESSE`, em `fontes.py`, não são coletadas: publicidade, opinião, esporte, entretenimento, política, economia e o que é de fora do estado. Em 17/12/2026, isso tirava quase três quartos dos dois sitemaps. Uma seção nova, que não esteja na lista, continua entrando.

Uma notícia de interesse que saia em uma dessas seções se perde. Para voltar a coletar uma seção, basta tirá-la da lista.

## Resultados

As rodadas abaixo são anteriores ao corte das seções e ao limite da primeira coleta.

| Rodada | Quando | Sites | No sitemap | Novas | Entregues / ok | Problemas |
|---|---|---|---|---|---|---|
| 1 | 16/12/2026 22h13 | Estado de Minas (código antigo) | 590 | 590 | 588 ok | 1 parcial (charge), 1 falha (`/redirect/`, 404) |
| 2 | 17/12/2026 13h28 | Estado de Minas (código antigo) | 474 | 117 | 116 ok | 1 parcial (charge) |
| 3 | 17/12/2026 14h23 | Estado de Minas | 480 | 4 | 4 | nenhum |
| 3 | | O Tempo (primeira coleta) | 1.000 | 997 | 966 | 30 falhas e 1 repetida (ver abaixo) |
| 3 | | Correio Sudoeste | 34 | 31 | 31 | nenhum |
| 3 | | Diário de Uberlândia | 16 | 13 | 13 | nenhum |
| 3 | | Gazeta de Araçuaí | 6 | 3 | 3 | nenhum |
| 3 | | Jornal Leopoldinense | 7 | 4 | 4 | nenhum |

A rodada 2 mostra o registro de vistas funcionando: das 474 notícias do sitemap, 357 já tinham vindo na rodada 1 e foram puladas. A rodada 3 inteira levou uns 20 minutos, quase tudo no O Tempo (cerca de 1 s por notícia). Nas rodadas seguintes, cada site só traz o que saiu desde a anterior.

Falhas do O Tempo na rodada 3:

- 21 com "texto igual ao de uma notícia com outro título": quase todas páginas "Minuto a Minuto" de jogos de futebol, que têm o mesmo texto padrão. Não são matérias, e a regra de texto repetido já as barra;
- 8 erros de conexão com o site (provavelmente passageiros; são tentados de novo);
- 1 erro 404.

Extração: na rodada 1, a mediana do texto foi de 3.433 caracteres, e o texto conferido era a matéria certa. No Estado de Minas, porém, o texto vem com duas linhas que o site põe em todas as matérias ("compartilhe" e "Fique por dentro das notícias que importam para você!").

## O que se vê nas notícias (para o filtro de saúde)

- No Estado de Minas, `mundo-corporativo` e `networking-e-negocios` são cerca de um terço das notícias (197 de 590 na rodada 1), quase tudo conteúdo empresarial. Mas uma notícia de interesse ("Calor extremo testa a climatização de hospitais e clínicas") saiu em `mundo-corporativo`.
- No O Tempo, 303 de 1.000 notícias estão em `/tempo/`: alertas automáticos do Inmet para cidades do Brasil inteiro, com texto padrão. O critério do Grupo 2 deixa clima e o que é de fora de Minas fora do escopo. Também há horóscopos (12 por dia) e cerca de 40 resumos de novela.
- Exemplos relevantes que vieram: aumento de casos de mpox no país (O Tempo), chegada de vacinas contra a covid-19 em Uberlândia (Diário de Uberlândia), ataques de cães pressionando a saúde em Guaxupé (Correio Sudoeste), derramamento de produto tóxico que ameaça o abastecimento de água em MG (Estado de Minas).

## O que falta

- Acompanhar as primeiras rodadas da coleta agendada, em que o sitemap entrou em 17/12/2026. Num teste em 17/12/2026, a primeira coleta trouxe 50 notícias; depois, devem vir cerca de 30 por rodada.
- Tirar as duas linhas fixas do texto do Estado de Minas.
- Colocar uma amostra pequena em `../amostras/`.
- Testar o Patos Hoje como possível site de Patos de Minas.
