"""Junta tudo: lê o sitemap, extrai o texto das notícias novas e salva um JSON.

Uso, na raiz do repositório:
    python -m _gp1_coleta.sitemap.coletar
    python -m _gp1_coleta.sitemap.coletar https://www.otempo.com.br/sitemap-api/otempo/sitemap_news.xml "O Tempo"
"""

import sys
from datetime import timedelta

from _gp1_coleta.codigo_em_comum.armazenamento import carregar_vistos, salvar_coleta, salvar_vistos
from _gp1_coleta.codigo_em_comum.extracao import extrair_texto
from _gp1_coleta.codigo_em_comum.noticia import agora, gerar_id, montar_noticia
from _gp1_coleta.sitemap.sitemap import ler_sitemap

METODO = "sitemap"
SITEMAP_PADRAO = "https://www.em.com.br/sitemap-news.xml"
FONTE_PADRAO = "Estado de Minas"
MARGEM = timedelta(hours=1)


def main(sitemap_url=SITEMAP_PADRAO, fonte=FONTE_PADRAO):
    # ids já coletados em rodadas anteriores (evita coletar a mesma notícia duas vezes)
    vistos = carregar_vistos(METODO, fonte)
    quando = agora()

    # 1. Descobrir os links (o sitemap guarda ~2 dias; o filtro por id evita repetidas).
    #    TODO: usar `desde` = data da última coleta - MARGEM, quando houver coleta anterior.
    noticias = ler_sitemap(sitemap_url)
    novas = [n for n in noticias if gerar_id(n["link"]) not in vistos]
    print(f"{fonte}: {len(noticias)} no sitemap, {len(novas)} novas")

    # 2. Extrair o texto de cada nova e montar o formato combinado.
    saida = []
    for i, n in enumerate(novas, 1):
        r = extrair_texto(n["link"])
        saida.append(
            montar_noticia(
                link=n["link"],
                fonte=fonte,
                metodo_coleta=METODO,
                secao=n["secao"],
                titulo=n["titulo"],
                texto=r["texto"],
                data_publicacao=n["data_publicacao"],
                data_coleta=quando,
                status_extracao=r["status_extracao"],
                erro=r["erro"],
            )
        )
        print(f"  [{i}/{len(novas)}] {r['status_extracao']:8} {n['link']}")

    # 3. Salvar o resultado desta rodada e atualizar os ids já vistos.
    #    Aqui todas as notícias processadas entram no registro, inclusive as que falharam.
    arquivo = salvar_coleta(saida, METODO, fonte, quando)
    salvar_vistos(METODO, fonte, vistos | {s["id"] for s in saida})

    # 4. Resumo da rodada (anotem estes números para o README da etapa).
    por_status = {}
    for s in saida:
        por_status[s["status_extracao"]] = por_status.get(s["status_extracao"], 0) + 1
    print(f"\nResumo: {len(noticias)} no sitemap | {len(novas)} novas | status: {por_status}")
    print("Salvo em:", arquivo)


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2:
        main(args[0], args[1])
    else:
        main()
