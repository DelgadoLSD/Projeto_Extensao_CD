# Código comum do Grupo 1

Funções usadas pelos três métodos de coleta (RSS, API do WordPress e sitemap). Esta pasta é de todos. Mudanças que alterem o nome, os parâmetros ou o retorno de uma função devem ser avisadas ao grupo antes, porque quebram o código dos outros métodos.

O acesso aos sites e a extração partem do código que a Mari escreveu para o método sitemap.

## Como usar

Rodar sempre a partir da raiz do repositório, com `python -m`, e importar pelo caminho completo:

```python
from _gp1_coleta.comum.acesso import baixar, pode_acessar
from _gp1_coleta.comum.extracao import extrair_texto, html_para_texto
from _gp1_coleta.comum.noticia import agora, montar_noticia
from _gp1_coleta.comum.armazenamento import carregar_vistos, salvar_coleta, salvar_vistos
```

As bibliotecas estão em [`../requirements.txt`](../requirements.txt).

Exemplo completo de uso: [`../rss/coletar.py`](../rss/coletar.py).

## Módulos

**`acesso.py`**: acesso aos sites.

- `baixar(url)`: baixa a URL respeitando o robots.txt e esperando pelo menos 1 s (ou o crawl-delay do site, se for maior) entre acessos ao mesmo domínio. Levanta `AcessoBloqueado` se o robots.txt não permitir e `requests.RequestException` se o download falhar.
- `pode_acessar(url)`: diz se o robots.txt permite a URL.
- `USER_AGENT` e `HEADERS`: identificação do nosso robô.

**`extracao.py`**: texto das notícias.

- `extrair_texto(link)`: baixa a página e extrai o texto com a trafilatura. Devolve sempre `{"texto", "status_extracao", "erro"}`.
- `html_para_texto(html)`: converte um trecho de HTML em texto, para o conteúdo que vem no feed ou na API do WordPress. Cada parágrafo, título, item de lista ou legenda vira uma linha. Links, negrito e outras marcações no meio da frase não quebram a linha. Em tabelas, cada linha da tabela vira uma linha do texto, com as células separadas por tabulação (no JSON, `"Pátio Savassi\tR$ 23,00\tR$ 23,00"`). A tabulação, e não um separador visível como " | ", foi escolhida porque a conferência de trechos do Grupo 3 a trata como espaço: um trecho citado de uma linha de tabela ("Pátio Savassi R$ 23,00") conta como cópia exata do texto. Até 15/12/2026, links e negrito quebravam a linha, e por isso os textos coletados antes dessa data (no RSS, os do Marcelo Lopes) têm frases cortadas por quebras de linha.
- `avaliar_texto(texto, link)`: classifica um texto já obtido. Devolve `(status, erro)`: "ok", ou "parcial" quando o texto é curto demais ou igual ao de outra notícia.

**`noticia.py`**: formato de saída.

- `montar_noticia(...)`: monta o dict da notícia com os 11 campos do formato combinado, sempre na mesma ordem. Gera o `id` e converte as datas para texto ISO 8601 no horário de Brasília.
- `gerar_id(link)`, `agora()`, `FUSO_BRASILIA` e `CAMPOS`.

**`armazenamento.py`**: arquivos em `dados/`, uma pasta por fonte:

```
dados/<método>/<fonte>/
├── AAAA-MM-DD_HHMMSS.json    as notícias novas de uma rodada
├── vistos_<fonte>.json       ids das notícias dessa fonte já coletadas
└── descartadas_<fonte>.jsonl notícias que não foram entregues, com o motivo
```

- `salvar_coleta(noticias, metodo, fonte, quando)`: salva a rodada em JSON. Nunca sobrescreve um arquivo existente.
- `carregar_vistos(metodo, fonte)` e `salvar_vistos(metodo, fonte, ids)`: registro das notícias já coletadas, para não coletar a mesma notícia duas vezes.
- `carregar_entregues()` e `chave_texto(texto)`: ids e textos já entregues por todos os métodos, para não entregar a mesma notícia duas vezes.
- `registrar_descartadas(descartadas, metodo, fonte)`: anota o que não foi entregue.
- O RSS e a API do WordPress usam essas três funções. O sitemap ainda entrega as notícias sem texto (`falha`) e as cópias.
- O registro precisa manter o prefixo `vistos_`: o Grupo 3 lê as pastas de dados e ignora os arquivos que começam com ele.
- Arquivos no formato antigo (até 14/12/2026, tudo solto em `dados/<método>/`) são movidos sozinhos para a pasta da fonte na primeira rodada dela.
- Para gravar em outra pasta (por exemplo, em testes), definir a variável de ambiente `GP1_DADOS` com o caminho.
