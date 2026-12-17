"""Coleta pelo método sitemap: lê os sitemaps de notícias de fontes.py, extrai o texto das
notícias novas e salva um JSON por site em dados/sitemap/. Só são salvas notícias com texto e
sem repetição. Segue o mesmo fluxo do método RSS (rss/coletar.py).

Uso, na raiz do repositório:
    python -m _gp1_coleta.sitemap.coletar
    python -m _gp1_coleta.sitemap.coletar --limite 5    (no máximo 5 notícias novas por site)
"""

import argparse
from collections import Counter
from datetime import timedelta
from xml.etree.ElementTree import ParseError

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
from _gp1_coleta.comum.extracao import extrair_texto
from _gp1_coleta.comum.noticia import agora, gerar_id, montar_noticia
from _gp1_coleta.sitemap.fontes import FONTES
from _gp1_coleta.sitemap.sitemap import ler_sitemap

METODO = "sitemap"

# O sitemap guarda até 2 dias de notícias. Na primeira coleta de um site, só entra o que saiu nestas
# últimas horas, o mesmo que uma rodada normal traz; o resto é marcado como já visto.
PRIMEIRA_COLETA = timedelta(hours=4)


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

    # 1. Descobrir as notícias do sitemap e separar as que ainda não foram coletadas.
    #    Não é preciso filtrar pela data da última coleta: o sitemap guarda só 1 a 2 dias de
    #    notícias, e o registro de vistas já descarta as que vieram em rodadas anteriores.
    itens = ler_sitemap(fonte["sitemap"], secao_pelo_link=fonte.get("secao_pelo_link", True))
    itens = [i for i in itens if i["secao"] not in fonte.get("excluir_secoes", ())]
    if not vistos:
        vistos = {gerar_id(i["link"]) for i in itens
                  if i["data_publicacao"] and i["data_publicacao"] < quando - PRIMEIRA_COLETA}
    novas, conhecidas = [], vistos | ids_entregues
    for item in itens:
        if gerar_id(item["link"]) not in conhecidas:
            conhecidas.add(gerar_id(item["link"]))  # o mesmo link pode vir duas vezes no sitemap
            novas.append(item)
    a_processar = novas[:limite] if limite else novas
    print(f"\n{nome}: {len(itens)} notícias no sitemap, {len(novas)} novas, processando {len(a_processar)}")

    # 2. Obter o texto da página de cada notícia (o sitemap não traz o texto).
    #    Só entra em `noticias` o que tem texto e não é cópia de outra já entregue.
    noticias, descartadas, contagem = [], [], Counter()
    for k, item in enumerate(a_processar, 1):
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
                    titulo=item["titulo"],  # o título do sitemap é a manchete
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
    #    não, para serem tentadas de novo na próxima coleta (enquanto estiverem no sitemap).
    arquivo = salvar_coleta(noticias, METODO, nome, quando) if noticias else None
    try:
        registrar_descartadas(descartadas, METODO, nome)
    except OSError as e:  # é só uma anotação: não vale parar a coleta por causa dela
        print(f"AVISO: não foi possível anotar as descartadas de {nome} ({e})")
    repetidas = {d["id"] for d in descartadas if d["motivo"] == "repetida"}
    salvar_vistos(METODO, nome, vistos | {n["id"] for n in noticias} | repetidas)

    print(f"Resumo {nome}: {len(itens)} no sitemap | {len(novas)} novas | {len(noticias)} entregues | "
          f"processadas por status: {dict(contagem)}")
    if arquivo:
        print(f"Salvo em: {arquivo}")


def main():
    parser = argparse.ArgumentParser(description="Coleta de notícias pelo método sitemap.")
    parser.add_argument("--limite", type=int, help="máximo de notícias novas processadas por site")
    args = parser.parse_args()

    for fonte in FONTES:
        try:
            coletar_fonte(fonte, args.limite)
        except (AcessoBloqueado, requests.RequestException, ParseError, ValueError) as e:
            # Um site com problema (fora do ar, bloqueado, XML quebrado) não impede os outros.
            print(f"\n{fonte['nome']}: coleta falhou ({e})")


if __name__ == "__main__":
    main()
