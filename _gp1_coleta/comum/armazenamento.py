"""Gravação das coletas e registro das notícias já coletadas, em dados/<método>/.

A pasta dados/ não vai para o git. Para gravar em outro lugar (por exemplo, em testes),
defina a variável de ambiente GP1_DADOS com o caminho desejado antes de rodar.
"""

import json
import os
import re
import unicodedata
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parents[2]
PASTA_DADOS = Path(os.environ.get("GP1_DADOS", RAIZ_REPO / "dados"))


def slug(nome):
    """'G1 Zona da Mata' -> 'g1_zona_da_mata' (para usar em nomes de arquivo)."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", sem_acento.lower()).strip("_")


def _pasta(metodo):
    pasta = PASTA_DADOS / metodo
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _arquivo_vistos(metodo, fonte):
    return _pasta(metodo) / f"vistos_{slug(fonte)}.json"


def carregar_vistos(metodo, fonte):
    """ids das notícias dessa fonte já coletadas em rodadas anteriores."""
    arquivo = _arquivo_vistos(metodo, fonte)
    if arquivo.exists():
        return set(json.loads(arquivo.read_text(encoding="utf-8")))
    return set()


def salvar_vistos(metodo, fonte, ids):
    """Substitui o registro de ids já coletados dessa fonte."""
    _arquivo_vistos(metodo, fonte).write_text(json.dumps(sorted(ids)), encoding="utf-8")


def salvar_coleta(noticias, metodo, fonte, quando):
    """Salva as notícias de uma rodada em dados/<método>/<fonte>_<AAAAMMDD_HHMMSS>.json.

    Nunca sobrescreve: se já existir um arquivo com esse nome, acrescenta _2, _3...
    """
    base = f"{slug(fonte)}_{quando:%Y%m%d_%H%M%S}"
    arquivo = _pasta(metodo) / f"{base}.json"
    n = 2
    while arquivo.exists():
        arquivo = _pasta(metodo) / f"{base}_{n}.json"
        n += 1
    arquivo.write_text(json.dumps(noticias, ensure_ascii=False, indent=2), encoding="utf-8")
    return arquivo
