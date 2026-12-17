"""Feeds coletados pelo método RSS.

Para incluir um feed, acrescente um item na lista FONTES:
    nome            nome da fonte, como vai aparecer no campo "fonte" da saída
    feed            endereço do feed
    filtro_link     (opcional) só os links que contêm este trecho são coletados
    excluir_links   (opcional) lista de trechos; links que contêm algum deles não são coletados
    secao_das_tags  (opcional, padrão True) usar as categorias do feed como seção da notícia

Os outros feeds regionais do G1 seguem o mesmo padrão de endereço:
    https://g1.globo.com/rss/g1/mg/sul-de-minas/
    https://g1.globo.com/rss/g1/mg/triangulo-mineiro/
    https://g1.globo.com/rss/g1/mg/vales-mg/
    https://g1.globo.com/rss/g1/mg/grande-minas/
"""

# Desde 16/12/2026 o G1 publica, toda madrugada, uma previsão do tempo automática por cidade:
# eram 182 dos 197 itens dos dois feeds. Notícias sobre chuva e temporal continuam entrando.
PREVISAO_AUTOMATICA = "/previsao-do-tempo-hoje-para-"

FONTES = [
    {
        "nome": "G1 Zona da Mata",
        "feed": "https://g1.globo.com/rss/g1/mg/zona-da-mata/",
        # O feed do G1 também traz páginas que não são matéria (ex.: "ao vivo" da TV).
        "filtro_link": "/noticia/",
        # Conteúdo pago por empresas, não jornalístico (4 das 99 notícias na coleta de 25/11/2026).
        "excluir_links": ["/especial-publicitario/", PREVISAO_AUTOMATICA],
        # No G1 a única categoria dos itens é "G1", que não indica a seção.
        "secao_das_tags": False,
    },
    # Feeds incluídos em 14/12/2026 para testar o código em outros sites (entrega 3 da etapa).
    {
        # Outra região do G1: mesma estrutura do G1 Zona da Mata.
        "nome": "G1 Sul de Minas",
        "feed": "https://g1.globo.com/rss/g1/mg/sul-de-minas/",
        "filtro_link": "/noticia/",
        "excluir_links": ["/especial-publicitario/", PREVISAO_AUTOMATICA],
        "secao_das_tags": False,
    },
    {
        # Site WordPress: o feed traz o texto completo, então a página da notícia não é visitada.
        "nome": "Marcelo Lopes",
        "feed": "https://marcelolopes.jor.br/site/feed/",
    },
]
