"""Verificação do robots.txt (usa a biblioteca protego, que entende curingas * e $)."""

from urllib.parse import urlsplit

import requests
from protego import Protego

USER_AGENT = "Mozilla/5.0 (compatible; ColetaNoticiasAcademico/0.1)"
NOME_ROBO = "ColetaNoticiasAcademico"  # nome usado para casar as regras do robots.txt
HEADERS = {"User-Agent": USER_AGENT}

# Cache: um robots.txt por domínio, para não baixar a cada notícia.
_cache = {}


def _carregar(url):
    """Devolve o robots.txt (já interpretado) do domínio da URL, ou None se não deu para obter."""
    partes = urlsplit(url)
    base = f"{partes.scheme}://{partes.netloc}"
    if base not in _cache:
        try:
            resp = requests.get(f"{base}/robots.txt", headers=HEADERS, timeout=15)
        except requests.RequestException:
            _cache[base] = None
            return None
        if resp.status_code == 200:
            _cache[base] = Protego.parse(resp.text)
        elif 400 <= resp.status_code < 500:
            # Sem robots.txt (404 etc.): por convenção, tudo é permitido.
            _cache[base] = Protego.parse("")
        else:
            # Erro de servidor: por prudência, não acessamos.
            _cache[base] = None
    return _cache[base]


def pode_acessar(url):
    """True se o robots.txt do domínio permite que o nosso robô acesse a URL."""
    rp = _carregar(url)
    if rp is None:
        return False
    return rp.can_fetch(url, NOME_ROBO)


def espera_minima(url, padrao=1.0):
    """Segundos a esperar entre requisições ao domínio: o maior entre o crawl-delay e `padrao`."""
    rp = _carregar(url)
    delay = rp.crawl_delay(NOME_ROBO) if rp is not None else None
    return max(padrao, delay or 0)


if __name__ == "__main__":
    # Teste rápido: python robots.py
    for u in [
        "https://www.em.com.br/sitemap-news.xml",
        "https://www.em.com.br/gerais/",
    ]:
        print(u, "->", "permitido" if pode_acessar(u) else "BLOQUEADO", "| espera:", espera_minima(u), "s")
