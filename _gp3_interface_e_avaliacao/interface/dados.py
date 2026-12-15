"""O que cada tela mostra, pronto para virar JSON. Não sabe nada de HTTP."""

from __future__ import annotations

import hashlib
import io
import json
import re
import tempfile
import threading
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .. import contrato as c
from ..analisador import Analisador, analisar_lote
from ..avaliacao import extracao, fundamentacao
from ..avaliacao.alinhamento import alinhar
from ..avaliacao.avaliar import (NOTICIAS_PADRAO, RAIZ, _pct, avaliar_com_referencias, gravar_csv,
                                 rotulos_modelo, salvar)
from ..avaliacao.comparar import Rodada, comparar, linhas_da_tabela
from ..avaliacao.texto import limpar
from ..integracao import Analise, ErroDeFormato, Noticia, Referencia, coleta, grupo1, grupo2, referencias
from ..integracao.leitura import ler_csv

AVULSAS = "avulsas"  # "rodada" das notícias analisadas pela tela Analisar link
ROTULOS_CAMPO = {"categorias": "Categorias", "doenca_agravo": "Doença ou agravo",
                 "localidade": "Local", "data_evento": "Data do evento", "evento": "Evento"}

ROTULOS_GRUPO = {**c.ROTULOS_CATEGORIA, "nenhuma": "Nenhuma categoria",
                 "categoria não anotada": "Categoria não anotada"}

CAMPOS_EVENTO = ("doenca_agravo", "localidade", "data_evento", "evento")
CAMPOS_ANOTADOS = ("classificacao", "categorias", *CAMPOS_EVENTO, "comentario")


class NaoEncontrado(Exception):
    pass


@dataclass
class Config:
    analisador: Analisador
    noticias: Path = NOTICIAS_PADRAO
    referencias: Path | None = None
    pasta: Path = RAIZ / "dados/gp3"


class Dados:
    def __init__(self, config: Config):
        self.cfg = config
        self._trava = threading.Lock()
        self._noticias = grupo1.carregar(config.noticias)
        self._por_id = {n.id: n for n in self._noticias}
        self._refs_do_arquivo = referencias.carregar(config.referencias) if config.referencias else None

    # --- Rodadas -----------------------------------------------------------

    def rodadas(self) -> dict:
        """Rodadas salvas, da mais nova para a mais antiga."""
        validas, com_erro = [], []
        for arq in sorted(self._arquivos().values(), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                analises = grupo2.carregar(arq)
            except (ErroDeFormato, OSError) as erro:
                com_erro.append({"id": arq.stem, "erro": str(erro)})
                continue
            validas.append({"id": arq.stem, "nome": _nome_da_rodada(arq.stem, analises),
                            "simulada": _simulada(analises)})
        return {"rodadas": validas, "com_erro": com_erro, "analisador": self.cfg.analisador.nome}

    def _arquivos(self) -> dict[str, Path]:
        return {p.stem: p for p in (self.cfg.pasta / "analises").glob("*.json")}

    def _analises(self, rodada: str) -> list[Analise]:
        # O nome só serve de chave: nunca vira caminho de arquivo.
        arquivo = self._arquivos().get(rodada)
        if arquivo is None:
            raise NaoEncontrado("Essa rodada não existe mais.")
        return grupo2.carregar(arquivo)

    # --- Notícias ----------------------------------------------------------

    def lista(self, rodada: str) -> dict:
        analises = self._analises(rodada)
        itens = []
        for a in analises:
            n = self._por_id.get(a.id_noticia)
            if n:
                itens.append({
                    "id": n.id, "titulo": n.titulo, "dia": _dia(n), "classe": a.classificacao,
                    "categorias": _rotulos(a.categorias), "doenca": list(a.doenca_agravo),
                    "local": list(a.localidade)})
        itens.sort(key=lambda x: x["dia"] or "", reverse=True)
        ordem = {c.RELEVANTE: 0, c.INCONCLUSIVA: 1, None: 2, c.NAO_RELEVANTE: 3}
        itens.sort(key=lambda x: ordem[x["classe"]])
        return {"noticias": itens, "sem_noticia": len(analises) - len(itens)}

    def noticia(self, rodada: str, id_: str) -> dict:
        if rodada == AVULSAS:
            noticia, analise = self._avulsa(id_)
            julgamento = None
        else:
            noticia = self._por_id.get(id_)
            analise = next((a for a in self._analises(rodada) if a.id_noticia == id_), None)
            if noticia is None or analise is None:
                raise NaoEncontrado("Essa notícia não está nesta rodada.")
            j = self._julgamentos(rodada, [analise]).get(id_, {})
            julgamento = {"valor": j.get("julgamento", ""), "comentario": j.get("comentario", "")}
        texto, paragrafos, marcados = _marcar(noticia.texto, analise.evidencias)
        return {
            "id": noticia.id, "titulo": noticia.titulo, "link": noticia.link,
            "fonte": noticia.fonte, "dia": _dia(noticia), "paragrafos": paragrafos,
            "classe": analise.classificacao, "evento": analise.evento,
            "doenca": list(analise.doenca_agravo), "local": list(analise.localidade),
            "data_evento": analise.data_evento, "incertezas": list(analise.incertezas),
            "categorias": _rotulos(analise.categorias), "justificativa": analise.justificativa,
            "evidencias": [{"trecho": e, "marcada": i in marcados,
                            "situacao": fundamentacao.conferir_evidencia(e, noticia)}
                           for i, e in enumerate(analise.evidencias, start=1)],
            "fora_do_texto": fundamentacao.fora_do_texto(analise, noticia) if texto else [],
            "problemas": list(analise.problemas), "erro": analise.erro_execucao,
            "modelo": analise.modelo, "prompt": analise.versao_prompt,
            "tempo_s": analise.tempo_inferencia_s,
            "simulada": _simulada([analise]), "julgamento": julgamento,
        }

    # --- Julgamento das justificativas -------------------------------------

    def _arquivo_julgamentos(self, rodada: str) -> Path:
        return self.cfg.pasta / "julgamentos" / f"{rodada}.csv"

    def _julgamentos(self, rodada: str, analises: list[Analise]) -> dict[str, dict]:
        """Só os que valem para a justificativa atual de cada notícia."""
        arquivo = self._arquivo_julgamentos(rodada)
        if not arquivo.exists():
            return {}
        atuais = {a.id_noticia: a.justificativa or "" for a in analises}
        return {k: v for k, v in fundamentacao.ler_julgamentos(arquivo).items()
                if atuais.get(k) == v["justificativa"]}

    def julgar(self, rodada: str, id_: str, valor: str, comentario: str) -> None:
        """Guarda a resposta num CSV que o avaliar.py aceita em --julgamentos."""
        if valor and valor not in fundamentacao.JULGAMENTOS:
            raise ErroDeFormato(f"julgamento desconhecido: {valor!r}")
        with self._trava:
            analises = self._analises(rodada)
            analise = next((a for a in analises if a.id_noticia == id_), None)
            if analise is None:
                raise NaoEncontrado("Essa notícia não está nesta rodada.")
            todos = self._julgamentos(rodada, analises)
            todos[id_] = {"justificativa": analise.justificativa or "", "julgamento": valor,
                          "comentario": comentario}
            arquivo = self._arquivo_julgamentos(rodada)
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            novo = arquivo.with_suffix(".tmp")
            gravar_csv(novo, ("id_noticia", "justificativa", "julgamento", "comentario"),
                       [{"id_noticia": k, **v} for k, v in todos.items()])
            novo.replace(arquivo)  # troca de uma vez: o arquivo nunca fica pela metade

    # --- Julgamento dos eventos --------------------------------------------

    def _arquivo_julgamentos_eventos(self, rodada: str) -> Path:
        # Um por gabarito: o julgamento compara a resposta do modelo com ele.
        gabarito = (self.cfg.referencias or self._arquivo_anotacoes).stem
        return self.cfg.pasta / "julgamentos_eventos" / f"{rodada}__{gabarito}.csv"

    def _eventos(self, analises: list[Analise], refs: list[Referencia] | None) -> dict[str, dict]:
        """{id da notícia: linha da extracao.csv}, só dos eventos que precisam de uma pessoa."""
        if not refs:
            return {}
        _, linhas = extracao.avaliar(alinhar(self._noticias, analises, refs).pares)
        return {x["id_noticia"]: x for x in linhas
                if x["campo"] == extracao.CAMPO_EVENTO and x["resultado"] == extracao.A_JULGAR}

    def _julgamentos_eventos(self, rodada: str, eventos: dict[str, dict]) -> dict[str, dict]:
        """Só os que valem para o gabarito e a resposta atuais."""
        arquivo = self._arquivo_julgamentos_eventos(rodada)
        if not arquivo.exists():
            return {}
        return {k: v for k, v in extracao.ler_julgamentos(arquivo).items()
                if k in eventos and _mesmo_evento(v, eventos[k])}

    def eventos(self, rodada: str) -> dict:
        analises = self._analises(rodada)
        eventos = self._eventos(analises, self._refs_da_rodada(analises))
        julgados = self._julgamentos_eventos(rodada, eventos)
        itens = [{"id": k, "titulo": x["titulo"], "referencia": x["referencia"], "llm": x["llm"],
                  "valor": julgados.get(k, {}).get("julgamento", "")} for k, x in eventos.items()]
        itens.sort(key=lambda x: bool(x["valor"]))  # primeiro os que faltam
        return {"eventos": itens, "simulada": _simulada(analises)}

    def julgar_evento(self, rodada: str, id_: str, referencia: str, llm: str, valor: str) -> None:
        """Guarda a resposta num CSV que o avaliar.py aceita em --julgamentos-eventos."""
        if valor and valor not in extracao.JULGAMENTOS:
            raise ErroDeFormato(f"julgamento desconhecido: {valor!r}")
        with self._trava:
            analises = self._analises(rodada)
            eventos = self._eventos(analises, self._refs_da_rodada(analises))
            if id_ not in eventos:
                raise NaoEncontrado("Não há evento para julgar nessa notícia.")
            if not _mesmo_evento({"referencia": referencia, "llm": llm}, eventos[id_]):
                raise ErroDeFormato("O evento mudou depois que a página abriu. Recarregue a página.")
            todos = self._julgamentos_eventos(rodada, eventos)
            todos[id_] = {"julgamento": valor, "comentario": todos.get(id_, {}).get("comentario", "")}
            arquivo = self._arquivo_julgamentos_eventos(rodada)
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            novo = arquivo.with_suffix(".tmp")
            gravar_csv(novo, ("campo", "id_noticia", "titulo", "referencia", "llm", "julgamento", "comentario"),
                       [{"campo": extracao.CAMPO_EVENTO, "id_noticia": k, "titulo": eventos[k]["titulo"],
                         "referencia": eventos[k]["referencia"], "llm": eventos[k]["llm"],
                         "julgamento": v["julgamento"], "comentario": v["comentario"]}
                        for k, v in todos.items()])
            novo.replace(arquivo)  # troca de uma vez: o arquivo nunca fica pela metade

    # --- Analisar link -----------------------------------------------------

    def analisar(self, link: str = "", texto: str = "", titulo: str = "") -> dict:
        bruta = (coleta.de_texto(texto, titulo, link or None) if texto.strip()
                 else coleta.buscar(link))
        analise = analisar_lote([bruta], self.cfg.analisador)[0]
        convertida = grupo2.converter(analise)
        if convertida.erro_execucao:
            raise ErroDeFormato(f"O modelo não conseguiu analisar a notícia "
                                f"({convertida.erro_execucao}).")
        noticia = grupo1.converter(bruta)
        # Nome do arquivo calculado aqui: o id vem do analisador e não é confiável.
        pasta = self.cfg.pasta / AVULSAS
        pasta.mkdir(parents=True, exist_ok=True)
        self._caminho_avulsa(noticia.id).write_text(
            json.dumps({"noticia": bruta, "analise": analise}, ensure_ascii=False, indent=2),
            encoding="utf-8")
        return self.noticia(AVULSAS, noticia.id)

    def _caminho_avulsa(self, id_: str) -> Path:
        return self.cfg.pasta / AVULSAS / f"{hashlib.sha1(id_.encode()).hexdigest()}.json"

    def _avulsa(self, id_: str) -> tuple[Noticia, Analise]:
        arquivo = self._caminho_avulsa(id_)
        if not arquivo.exists():
            raise NaoEncontrado("Essa notícia não foi analisada ainda.")
        d = json.loads(arquivo.read_text(encoding="utf-8"))
        return grupo1.converter(d["noticia"]), grupo2.converter(d["analise"])

    # --- Anotação do gabarito ----------------------------------------------

    @property
    def _arquivo_anotacoes(self) -> Path:
        return self.cfg.pasta / "anotacoes.csv"

    def _anotacoes(self) -> dict[str, dict[str, str]]:
        """{id da notícia: linha do CSV}."""
        if not self._arquivo_anotacoes.exists():
            return {}
        linhas = [{k: (v or "").strip() for k, v in x.items() if k} for x in ler_csv(self._arquivo_anotacoes)]
        return {x["id_noticia"]: x for x in linhas if x.get("id_noticia")}

    def _a_anotar(self) -> list[Noticia]:
        # Ordem sorteada e sempre a mesma: quem anotar só as primeiras terá uma
        # amostra, e não as mais recentes do portal.
        return sorted((n for n in self._noticias if n.extraida and n.texto.strip()),
                      key=lambda n: hashlib.sha1(n.id.encode()).hexdigest())

    def anotacoes(self) -> dict:
        feitas = self._anotacoes()
        noticias = self._a_anotar()
        return {
            "itens": [{"id": n.id, "titulo": n.titulo, "dia": _dia(n),
                       "classe": feitas.get(n.id, {}).get("classificacao") or None,
                       "situacao": _situacao(feitas.get(n.id))} for n in noticias],
            "sem_texto": len(self._noticias) - len(noticias),
            "arquivo": str(self._arquivo_anotacoes),
        }

    def anotacao(self, id_: str) -> dict:
        """A notícia e o que já foi anotado. Não traz a análise do modelo, para não influenciar."""
        noticias = self._a_anotar()
        i = next((i for i, n in enumerate(noticias) if n.id == id_), None)
        if i is None:
            raise NaoEncontrado("Essa notícia não está na lista de anotação.")
        feitas = self._anotacoes()
        n = noticias[i]
        depois = noticias[i + 1:] + noticias[:i]
        return {
            "id": n.id, "titulo": n.titulo, "link": n.link, "fonte": n.fonte, "dia": _dia(n),
            "paragrafos": [x.strip() for x in n.texto.split("\n") if x.strip()],
            "numero": i + 1, "total": len(noticias),
            "anotacao": {k: feitas.get(id_, {}).get(k, "") for k in CAMPOS_ANOTADOS},
            "categorias": [[k, c.ROTULOS_CATEGORIA[k]] for k in c.CATEGORIAS],
            "proxima": next((x.id for x in depois if _situacao(feitas.get(x.id)) != "completa"), None),
        }

    def anotar(self, id_: str, campos: dict[str, str]) -> dict:
        """Guarda a anotação num CSV que o avaliar.py aceita em --referencias."""
        n = self._por_id.get(id_)
        if n is None:
            raise NaoEncontrado("Essa notícia não está no arquivo de notícias.")
        linha = {k: re.sub(r"\s+", " ", campos.get(k, "")).strip() for k in CAMPOS_ANOTADOS}
        linha.update(id_noticia=n.id, link=n.link or "", titulo=n.titulo)
        referencias.converter_linha_g3(linha, "anotação")  # recusa valor que o avaliador não leria
        with self._trava:
            todas = self._anotacoes()
            todas[n.id] = linha
            if not any(linha[k] for k in CAMPOS_ANOTADOS):
                del todas[n.id]  # desmarcou tudo
            referencias.gravar_csv_g3(self._arquivo_anotacoes, list(todas.values()))
        return {"situacao": _situacao(linha)}

    def arquivo_anotacoes(self) -> bytes:
        if not self._arquivo_anotacoes.exists():
            raise NaoEncontrado("Nenhuma notícia foi anotada ainda.")
        return self._arquivo_anotacoes.read_bytes()

    # --- Avaliação ---------------------------------------------------------

    def _gabarito(self) -> list[Referencia] | None:
        """O arquivo de --referencias ou, sem ele, o que foi anotado na interface."""
        if self.cfg.referencias:
            return self._refs_do_arquivo
        if not self._arquivo_anotacoes.exists():
            return None
        return [x for x in referencias.ler_csv_g3(self._arquivo_anotacoes) if x.classificacao] or None

    def _refs_da_rodada(self, *rodadas: list[Analise]) -> list[Referencia] | None:
        refs = self._gabarito()
        if refs is None or self.cfg.referencias:
            return refs
        # Anotação de notícia que a rodada não tem não é erro: só fica fora.
        comuns = set(self._por_id).intersection(*({a.id_noticia for a in r} for r in rodadas))
        return [x for x in refs if x.id_noticia in comuns] or None

    def _avaliar(self, rodada: str) -> tuple[dict, dict]:
        analises = self._analises(rodada)
        metricas, planilhas = {"modelos": rotulos_modelo(analises)}, {}
        refs = self._refs_da_rodada(analises)
        if refs:
            eventos = self._eventos(analises, refs)
            m, planilhas = avaliar_com_referencias(
                self._noticias, analises, refs, self._julgamentos_eventos(rodada, eventos))
            metricas.update(m)
        metricas["fundamentacao"], planilhas["fundamentacao"] = fundamentacao.avaliar(
            self._noticias, analises, self._julgamentos(rodada, analises))
        return metricas, planilhas

    def avaliacao(self, rodada: str) -> dict:
        m, planilhas = self._avaliar(rodada)
        campos = m.get("extracao", {}).get("campos", {})
        return {
            "analisadas": len(self._analises(rodada)),
            "tem_referencias": "cobertura" in m,
            "sem_texto": m.get("cobertura", {}).get("sem_texto", 0),
            "gabarito_da_interface": "cobertura" in m and not self.cfg.referencias,
            "classificacao": m.get("classificacao"),
            "fundamentacao": m["fundamentacao"],
            "extracao": [{"nome": rotulo,
                          "acerto": (campos.get(k) or {}).get(
                              "taxa_correta" if k == extracao.CAMPO_EVENTO else "acuracia"),
                          "anotadas": (campos.get(k) or {}).get("anotadas", 0),
                          "a_julgar": (campos.get(k) or {}).get("a_julgar", 0)}
                         for k, rotulo in ROTULOS_CAMPO.items()],
            # Os que uma pessoa já julgou ou ainda tem de julgar
            "eventos_para_julgar": sum(x["campo"] == extracao.CAMPO_EVENTO and x["resultado"] == extracao.A_JULGAR
                                       for x in planilhas.get("extracao", [])),
            "erros": [{"id": e["id_noticia"], "titulo": e["titulo"], "referencia": e["referencia"],
                       "modelo": e["llm"] or None} for e in planilhas.get("erros", [])],
        }

    def planilhas(self, rodada: str) -> bytes:
        metricas, planilhas = self._avaliar(rodada)
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "avaliacao"
            salvar(pasta, metricas, **planilhas)
            saida = io.BytesIO()
            with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
                for arq in sorted(pasta.iterdir()):
                    z.write(arq, arq.name)
        return saida.getvalue()

    # --- Comparação --------------------------------------------------------

    def comparacao(self, a: str, b: str) -> dict:
        if a == b:
            raise ErroDeFormato("Escolha duas rodadas diferentes.")
        analises = {id_: self._analises(id_) for id_ in (a, b)}
        refs = self._refs_da_rodada(*analises.values())
        rodadas = [Rodada(id_, x, self._julgamentos(id_, x),
                          self._julgamentos_eventos(id_, self._eventos(x, refs)))
                   for id_, x in analises.items()]
        r = comparar(self._noticias, rodadas, refs)
        da, db = ({x.id_noticia: x.classificacao for x in rd.analises} for rd in rodadas)
        comuns = [n for n in self._noticias if n.id in da and n.id in db]
        # As classes juntas, para a grade formar blocos; a posição é a mesma nas duas.
        ordem = {c.RELEVANTE: 0, c.INCONCLUSIVA: 1, None: 2, c.NAO_RELEVANTE: 3}
        comuns.sort(key=lambda n: ordem[da[n.id]])
        linhas = []
        for nome, valores, formato, melhor in linhas_da_tabela(r):
            linhas.append({"nome": nome, **_celulas(valores, formato, melhor)})
        por_categoria = [{"nome": ROTULOS_GRUPO.get(k, k), "noticias": x["noticias"],
                          **_celulas(list(x["acuracia"].values()), _pct, max)}
                         for k, x in r["por_categoria"].items()]
        gabarito = {x["id_noticia"]: x["referencia"] or None for x in r["diferencas"]}
        return {
            "pares": [{"id": n.id, "titulo": n.titulo, "a": da[n.id], "b": db[n.id],
                       "referencia": gabarito.get(n.id)} for n in comuns],
            "linhas": linhas, "por_categoria": por_categoria,
            "tem_categorias": bool(r["por_categoria"].keys() - {"categoria não anotada"}),
            "contra_a_base": r["contra_a_base"].get(b),
            "fora": list(r["fora_da_comparacao"].values()),
        }


# --- Auxiliares ------------------------------------------------------------

def _simulada(analises: list[Analise]) -> bool:
    return any((a.modelo or "").startswith("mock") for a in analises)


def _mesmo_evento(a: dict, b: dict) -> bool:
    return all(limpar(a[k]) == limpar(b[k]) for k in ("referencia", "llm"))


def _celulas(valores: list, formato, melhor) -> dict:
    """Os valores de uma linha da tabela, já formatados, e quais são os melhores."""
    presentes = [v for v in valores if v is not None]
    alvo = melhor(presentes) if melhor and len(set(presentes)) > 1 else None
    return {"valores": [formato(v).replace(".", ",") for v in valores],
            "melhor": [v is not None and v == alvo for v in valores]}


def _nome_da_rodada(stem: str, analises: list[Analise]) -> str:
    nome = " + ".join(rotulos_modelo(analises)) or stem
    quando = re.search(r"_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)(?:_(\d+))?$", stem)
    if not quando:
        return f"{nome}, {stem}"
    _, mes, dia, h, m, s, n = quando.groups()
    return f"{nome}, {dia}/{mes} às {h}:{m}:{s}" + (f" ({n})" if n else "")


def _situacao(linha: dict[str, str] | None) -> str:
    """Se a anotação está "vazia", "incompleta" ou "completa"."""
    if not linha or not any(linha.get(k) for k in CAMPOS_ANOTADOS):
        return "vazia"
    # Notícia não relevante não precisa dos dados do evento: basta a classe.
    precisa = ("classificacao",) if linha.get("classificacao") == c.NAO_RELEVANTE else (
        "classificacao", "categorias", *CAMPOS_EVENTO)
    return "completa" if all(linha.get(k) for k in precisa) else "incompleta"


def _rotulos(categorias) -> list[str]:
    return [c.ROTULOS_CATEGORIA.get(x, x) for x in categorias]


def _dia(n: Noticia) -> str | None:
    achou = re.match(r"\d{4}-\d\d-\d\d", n.data_publicacao or "")
    return achou.group() if achou else None


def _marcar(texto: str, evidencias) -> tuple[str, list[list[dict]], set[int]]:
    """Divide o texto em parágrafos e pedaços, dizendo de qual evidência é cada pedaço.

    Devolve o texto, [[{"t": pedaço, "n": número da evidência ou 0}]] e os
    números das evidências que foram achadas.
    """
    texto = re.sub(r"[​-‍﻿­]", "", unicodedata.normalize("NFC", texto))
    donos = [0] * len(texto)
    achadas = set()
    for n, e in enumerate(evidencias, start=1):
        posicao = 0
        for pedaco in re.split(r"[\[(]?(?:\.{3,}|…)[\])]?", e):
            padrao = _padrao(pedaco)
            achou = padrao and padrao.search(texto, posicao)
            if achou:
                posicao = achou.end()
                achadas.add(n)
                if pedaco.rstrip()[-1:] == texto[posicao:posicao + 1] != "":
                    posicao += 1  # o ponto final do trecho
                for i in range(achou.start(), posicao):
                    donos[i] = donos[i] or n
    paragrafos, inicio = [], 0
    for linha in texto.split("\n"):
        pedacos = []
        for i, letra in enumerate(linha, start=inicio):
            if pedacos and pedacos[-1]["n"] == donos[i]:
                pedacos[-1]["t"] += letra
            else:
                pedacos.append({"t": letra, "n": donos[i]})
        inicio += len(linha) + 1
        if linha.strip():
            paragrafos.append(pedacos)
    return texto, paragrafos, achadas


def _padrao(trecho: str) -> re.Pattern | None:
    """Expressão que acha o trecho tolerando o mesmo que `avaliacao.texto.limpar`."""
    trecho = re.sub(r"[​-‍﻿­]", "", unicodedata.normalize("NFC", trecho))
    trecho = trecho.strip(" \n\t\"'“”‘’.,;:-–—")
    if not re.search(r"\w", trecho):
        return None
    iguais = ("\"“”„«»", "'‘’", "-‐‑–—")
    partes = []
    for pedaco in re.split(r"(\s+)", trecho):
        if pedaco.isspace():
            partes.append(r"\s+")
            continue
        for letra in pedaco:
            grupo = next((g for g in iguais if letra in g), None)
            partes.append("[" + re.escape(grupo) + "]" if grupo else re.escape(letra))
    return re.compile("".join(partes), re.IGNORECASE)
