"""Carrega uma versão de prompt e preenche os marcadores com a notícia."""

from functools import lru_cache

from .config import PASTA_PROMPTS

# Marcador do usuario.txt -> campo da notícia do G1.
MARCADORES = {
    "{{titulo}}": "titulo",
    "{{fonte}}": "fonte",
    "{{data_publicacao}}": "data_publicacao",
    "{{texto}}": "texto",
}


@lru_cache(maxsize=None)
def carregar(versao: str) -> tuple[str, str]:
    """Devolve (sistema, modelo_usuario) da versão, ex.: "v2_criterios"."""
    pasta = PASTA_PROMPTS / versao
    if not pasta.is_dir():
        disponiveis = sorted(p.name for p in PASTA_PROMPTS.iterdir() if p.is_dir())
        raise ValueError(f"prompt {versao!r} não existe. Disponíveis: {disponiveis}")
    sistema = (pasta / "sistema.txt").read_text(encoding="utf-8")
    usuario = (pasta / "usuario.txt").read_text(encoding="utf-8")
    if "[[A PREENCHER" in sistema:
        raise ValueError(f"o prompt {versao!r} ainda tem espaços [[A PREENCHER]] e não pode ser usado")
    return sistema, usuario


def montar(versao: str, noticia: dict) -> tuple[str, str]:
    """Devolve (mensagem de sistema, mensagem do usuário) para a notícia.

    Usa str.replace, e não str.format, porque os prompts têm chaves { } no
    exemplo de JSON.
    """
    sistema, usuario = carregar(versao)
    for marcador, campo in MARCADORES.items():
        valor = noticia.get(campo)
        usuario = usuario.replace(marcador, str(valor) if valor else "não informado")
    return sistema, usuario
