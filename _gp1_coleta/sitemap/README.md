# Coleta por sitemap de notícias

Responsáveis: Mari e Fernando. Mudanças nesta pasta devem ser combinadas com eles. O código usado por todos os métodos (acesso aos sites, extração do texto, formato de saída e gravação) fica em [`../comum/`](../comum/).

## Como rodar

Na raiz do repositório:

```
python -m _gp1_coleta.sitemap.sitemap
python -m _gp1_coleta.sitemap.coletar
python -m _gp1_coleta.sitemap.coletar <endereço do sitemap> "<nome da fonte>"
```

O primeiro comando é um teste rápido: lê o sitemap do Estado de Minas e mostra as 5 primeiras notícias. O segundo faz a coleta completa do Estado de Minas. O terceiro faz a coleta de outro site.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `sitemap.py` | `ler_sitemap()`: lê um sitemap de notícias e devolve link, título, data e seção de cada notícia |
| `coletar.py` | a rodada de coleta completa |

A saída fica em `dados/sitemap/<fonte>/`, uma pasta por site, no formato combinado do grupo.
