"""Acesso aos sites respeitando o robots.txt e um intervalo mínimo entre requisições.

Baseado no código que a Mari escreveu para o método sitemap (antigos sitemap/robots.py e extracao.py).
Usa a biblioteca protego, que entende as regras com curinga (* e $) do robots.txt.
"""

import time
from urllib.parse import urlsplit

import requests
from protego import Protego

USER_AGENT = "Mozilla/5.0 (compatible; ColetaNoticiasAcademico/0.1)"
NOME_ROBO = "ColetaNoticiasAcademico"  # nome usado para casar as regras do robots.txt
HEADERS = {"User-Agent": USER_AGENT}
ESPERA_PADRAO = 1.0  # segundos entre requisições ao mesmo domínio
TIMEOUT = 20  # segundos

_robots = {}  # "https://dominio" -> robots.txt interpretado (ou None se não deu para obter)
_ultimo_acesso = {}  # "https://dominio" -> instante do último acesso


class AcessoBloqueado(Exception):
    """O robots.txt do site não permite acessar a URL."""


def _base(url):
    partes = urlsplit(url)
    return f"{partes.scheme}://{partes.netloc}"


def _robots_do_site(url):
    """Baixa (uma vez por domínio) e interpreta o robots.txt. Devolve None se não deu para obter."""
    base = _base(url)
    if base not in _robots:
        try:
            resp = requests.get(f"{base}/robots.txt", headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException:
            _robots[base] = None
            return None
        if resp.status_code == 200:
            _robots[base] = Protego.parse(resp.text)
        elif 400 <= resp.status_code < 500:
            # Sem robots.txt (404 etc.): por convenção, tudo é permitido.
            _robots[base] = Protego.parse("")
        else:
            # Erro no servidor: por prudência, não acessamos.
            _robots[base] = None
    return _robots[base]


def pode_acessar(url):
    """True se o robots.txt do domínio permite que o nosso robô acesse a URL."""
    rp = _robots_do_site(url)
    return rp is not None and rp.can_fetch(url, NOME_ROBO)


def espera_minima(url):
    """Segundos a esperar entre requisições ao domínio: o maior entre o crawl-delay e ESPERA_PADRAO."""
    rp = _robots_do_site(url)
    delay = rp.crawl_delay(NOME_ROBO) if rp is not None else None
    return max(ESPERA_PADRAO, delay or 0)


def _esperar(url):
    base = _base(url)
    falta = espera_minima(url) - (time.time() - _ultimo_acesso.get(base, 0))
    if falta > 0:
        time.sleep(falta)
    _ultimo_acesso[base] = time.time()


def baixar(url):
    """Baixa uma URL respeitando o robots.txt e o intervalo entre requisições ao mesmo site.

    Devolve o requests.Response. Levanta AcessoBloqueado se o robots.txt não permitir,
    ou requests.RequestException se o download falhar (inclusive status 4xx/5xx).
    """
    if not pode_acessar(url):
        raise AcessoBloqueado(f"robots.txt não permite acessar {url}")
    _esperar(url)
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp
