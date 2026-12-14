"""Gravação das coletas e registro das notícias já coletadas.

Organização (a pasta dados/ não vai para o git):

    dados/<método>/<fonte>/
        AAAA-MM-DD_HHMMSS.json      as notícias novas de uma rodada de coleta
        vistos_<fonte>.json         ids das notícias dessa fonte já coletadas

O registro mantém o prefixo "vistos_" porque o Grupo 3 lê as pastas de dados e ignora os
arquivos que começam com ele (_gp3_interface_e_avaliacao/integracao/grupo1.py).

Para gravar em outro lugar (por exemplo, em testes), defina a variável de ambiente GP1_DADOS
com o caminho desejado antes de rodar.
"""

import json
import os
import re
import unicodedata
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parents[2]
PASTA_DADOS = Path(os.environ.get("GP1_DADOS", RAIZ_REPO / "dados"))


def slug(nome):
    """'G1 Zona da Mata' -> 'g1_zona_da_mata' (para usar em nomes de pastas e arquivos)."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", sem_acento.lower()).strip("_")


def _pasta(metodo, fonte):
    """dados/<método>/<fonte>/, já com os arquivos do formato antigo trazidos para dentro."""
    pasta = PASTA_DADOS / metodo / slug(fonte)
    pasta.mkdir(parents=True, exist_ok=True)
    _migrar_formato_antigo(metodo, fonte, pasta)
    return pasta


def _arquivo_vistos(metodo, fonte):
    return _pasta(metodo, fonte) / f"vistos_{slug(fonte)}.json"


def _sem_sobrescrever(arquivo):
    """Se o arquivo já existir, devolve o mesmo nome com _2, _3... no final."""
    n = 2
    livre = arquivo
    while livre.exists():
        livre = arquivo.with_name(f"{arquivo.stem}_{n}{arquivo.suffix}")
        n += 1
    return livre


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
    """Salva as notícias de uma rodada em dados/<método>/<fonte>/<AAAA-MM-DD_HHMMSS>.json.

    Nunca sobrescreve: se já existir um arquivo com esse nome, acrescenta _2, _3...
    """
    arquivo = _sem_sobrescrever(_pasta(metodo, fonte) / f"{quando:%Y-%m-%d_%H%M%S}.json")
    arquivo.write_text(json.dumps(noticias, ensure_ascii=False, indent=2), encoding="utf-8")
    return arquivo


def _migrar_formato_antigo(metodo, fonte, pasta):
    """Traz para a pasta da fonte os arquivos dela que estiverem no formato antigo.

    No formato antigo (usado até 14/12/2026), tudo ficava solto em dados/<método>/:
        <fonte>_AAAAMMDD_HHMMSS.json  e  vistos_<fonte>.json
    """
    s = slug(fonte)
    padrao = re.compile(rf"^{re.escape(s)}_(\d{{4}})(\d{{2}})(\d{{2}})_(\d{{4,6}})(_\d+)?\.json$")
    movidos = 0
    for arq in (PASTA_DADOS / metodo).glob("*.json"):
        if arq.name == f"vistos_{s}.json":
            destino = pasta / arq.name
            if destino.exists():  # já existe um registro novo: junta os dois
                ids = set(json.loads(destino.read_text(encoding="utf-8")))
                ids |= set(json.loads(arq.read_text(encoding="utf-8")))
                destino.write_text(json.dumps(sorted(ids)), encoding="utf-8")
                arq.unlink()
            else:
                arq.replace(destino)
            movidos += 1
            continue
        m = padrao.match(arq.name)
        if m:
            ano, mes, dia, hora, repeticao = m.groups()
            arq.replace(_sem_sobrescrever(pasta / f"{ano}-{mes}-{dia}_{hora}{repeticao or ''}.json"))
            movidos += 1
    if movidos:
        print(f"({movidos} arquivo(s) antigo(s) de {fonte} movido(s) para {pasta})")
