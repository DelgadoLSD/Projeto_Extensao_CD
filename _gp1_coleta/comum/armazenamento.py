"""Gravação das coletas e registro das notícias já coletadas.

Organização (a pasta dados/ não vai para o git):

    dados/<método>/<fonte>/
        AAAA-MM-DD_HHMMSS.json      as notícias novas de uma rodada de coleta
        vistos_<fonte>.json         ids das notícias dessa fonte já coletadas
        descartadas_<fonte>.jsonl   notícias que não foram entregues, com o motivo

O registro mantém o prefixo "vistos_" porque o Grupo 3 lê as pastas de dados e ignora os
arquivos que começam com ele (_gp3_interface_e_avaliacao/integracao/grupo1.py). As descartadas
ficam em .jsonl, e não em .json, pelo mesmo motivo: ninguém as lê como se fossem notícias.

Para gravar em outro lugar (por exemplo, em testes), defina a variável de ambiente GP1_DADOS
com o caminho desejado antes de rodar.
"""

import hashlib
import json
import os
import re
import time
import unicodedata
from pathlib import Path

from _gp1_coleta.comum.noticia import METODOS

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


def _gravar(arquivo, conteudo):
    """Grava num temporário e troca no fim: uma interrupção não deixa arquivo pela metade."""
    temporario = arquivo.with_suffix(".tmp")
    temporario.write_text(conteudo, encoding="utf-8")
    for _ in range(5):
        try:
            temporario.replace(arquivo)
            return
        except PermissionError:  # no Windows, acontece se outro programa estiver lendo o arquivo
            time.sleep(0.2)
    # Continua em uso: grava direto, sem a proteção do temporário.
    arquivo.write_text(conteudo, encoding="utf-8")
    try:
        temporario.unlink(missing_ok=True)
    except PermissionError:
        pass  # o .tmp que sobrar não atrapalha: é sobrescrito na próxima gravação


def carregar_vistos(metodo, fonte):
    """ids das notícias dessa fonte já coletadas em rodadas anteriores."""
    arquivo = _arquivo_vistos(metodo, fonte)
    if arquivo.exists():
        return set(json.loads(arquivo.read_text(encoding="utf-8")))
    return set()


def salvar_vistos(metodo, fonte, ids):
    """Substitui o registro de ids já coletados dessa fonte."""
    _gravar(_arquivo_vistos(metodo, fonte), json.dumps(sorted(ids)))


def salvar_coleta(noticias, metodo, fonte, quando):
    """Salva as notícias de uma rodada em dados/<método>/<fonte>/<AAAA-MM-DD_HHMMSS>.json.

    Nunca sobrescreve: se já existir um arquivo com esse nome, acrescenta _2, _3...
    """
    arquivo = _sem_sobrescrever(_pasta(metodo, fonte) / f"{quando:%Y-%m-%d_%H%M%S}.json")
    _gravar(arquivo, json.dumps(noticias, ensure_ascii=False, indent=2))
    return arquivo


def chave_texto(texto):
    """Identifica um texto ou título sem diferenciar espaços e quebras de linha (para achar cópias)."""
    return hashlib.sha1(" ".join(texto.split()).encode("utf-8")).hexdigest()


def carregar_entregues():
    """O que já foi salvo para os outros grupos, por todos os métodos e fontes.

    Devolve (ids, textos): os ids das notícias e {chave do texto: chaves dos títulos que o usaram}.
    Um arquivo que não dá para ler é ignorado com um aviso, para não parar a coleta.
    """
    ids, textos = set(), {}
    for metodo in METODOS:
        for arquivo in (PASTA_DADOS / metodo).rglob("*.json"):
            if arquivo.name.startswith("vistos_"):
                continue
            try:
                for n in json.loads(arquivo.read_text(encoding="utf-8-sig")):
                    if n["texto"]:
                        textos.setdefault(chave_texto(n["texto"]), set()).add(chave_texto(n["titulo"] or ""))
                        ids.add(n["id"])
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
                print(f"AVISO: não foi possível ler {arquivo} ({type(e).__name__}); arquivo ignorado")
    return ids, textos


def registrar_descartadas(descartadas, metodo, fonte):
    """Anota as notícias que não foram entregues (dicts com "id" e "motivo"), uma por linha.

    A mesma notícia com o mesmo motivo é anotada uma vez só, mesmo que se repita em várias rodadas.
    """
    if not descartadas:
        return
    arquivo = _pasta(metodo, fonte) / f"descartadas_{slug(fonte)}.jsonl"
    anotadas = set()
    if arquivo.exists():
        for linha in arquivo.read_text(encoding="utf-8", errors="replace").split("\n"):
            try:
                d = json.loads(linha)
                anotadas.add((d["id"], d["motivo"]))
            except (ValueError, TypeError, KeyError):
                continue  # linha cortada por uma interrupção
    with open(arquivo, "a", encoding="utf-8") as f:
        for d in descartadas:
            if (d["id"], d["motivo"]) not in anotadas:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")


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
