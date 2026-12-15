"""Sites coletados pelo método API do WordPress.

Para incluir um site, acrescente um item na lista FONTES:
    nome    nome da fonte, como vai aparecer no campo "fonte" da saída
    api     endereço da lista de posts da API, em geral <site>/wp-json/wp/v2/posts

Antes de incluir, teste o site (robots.txt, se a API respeita os parâmetros, se lista os posts
e se o texto vem preenchido), na raiz do repositório:
    python -m _gp1_coleta.wordpress.api https://site.com.br
"""

FONTES = [
    {
        "nome": "Tribuna de Minas",
        "api": "https://tribunademinas.com.br/wp-json/wp/v2/posts",
    },
    # Sites incluídos em 15/12/2026 para testar o código em outros sites (entrega 3 da etapa).
    {
        # Maior volume do método (52 notícias nas 24 h antes do teste), cobertura estadual.
        "nome": "BHAZ",
        "api": "https://bhaz.com.br/wp-json/wp/v2/posts",
    },
    {
        # A API fica em g37.com.br, mas os links das notícias apontam para portalg37.com.br.
        # O robots.txt dos dois domínios permite o acesso (conferido em 15/12/2026).
        "nome": "G37",
        "api": "https://g37.com.br/wp-json/wp/v2/posts",
    },
]
