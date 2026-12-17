"""Sites coletados pelo método sitemap de notícias.

Para incluir um site, acrescente um item na lista FONTES:
    nome             nome da fonte, como vai aparecer no campo "fonte" da saída
    sitemap          endereço do sitemap de notícias
    secao_pelo_link  (opcional, padrão True) usar o primeiro trecho do caminho do link como
                     seção; False nos sites em que o link não traz a seção
    excluir_secoes   (opcional) seções que não são coletadas

Para achar o endereço, procure no robots.txt do site as linhas "Sitemap:". Se só houver um
sitemap.xml genérico, ele costuma ser um índice; um dos arquivos listados nele pode ser o de
notícias (ex.: sitemap-news.xml).

Endereços conferidos em 16 e 17/12/2026. Ficaram de fora dos 10 sites previstos no README do grupo:
- Uai: o sitemap de notícias fica em wp-uai.com.br/news_index.xml, e o robots.txt desse domínio
  não permite o acesso;
- Aki.uai: não tem sitemap de notícias, só os sitemaps comuns do WordPress (post-sitemap*.xml);
- Portal VDL: o sitemap de notícias (portalvdl.com.br/sitemap-news.xml) responde 403 Forbidden
  ao nosso robô (17/12/2026);
- Patos Online: a planilha de fontes do professor indica Patos de Minas, mas o site
  patosonline.com cobre Patos, na Paraíba (as notícias da coleta de 17/12/2026 são de cidades
  como Cabedelo e Pombal). Fica fora do escopo, que é Minas Gerais.
"""

# Seções que quase nunca trazem evento de saúde em Minas Gerais: publicidade, opinião, esporte,
# entretenimento, política, economia e o que é de fora do estado. Em 17/12/2026 eram quase três
# quartos do Estado de Minas e do O Tempo. Uma seção nova, que não esteja aqui, continua entrando.
SEM_INTERESSE = [
    "mundo-corporativo", "networking-e-negocios", "empresas", "patrocinado", "conteudo-de-marca",
    "opiniao", "colunistas", "blogs", "pensar", "capa-do-dia",
    "esportes", "sports", "cultura", "entretenimento", "canal-o-tempo", "trends", "turismo", "degusta", "gastronomia",
    "horoscopo", "astrologia", "loterias", "autotempo", "moda-e-beleza", "feminino-e-masculino", "casa-e-decoracao",
    "politica", "economia", "emprego", "tecnologia", "tecnologia-e-games",
    "internacional", "mundo", "sao-paulo",
]

FONTES = [
    {
        "nome": "Estado de Minas",
        # Também existe trends/sitemap-news.xml, mas as notícias de "trends" já vêm neste.
        "sitemap": "https://www.em.com.br/sitemap-news.xml",
        "excluir_secoes": SEM_INTERESSE,
    },
    {
        "nome": "O Tempo",
        # Não aparece no robots.txt; o endereço veio do README do grupo. Guarda cerca de 34 h.
        "sitemap": "https://www.otempo.com.br/sitemap-api/otempo/sitemap_news.xml",
        "excluir_secoes": SEM_INTERESSE,
    },
    {
        "nome": "Correio Sudoeste",
        "sitemap": "https://correiosudoeste.com.br/sitemap-news.xml",
        # O link é só o nome da matéria (correiosudoeste.com.br/titulo-da-noticia).
        "secao_pelo_link": False,
    },
    {
        "nome": "Diário de Uberlândia",
        # O sitemap_gn.php do robots.txt traz as mesmas notícias.
        "sitemap": "https://diariodeuberlandia.com.br/sitemap-news.xml",
        # Links no formato /noticia/42138/...: não trazem a seção.
        "secao_pelo_link": False,
    },
    {
        "nome": "Gazeta de Araçuaí",
        "sitemap": "https://gazetadearacuai.com.br/sitemap-news.xml",
        "secao_pelo_link": False,
    },
    {
        "nome": "Jornal Leopoldinense",
        # Sem sitemap-news.xml; o sitemap_gn.php ("Google News") é o de notícias.
        "sitemap": "https://leopoldinense.com.br/sitemap_gn.php",
        "secao_pelo_link": False,
    },
]