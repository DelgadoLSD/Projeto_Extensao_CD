"""Coleta pelo método RSS: lê os feeds de fontes.py, extrai o texto das notícias novas
e salva um JSON por feed em dados/rss/.

Uso, na raiz do repositório:
    python -m _gp1_coleta.rss.coletar
    python -m _gp1_coleta.rss.coletar --limite 5    (no máximo 5 notícias novas por feed)
"""

import argparse
from collections import Counter

import requests

from _gp1_coleta.codigo_em_comum.acesso import AcessoBloqueado
from _gp1_coleta.codigo_em_comum.armazenamento import carregar_vistos, salvar_coleta, salvar_vistos
from _gp1_coleta.codigo_em_comum.extracao import avaliar_texto, extrair_texto
from _gp1_coleta.codigo_em_comum.noticia import agora, gerar_id, montar_noticia
from _gp1_coleta.rss.feed import ler_feed
from _gp1_coleta.rss.fontes import FONTES

METODO = "rss"


def coletar_fonte(fonte, limite=None):
    nome = fonte["nome"]
    quando = agora()
    vistos = carregar_vistos(METODO, nome)

    # 1. Descobrir as notícias do feed e separar as que ainda não foram coletadas.
    itens = ler_feed(
        fonte["feed"],
        filtro_link=fonte.get("filtro_link"),
        secao_das_tags=fonte.get("secao_das_tags", True),
        excluir_links=fonte.get("excluir_links", ()),
    )
    novas = [i for i in itens if gerar_id(i["link"]) not in vistos]
    a_processar = novas[:limite] if limite else novas
    print(f"\n{nome}: {len(itens)} notícias no feed, {len(novas)} novas, processando {len(a_processar)}")

    # 2. Obter o texto: do próprio feed, se vier completo; senão, da página da notícia.
    noticias = []
    for k, item in enumerate(a_processar, 1):
        if item["conteudo"]:
            texto = item["conteudo"]
            status, erro = avaliar_texto(texto, item["link"])
        else:
            r = extrair_texto(item["link"])
            texto, status, erro = r["texto"], r["status_extracao"], r["erro"]

        noticias.append(
            montar_noticia(
                link=item["link"],
                fonte=nome,
                metodo_coleta=METODO,
                secao=item["secao"],
                titulo=item["titulo"],  # o título do feed é a manchete; o da página vem com " | G1"
                texto=texto,
                data_publicacao=item["data_publicacao"],
                data_coleta=quando,
                status_extracao=status,
                erro=erro,
            )
        )
        print(f"  [{k}/{len(a_processar)}] {status:7} {item['titulo'][:80]}")

    # 3. Salvar a rodada e atualizar o registro. Falhas não entram no registro:
    #    são tentadas de novo na próxima coleta.
    arquivo = salvar_coleta(noticias, METODO, nome, quando) if noticias else None
    salvar_vistos(METODO, nome, vistos | {n["id"] for n in noticias if n["status_extracao"] != "falha"})

    contagem = dict(Counter(n["status_extracao"] for n in noticias))
    print(f"Resumo {nome}: {len(itens)} no feed | {len(novas)} novas | processadas por status: {contagem}")
    if arquivo:
        print(f"Salvo em: {arquivo}")


def main():
    parser = argparse.ArgumentParser(description="Coleta de notícias pelo método RSS.")
    parser.add_argument("--limite", type=int, help="máximo de notícias novas processadas por feed")
    args = parser.parse_args()

    for fonte in FONTES:
        try:
            coletar_fonte(fonte, args.limite)
        except (AcessoBloqueado, requests.RequestException, ValueError) as e:
            print(f"\n{fonte['nome']}: coleta falhou ({e})")


if __name__ == "__main__":
    main()
