"""Coleta pelo método RSS: lê os feeds de fontes.py, extrai o texto das notícias novas
e salva um JSON por feed em dados/rss/. Só são salvas notícias com texto e sem repetição.

Uso, na raiz do repositório:
    python -m _gp1_coleta.rss.coletar
    python -m _gp1_coleta.rss.coletar --limite 5    (no máximo 5 notícias novas por feed)
"""

import argparse
from collections import Counter

import requests

from _gp1_coleta.comum.acesso import AcessoBloqueado
from _gp1_coleta.comum.armazenamento import (
    carregar_entregues,
    carregar_vistos,
    chave_texto,
    registrar_descartadas,
    salvar_coleta,
    salvar_vistos,
)
from _gp1_coleta.comum.extracao import avaliar_texto, extrair_texto
from _gp1_coleta.comum.noticia import agora, gerar_id, montar_noticia
from _gp1_coleta.rss.feed import ler_feed
from _gp1_coleta.rss.fontes import FONTES

METODO = "rss"


def coletar_fonte(fonte, limite=None):
    nome = fonte["nome"]
    quando = agora()
    try:
        vistos = carregar_vistos(METODO, nome)
    except (ValueError, TypeError):
        # Dá para refazer sem repetir notícias: as já entregues são conferidas logo abaixo.
        print(f"\nAVISO: o arquivo de vistos de {nome} está corrompido e será refeito")
        vistos = set()
    ids_entregues, textos_entregues = carregar_entregues()

    # 1. Descobrir as notícias do feed e separar as que ainda não foram coletadas.
    itens = ler_feed(
        fonte["feed"],
        filtro_link=fonte.get("filtro_link"),
        secao_das_tags=fonte.get("secao_das_tags", True),
        excluir_links=fonte.get("excluir_links", ()),
    )
    novas, conhecidas = [], vistos | ids_entregues
    for item in itens:
        if gerar_id(item["link"]) not in conhecidas:
            conhecidas.add(gerar_id(item["link"]))  # o mesmo link pode vir duas vezes no feed
            novas.append(item)
    a_processar = novas[:limite] if limite else novas
    print(f"\n{nome}: {len(itens)} notícias no feed, {len(novas)} novas, processando {len(a_processar)}")

    # 2. Obter o texto: do próprio feed, se vier completo; senão, da página da notícia.
    #    Só entra em `noticias` o que tem texto e não é cópia de outra já entregue.
    noticias, descartadas, contagem = [], [], Counter()
    for k, item in enumerate(a_processar, 1):
        if item["conteudo"]:
            texto = item["conteudo"]
            status, erro = avaliar_texto(texto, item["link"])
        else:
            r = extrair_texto(item["link"])
            texto, status, erro = r["texto"], r["status_extracao"], r["erro"]

        # Texto igual ao de uma notícia já entregue. Com o mesmo título, é cópia. Com outro título,
        # a extração deve ter pegado um aviso ou o menu do site: conta como falha e é tentada de novo.
        titulo = chave_texto(item["titulo"])
        titulos_com_esse_texto = textos_entregues.get(chave_texto(texto or ""), set())
        if titulo in titulos_com_esse_texto:
            status, erro = "repetida", "mesmo título e texto de uma notícia já entregue"
        elif titulos_com_esse_texto:
            status, erro = "falha", "texto igual ao de uma notícia com outro título (aviso ou menu do site?)"

        if status in ("falha", "repetida"):
            descartadas.append(
                {
                    "id": gerar_id(item["link"]),
                    "link": item["link"],
                    "titulo": item["titulo"],
                    "data_coleta": quando.isoformat(),
                    "motivo": status,
                    "erro": erro,
                }
            )
        else:
            textos_entregues[chave_texto(texto)] = {titulo}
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
        contagem[status] += 1
        print(f"  [{k}/{len(a_processar)}] {status:8} {item['titulo'][:80]}")

    # 3. Salvar a rodada e atualizar o registro. As repetidas entram no registro; as falhas
    #    não, para serem tentadas de novo na próxima coleta.
    arquivo = salvar_coleta(noticias, METODO, nome, quando) if noticias else None
    try:
        registrar_descartadas(descartadas, METODO, nome)
    except OSError as e:  # é só uma anotação: não vale parar a coleta por causa dela
        print(f"AVISO: não foi possível anotar as descartadas de {nome} ({e})")
    repetidas = {d["id"] for d in descartadas if d["motivo"] == "repetida"}
    salvar_vistos(METODO, nome, vistos | {n["id"] for n in noticias} | repetidas)

    print(f"Resumo {nome}: {len(itens)} no feed | {len(novas)} novas | {len(noticias)} entregues | "
          f"processadas por status: {dict(contagem)}")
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
