"""Leitura da API REST do WordPress: os posts publicados depois de um instante, com link, título,
data, seção e texto.

A API fica em <site>/wp-json/wp/v2/posts. Uma requisição traz até 100 posts, já com o texto
completo, então em geral não é preciso visitar a página de cada notícia.

Teste de um site novo (os testes que o README do grupo pede antes de incluir um site),
na raiz do repositório:
    python -m _gp1_coleta.wordpress.api https://tribunademinas.com.br
"""

import sys
from datetime import datetime, timedelta, timezone
from html import unescape
from urllib.parse import urlencode, urlsplit

import requests

from _gp1_coleta.comum.acesso import baixar, pode_acessar
from _gp1_coleta.comum.extracao import TEXTO_MINIMO, html_para_texto
from _gp1_coleta.comum.noticia import FUSO_BRASILIA, agora

POR_PAGINA = 100  # o máximo que o WordPress aceita
MAX_PAGINAS = 10  # trava de segurança: no máximo 1.000 posts por rodada


def endereco_api(site):
    """'https://site.com.br' -> 'https://site.com.br/wp-json/wp/v2/posts'.

    Um endereço que já é da API (com wp-json ou rest_route) é devolvido sem mudança.
    """
    if "wp-json" in site or "rest_route" in site:
        return site
    return site.rstrip("/") + "/wp-json/wp/v2/posts"


def montar_url(endpoint, params):
    """Junta o endereço e os parâmetros. Ex.: montar_url(api, {"page": 2}) -> api + "?page=2".

    É preciso montar a URL aqui porque o baixar() do comum/ recebe só a URL pronta.
    Se o endereço já tiver '?' (ex.: ?rest_route=/wp/v2/posts), os parâmetros entram com '&'.
    """
    if "?" in endpoint:
        separador = "&"
    else:
        separador = "?"
    return endpoint + separador + urlencode(params)


def data_do_post(post):
    """Data de publicação, com fuso horário.

    date_gmt está em UTC (sem o "Z" no final). Se faltar, usa date, que está no horário do site;
    para os sites de Minas, o de Brasília.
    """
    try:
        data = datetime.fromisoformat(post["date_gmt"])
        return data.replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        pass
    try:
        data = datetime.fromisoformat(post["date"])
        return data.replace(tzinfo=FUSO_BRASILIA)
    except (KeyError, TypeError, ValueError):
        return None


def secao_do_post(post):
    """Nomes das categorias do post, separados por vírgula (ex.: "Antena 1 JF, Tribuna no Ar").

    As categorias vêm em post["_embedded"]["wp:term"] porque pedimos _embed=wp:term: na Tribuna,
    o endereço de categorias da API (/wp-json/wp/v2/categories) devolve erro 403.
    wp:term é uma lista de grupos, um por tipo de termo (categorias, tags...).
    """
    if "_embedded" not in post or "wp:term" not in post["_embedded"]:
        return None

    nomes = []
    for grupo in post["_embedded"]["wp:term"]:
        if not isinstance(grupo, list):  # um tipo de termo sem permissão vem como mensagem de erro
            continue
        for termo in grupo:
            if termo.get("taxonomy") == "category":
                nome = unescape(termo.get("name", "")).strip()  # &amp; -> &
                if nome != "":
                    nomes.append(nome)

    if len(nomes) == 0:
        return None
    return ", ".join(nomes)


def converter_post(post):
    """Post como vem da API -> dict com o que a coleta usa: link, título, data, seção e texto."""
    # O título e o texto vêm em HTML, com entidades (ex.: &#8211; no lugar de "–").
    # O html_para_texto, do comum/, tira as tags e converte as entidades.
    titulo = html_para_texto(post["title"]["rendered"])
    titulo = titulo.replace("\n", " ")
    texto = html_para_texto(post["content"]["rendered"])

    return {
        "link": post["link"].strip(),
        "titulo": titulo,
        "data_publicacao": data_do_post(post),
        "secao": secao_do_post(post),
        "conteudo": texto,
    }


def ler_posts(endpoint, desde):
    """Pede à API os posts publicados depois de `desde` (datetime com fuso) e devolve uma lista de dicts:
        {"link", "titulo", "data_publicacao" (datetime ou None), "secao", "conteudo" (texto; "" se vazio)}

    Pede as páginas seguintes enquanto houver (cabeçalho X-WP-TotalPages), até MAX_PAGINAS.
    Levanta AcessoBloqueado (robots.txt), requests.RequestException (download)
    ou ValueError (resposta que não é uma lista de posts).
    """
    params = {
        # Horário de Brasília com o fuso explícito (ex.: 2026-12-14T09:30:00-03:00). Testado na
        # Tribuna em 15/12/2026: a API entende certo com fuso, com "Z" (UTC) e sem fuso.
        "after": desde.astimezone(FUSO_BRASILIA).isoformat(timespec="seconds"),
        "per_page": POR_PAGINA,
        "_embed": "wp:term",  # inclui o nome das categorias, para o campo secao
        "page": 1,
    }

    # Notícias encontradas, indexadas pelo link. Se sair um post novo enquanto lemos as páginas,
    # os outros "escorregam" uma posição e um deles pode vir em duas páginas; indexar pelo link
    # evita guardá-lo duas vezes.
    noticias = {}

    for pagina in range(1, MAX_PAGINAS + 1):
        params["page"] = pagina
        resposta = baixar(montar_url(endpoint, params))
        posts = resposta.json()
        if not isinstance(posts, list):
            raise ValueError("a API não devolveu uma lista de posts: " + str(posts)[:200])

        quantas_novas = 0  # posts desta página que não vieram em páginas anteriores
        veio_post_antigo = False  # se algum post desta página foi publicado antes de `desde`
        for post in posts:
            noticia = converter_post(post)
            if noticia["link"] == "":
                continue
            if noticia["link"] not in noticias:
                noticias[noticia["link"]] = noticia
                quantas_novas += 1
            data = noticia["data_publicacao"]
            if data is not None and data <= desde:
                veio_post_antigo = True

        # Sinais de que a API ignora os parâmetros (a da Uai devolve sempre os mesmos 10 posts).
        # Nos dois casos as páginas seguintes não trariam nada útil. Os posts já lidos são
        # mantidos: o registro de vistos descarta os que já foram coletados.
        # 1. A API devolve do mais novo para o mais antigo. Um post anterior a `desde` indica
        #    que ela ignorou o parâmetro after.
        if veio_post_antigo:
            print("  aviso: a API devolveu posts anteriores ao pedido; parece ignorar o parâmetro after")
            break
        # 2. Uma página só com posts que já vieram antes indica que ela ignorou o parâmetro page.
        if len(posts) > 0 and quantas_novas == 0:
            print("  aviso: a API repetiu os posts da página anterior; parece ignorar o parâmetro page")
            break

        # Acabaram as páginas? O cabeçalho X-WP-TotalPages diz quantas são. Se o site não mandar
        # esse cabeçalho, uma página incompleta indica que é a última.
        total_paginas = resposta.headers.get("X-WP-TotalPages")
        if total_paginas is not None:
            if pagina >= int(total_paginas):
                break
        else:
            if len(posts) < POR_PAGINA:
                break

        if pagina == MAX_PAGINAS:
            print(f"  aviso: parou em {MAX_PAGINAS} páginas ({MAX_PAGINAS * POR_PAGINA} posts); pode haver mais")

    return list(noticias.values())


def data_para_exibir(data):
    """datetime -> '15/12 09:30', no horário de Brasília."""
    if data is None:
        return "sem data"
    return data.astimezone(FUSO_BRASILIA).strftime("%d/%m %H:%M")


def diagnosticar(site):
    """Os testes que o README do grupo pede antes de incluir um site. Só mostra os resultados."""
    endpoint = endereco_api(site)
    print("API:", endpoint)

    # 1. O robots.txt permite acessar a API?
    if not pode_acessar(endpoint):
        print("O robots.txt não permite acessar a API (ou não foi possível lê-lo).")
        return
    print("robots.txt permite acessar a API: sim")

    # 2. A API respeita os parâmetros? Pedimos 5 posts e conferimos quantos vieram.
    resposta = baixar(montar_url(endpoint, {"per_page": 5, "_embed": "wp:term"}))
    posts = resposta.json()
    if not isinstance(posts, list):
        print("A resposta não é uma lista de posts:", str(posts)[:200])
        return
    if len(posts) == 5:
        print("Pedidos 5 posts, vieram 5. Respeita os parâmetros: sim")
    else:
        print(f"Pedidos 5 posts, vieram {len(posts)}. Respeita os parâmetros: NÃO, a API parece ignorá-los")

    # 3. A API lista os posts?
    print("Total de posts no site (X-WP-Total):", resposta.headers.get("X-WP-Total", "não informado"))
    if len(posts) == 0:
        print("A API não listou nenhum post.")
        return

    # 4. O texto vem preenchido?
    print(f"Posts mais recentes (texto com menos de {TEXTO_MINIMO} caracteres leva a coleta a usar a trafilatura):")
    for post in posts:
        noticia = converter_post(post)
        print(f"  {data_para_exibir(noticia['data_publicacao'])} | {len(noticia['conteudo'])} caracteres | "
              f"{noticia['secao']} | {noticia['titulo'][:60]}")

    # 5. O robots.txt permite as páginas das notícias? Elas só são visitadas quando o texto vem
    #    vazio ou curto. Em alguns sites, ficam em outro domínio (ex.: G37).
    link = converter_post(posts[0])["link"]
    dominio = urlsplit(link).netloc
    if pode_acessar(link):
        print(f"robots.txt permite as páginas das notícias ({dominio}): sim")
    else:
        print(f"robots.txt permite as páginas das notícias ({dominio}): NÃO")

    # 6. Volume: quantos posts nas últimas 24 h, pedindo com o parâmetro after, como a coleta faz.
    ultimas_24h = ler_posts(endpoint, agora() - timedelta(hours=24))
    print("Posts nas últimas 24 h:", len(ultimas_24h))


if __name__ == "__main__":
    # Site a testar: o que vier na linha de comando ou, se não vier nenhum, a Tribuna.
    if len(sys.argv) > 1:
        site = sys.argv[1]
    else:
        site = "https://tribunademinas.com.br"

    try:
        diagnosticar(site)
    except (requests.RequestException, ValueError, KeyError) as e:
        print("Falhou:", e)
