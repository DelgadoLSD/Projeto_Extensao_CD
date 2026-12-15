"""Coleta pelo método API do WordPress: pede à API de cada site de fontes.py os posts publicados
desde a última coleta, separa os que ainda não foram coletados e salva um JSON por site em
dados/api_wordpress/. Como no RSS, só são salvas notícias com texto e sem repetição.

Uso, na raiz do repositório:
    python -m _gp1_coleta.wordpress.coletar
    python -m _gp1_coleta.wordpress.coletar --limite 5    (no máximo 5 notícias novas por site)
"""

import argparse
from datetime import datetime, timedelta

import requests

from _gp1_coleta.comum.acesso import AcessoBloqueado
from _gp1_coleta.comum.armazenamento import PASTA_DADOS, slug
from _gp1_coleta.comum.armazenamento import carregar_vistos, salvar_coleta, salvar_vistos
from _gp1_coleta.comum.armazenamento import carregar_entregues, chave_texto, registrar_descartadas
from _gp1_coleta.comum.extracao import TEXTO_MINIMO, avaliar_texto, extrair_texto
from _gp1_coleta.comum.noticia import FUSO_BRASILIA, agora, gerar_id, montar_noticia
from _gp1_coleta.wordpress.api import ler_posts
from _gp1_coleta.wordpress.fontes import FONTES

METODO = "api_wordpress"
# A busca começa no mais antigo destes dois instantes:
MARGEM = timedelta(hours=1)  # 1 h antes da última coleta, para não perder nada após um intervalo longo
JANELA = timedelta(hours=24)  # 24 h antes de agora, para a primeira coleta e para tentar de novo as falhas


def ultima_coleta(fonte):
    """Instante da última rodada que salvou notícias dessa fonte, tirado do nome do arquivo
    (AAAA-MM-DD_HHMMSS.json, no horário de Brasília). None se ainda não houver nenhuma.

    Uma rodada sem notícias novas não salva arquivo, então este instante pode ser anterior à
    última rodada de fato. Isso só alarga a busca, e os repetidos são descartados pelo registro.
    """
    pasta = PASTA_DADOS / METODO / slug(fonte)

    # Os arquivos das rodadas se chamam AAAA-MM-DD_HHMMSS.json, às vezes com _2, _3... no final.
    # Nesse formato, comparar os nomes como texto é o mesmo que comparar as datas.
    mais_recente = None
    for arquivo in pasta.glob("????-??-??_??????*.json"):
        nome = arquivo.name[:17]  # só a parte AAAA-MM-DD_HHMMSS
        if mais_recente is None or nome > mais_recente:
            mais_recente = nome

    if mais_recente is None:
        return None
    data = datetime.strptime(mais_recente, "%Y-%m-%d_%H%M%S")
    return data.replace(tzinfo=FUSO_BRASILIA)


def inicio_da_busca(fonte, quando):
    """A partir de quando pedir os posts à API: o mais antigo entre (última coleta - MARGEM)
    e (agora - JANELA).

    - Com coletas de 4 em 4 horas, vale a JANELA de 24 h. As notícias que falharam ficam nela por
      até 24 h e são tentadas de novo nas rodadas seguintes, como no RSS, em que elas são tentadas
      de novo enquanto estiverem no feed.
    - Se a coleta ficar mais de um dia sem rodar, vale a última coleta: a API devolve tudo o que
      foi publicado desde então, e nada se perde.
    """
    inicio = quando - JANELA
    ultima = ultima_coleta(fonte)
    if ultima is not None and ultima - MARGEM < inicio:
        inicio = ultima - MARGEM
    return inicio


def obter_texto(item):
    """Texto da notícia: o que veio da API. Se vier vazio ou curto, tenta a página da notícia
    com a trafilatura.

    Devolve um dict no mesmo formato do extrair_texto() do comum/: {"texto", "status_extracao", "erro"}.
    """
    texto = item["conteudo"]
    link = item["link"]

    # Caso normal: a API trouxe o texto completo.
    if len(texto) >= TEXTO_MINIMO:
        status, erro = avaliar_texto(texto, link)
        return {"texto": texto, "status_extracao": status, "erro": erro}

    # Texto vazio ou quase vazio na API: visto na Terra do Mandu (posts de vídeo) e na Gazeta do
    # Triângulo. O texto da página só substitui o da API se tiver pelo menos o dobro do tamanho,
    # porque a página sempre traz algo a mais (título, avisos do site) e o texto da API é mais limpo.
    # Ex.: um obituário da Tribuna tinha cerca de 260 caracteres na API e 430 na página; a diferença
    # era o título e o aviso "Veja mais da Tribuna no Google / Adicione a Tribuna de Minas...".
    pagina = extrair_texto(link)
    if pagina["status_extracao"] != "falha" and len(pagina["texto"]) >= 2 * len(texto):
        return pagina

    # A página não ajudou. Se a API trouxe algum texto, fica com ele (status "parcial": texto curto).
    if texto != "":
        status, erro = avaliar_texto(texto, link)
        return {"texto": texto, "status_extracao": status, "erro": erro}

    # Nem a API nem a página trouxeram texto.
    return {"texto": None, "status_extracao": "falha", "erro": "texto vazio na API; na página: " + pagina["erro"]}


def conferir_repeticao(item, resultado, textos_entregues):
    """Confere se o texto obtido é igual ao de uma notícia já entregue, por qualquer método.
    É a mesma regra do RSS.

    - Mesmo texto e mesmo título: a notícia é uma cópia (status "repetida").
    - Mesmo texto com outro título: provavelmente a extração pegou um aviso ou o menu do site em
      vez da matéria (status "falha"; é tentada de novo na próxima coleta).

    textos_entregues: {chave do texto: chaves dos títulos que o usaram}, de carregar_entregues().
    Devolve o resultado, com o status e o erro trocados quando for o caso.
    """
    if resultado["texto"] is None:
        return resultado

    titulos_com_esse_texto = textos_entregues.get(chave_texto(resultado["texto"]), set())
    if chave_texto(item["titulo"]) in titulos_com_esse_texto:
        return {"texto": resultado["texto"], "status_extracao": "repetida",
                "erro": "mesmo título e texto de uma notícia já entregue"}
    if len(titulos_com_esse_texto) > 0:
        return {"texto": resultado["texto"], "status_extracao": "falha",
                "erro": "texto igual ao de uma notícia com outro título (aviso ou menu do site?)"}
    return resultado


def coletar_fonte(fonte, limite=None):
    nome = fonte["nome"]
    quando = agora()
    try:
        vistos = carregar_vistos(METODO, nome)  # ids das notícias já coletadas em rodadas anteriores
    except (ValueError, TypeError):
        # Dá para refazer sem repetir notícias: as já entregues são conferidas logo abaixo.
        print(f"\nAVISO: o arquivo de vistos de {nome} está corrompido e será refeito")
        vistos = set()
    # Tudo o que já foi entregue aos outros grupos, por todos os métodos e sites: ids e textos.
    ids_entregues, textos_entregues = carregar_entregues()
    desde = inicio_da_busca(nome, quando)

    # 1. Pedir à API os posts publicados desde `desde`.
    print(f"\n{nome}: pedindo os posts publicados desde {desde.strftime('%d/%m/%Y %H:%M')}")
    itens = ler_posts(fonte["api"], desde)

    # 2. Separar os que ainda não foram coletados nem entregues por outro método.
    novas = []
    for item in itens:
        id_noticia = gerar_id(item["link"])
        if id_noticia not in vistos and id_noticia not in ids_entregues:
            novas.append(item)

    if limite is not None:
        a_processar = novas[:limite]
    else:
        a_processar = novas
    print(f"{len(itens)} posts na API, {len(novas)} novos, processando {len(a_processar)}")

    # 3. Obter o texto de cada notícia nova. Só é entregue o que tem texto e não é cópia de uma
    #    notícia já entregue; o resto fica anotado em descartadas_<site>.jsonl, com o motivo.
    noticias = []
    descartadas = []
    contagem = {"ok": 0, "parcial": 0, "falha": 0, "repetida": 0}
    contador = 0
    for item in a_processar:
        contador += 1
        resultado = obter_texto(item)
        resultado = conferir_repeticao(item, resultado, textos_entregues)
        status = resultado["status_extracao"]

        if status == "falha" or status == "repetida":
            descartadas.append({
                "id": gerar_id(item["link"]),
                "link": item["link"],
                "titulo": item["titulo"],
                "data_coleta": quando.isoformat(),
                "motivo": status,
                "erro": resultado["erro"],
            })
        else:
            # Entra na lista de textos entregues, para achar cópias nesta mesma rodada.
            textos_entregues[chave_texto(resultado["texto"])] = {chave_texto(item["titulo"])}
            noticia = montar_noticia(
                link=item["link"],
                fonte=nome,
                metodo_coleta=METODO,
                secao=item["secao"],
                titulo=item["titulo"],
                texto=resultado["texto"],
                data_publicacao=item["data_publicacao"],
                data_coleta=quando,
                status_extracao=status,
                erro=resultado["erro"],
            )
            noticias.append(noticia)

        contagem[status] += 1
        print(f"  [{contador}/{len(a_processar)}] {status} {item['titulo'][:80]}")

    # 4. Salvar as notícias entregues da rodada, se houver alguma, e anotar as descartadas.
    arquivo = None
    if len(noticias) > 0:
        arquivo = salvar_coleta(noticias, METODO, nome, quando)
    try:
        registrar_descartadas(descartadas, METODO, nome)
    except OSError as e:  # é só uma anotação: não vale parar a coleta por causa dela
        print(f"AVISO: não foi possível anotar as descartadas de {nome} ({e})")

    # 5. Atualizar o registro de notícias já coletadas. Como no RSS, as entregues e as repetidas
    #    entram no registro; as falhas não: são tentadas de novo nas próximas coletas, enquanto
    #    estiverem na janela de busca.
    for noticia in noticias:
        vistos.add(noticia["id"])
    for descartada in descartadas:
        if descartada["motivo"] == "repetida":
            vistos.add(descartada["id"])
    salvar_vistos(METODO, nome, vistos)

    # 6. Resumo da rodada.
    print(f"Resumo {nome}: {len(itens)} na API | {len(novas)} novos | {len(noticias)} entregues | "
          f"ok: {contagem['ok']}, parcial: {contagem['parcial']}, falha: {contagem['falha']}, "
          f"repetida: {contagem['repetida']}")
    if arquivo is not None:
        print("Salvo em:", arquivo)


def main():
    parser = argparse.ArgumentParser(description="Coleta de notícias pelo método API do WordPress.")
    parser.add_argument("--limite", type=int, help="máximo de notícias novas processadas por site")
    args = parser.parse_args()

    for fonte in FONTES:
        try:
            coletar_fonte(fonte, args.limite)
        except (AcessoBloqueado, requests.RequestException, ValueError, KeyError) as e:
            # O erro em um site não impede a coleta dos outros.
            print(f"\n{fonte['nome']}: coleta falhou ({e})")


if __name__ == "__main__":
    main()
