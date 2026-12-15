"""Extração do texto das notícias e verificação da qualidade do texto extraído.

Baseado no código que a Mari escreveu para o método sitemap (antigo sitemap/extracao.py).
"""

import requests
import trafilatura
from bs4 import BeautifulSoup

from _gp1_coleta.comum.acesso import AcessoBloqueado, baixar

TEXTO_MINIMO = 300  # caracteres; abaixo disso o texto é suspeito. Ajustar olhando os dados.

# Texto -> link da primeira notícia em que apareceu, para detectar o mesmo texto em notícias
# diferentes. Acontece quando o site republica a matéria com outro link (visto no G1) ou quando
# a extração pega o menu do site em vez da matéria (visto na TV Alterosa).
# Vale só durante uma execução do programa.
_textos_vistos = {}


# Elementos de bloco do HTML: cada um vira uma linha do texto. Os outros elementos (links,
# negrito, itálico...) ficam na mesma linha do texto ao redor. As tabelas são tratadas à parte.
BLOCOS = ["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "figcaption",
          "pre", "caption"]

# Marca o fim de cada linha enquanto o HTML é convertido. É o caractere "separador de parágrafo"
# do Unicode, que não aparece no texto das notícias. Não dá para usar "\n" direto, porque o
# próprio código HTML tem quebras de linha que, para o navegador, são só espaços.
_FIM_DE_LINHA = "\u2029"

# Separa as células de uma linha de tabela enquanto o HTML é convertido; no fim, vira tabulação.
# É um caractere da área de "uso privado" do Unicode, que não aparece no texto das notícias.
# Não dá para usar a tabulação direto, porque o último passo da conversão transforma qualquer
# sequência de espaços (inclusive tabulações) num espaço só.
_ENTRE_CELULAS = "\ue000"


def html_para_texto(html):
    """Converte um trecho de HTML em texto (ex.: conteúdo que vem no feed ou na API do WordPress).

    Cada parágrafo, título, item de lista ou legenda vira uma linha. Links, negrito e outras
    marcações no meio da frase não quebram a linha. Em tabelas, cada linha da tabela vira uma
    linha do texto, com as células separadas por tabulação ("\t").

    A tabulação foi escolhida, e não um separador visível como " | ", porque a conferência de
    trechos do Grupo 3 a trata como espaço: um trecho citado de uma linha de tabela
    ("Pátio Savassi R$ 23,00") é reconhecido como cópia exata do texto.
    """
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")

    # Marca onde as linhas terminam: nas quebras <br> e no fim de cada bloco.
    for quebra in soup.find_all("br"):
        quebra.replace_with(_FIM_DE_LINHA)
    for bloco in soup.find_all(BLOCOS):
        bloco.append(_FIM_DE_LINHA)

    # Tabelas: junta as células de cada linha da tabela (<tr>) numa linha só. Dentro de uma célula,
    # as marcas viram espaço, para a linha da tabela não se partir: um cabeçalho
    # "Junho/2026<br>Mercado Mineiro" vira "Junho/2026 Mercado Mineiro", e dois parágrafos na
    # mesma célula ficam separados por um espaço.
    # As linhas são tratadas de trás para a frente para que, numa tabela dentro de outra, a de
    # dentro seja convertida antes da de fora.
    linhas_tabela = soup.find_all("tr")
    linhas_tabela.reverse()
    for linha_tabela in linhas_tabela:
        celulas = []
        for celula in linha_tabela.find_all(["td", "th"], recursive=False):
            celulas.append(" ".join(celula.get_text().split()))
        linha_tabela.replace_with(_ENTRE_CELULAS.join(celulas) + _FIM_DE_LINHA)

    # Separa as linhas pelas marcas. Dentro de cada linha, espaços e quebras de linha do código
    # HTML viram um espaço só. Linhas vazias são descartadas. No fim, a marca entre as células
    # vira tabulação.
    linhas = []
    for linha in soup.get_text().split(_FIM_DE_LINHA):
        linha = " ".join(linha.split())
        if linha != "":
            linhas.append(linha)
    return "\n".join(linhas).replace(_ENTRE_CELULAS, "\t")


def avaliar_texto(texto, link):
    """Classifica um texto já extraído. Devolve (status_extracao, erro).

    status_extracao: "ok", "parcial" (texto curto ou suspeito) ou "falha" (sem texto).
    """
    if not texto:
        return "falha", "texto vazio"
    if len(texto) < TEXTO_MINIMO:
        resultado = ("parcial", f"texto curto ({len(texto)} caracteres)")
    elif _textos_vistos.get(texto, link) != link:
        resultado = ("parcial", "texto idêntico ao de outra notícia (mesma matéria com outro link, "
                                "ou menu do site em vez da matéria)")
    else:
        resultado = ("ok", None)
    _textos_vistos.setdefault(texto, link)
    return resultado


def extrair_texto(link):
    """Baixa a página da notícia e extrai o texto com a trafilatura.

    Devolve sempre um dict: {"texto", "status_extracao", "erro"}.
    """
    try:
        resp = baixar(link)
    except AcessoBloqueado:
        return {"texto": None, "status_extracao": "falha", "erro": "bloqueado pelo robots.txt"}
    except requests.RequestException as e:
        return {"texto": None, "status_extracao": "falha", "erro": f"download: {e}"}

    # with_metadata=True: sem isso a trafilatura 2.x não preenche título e data.
    doc = trafilatura.bare_extraction(resp.content, url=link, with_metadata=True)
    if doc is None or not doc.text:
        return {"texto": None, "status_extracao": "falha", "erro": "trafilatura não encontrou texto"}

    texto = doc.text.strip()
    status, erro = avaliar_texto(texto, link)
    return {"texto": texto, "status_extracao": status, "erro": erro}
