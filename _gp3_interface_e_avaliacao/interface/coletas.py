"""O que a coleta automática já fez, o que está fazendo e quando roda de novo, para a tela Coletas.

Só lê: os registros que a coleta agendada do Grupo 1 já grava em dados/logs, um por rodada, os arquivos de
notícias que eles citam e o horário da próxima, que vem do Agendador de Tarefas do Windows. Não grava nada
nem mexe na coleta. Se o texto dos registros mudar, a tela perde detalhes, mas continua abrindo.
"""

from __future__ import annotations

import json
import re
import subprocess
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath

from .dados import RAIZ, NaoEncontrado

TAREFA = "Coleta e analise de noticias - CRIS"  # o nome que está em _gp1_coleta/agendamento/README.md
BRASILIA = timezone(timedelta(hours=-3))
DIAS = 14  # quantos dias a tela mostra
PARADA = timedelta(minutes=15)  # sem escrever por mais que isto, foi interrompida: o modelo desiste de uma notícia antes
ESPERA = timedelta(seconds=90)  # quanto esperar, depois da hora marcada, para dizer que não rodou
PERTO = timedelta(minutes=2)  # quanto uma rodada pode fugir da hora prevista e ainda ser a dela
SEGUNDOS_POR_NOTICIA = 25  # só até existir uma rodada terminada para comparar

# O que se procura nos registros
_MARCO = re.compile(r"^(\d\d/\d\d/\d{4} \d\d:\d\d:\d\d) ===== (.+)$", re.M)
_ENTREGUES = re.compile(r"^Resumo .+ \| (\d+) entregues \|", re.M)
_SALVO = re.compile(r"^Salvo em: (.+\.json)\s*$", re.M)
_SEM_RESPOSTA = re.compile(r"^.+: coleta falhou \(", re.M)
_DIA_LIDO = re.compile(r"^(\d\d/\d\d/\d{4}): ", re.M)
_A_LER = re.compile(r"^\d+ notícias; \d+ já analisadas; (\d+) a analisar agora", re.M)
_LIDA = re.compile(r"^\[\d+/\d+\] +([\d.]+)s +(\S+)", re.M)
_LETRA = {"potencialmente_relevante": "r", "inconclusiva": "i", "nao_relevante": "n"}  # "x": sem resposta válida

_PERGUNTA = f"""
$t = Get-ScheduledTask -TaskName '{TAREFA}' -ErrorAction SilentlyContinue | Select-Object -First 1
if (!$t) {{ '{{}}'; exit }}
$p = ($t | Get-ScheduledTaskInfo).NextRunTime; $g = @($t.Triggers)[0]
@{{ ligada = "$($t.State)" -ne 'Disabled'; proxima = $(if ($p) {{ $p.ToString('s') }}); inicio = $g.StartBoundary
    intervalo = $g.Repetition.Interval }} | ConvertTo-Json -Compress
"""


def perguntar_ao_windows() -> dict | None:
    """A tarefa da coleta no Agendador: {} se ela não existe neste computador, None se não deu para saber."""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PERGUNTA],
                           capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        t = json.loads(r.stdout)
        if not t:
            return {}
        horas, minutos = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", t["intervalo"] or "PT24H").groups()
        return {"ligada": t["ligada"], "inicio": datetime.fromisoformat(t["inicio"]).replace(tzinfo=BRASILIA),
                "cada": timedelta(hours=int(horas or 0), minutes=int(minutos or 0)),
                "proxima": datetime.fromisoformat(t["proxima"]).replace(tzinfo=BRASILIA) if t["proxima"] else None}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        return None


class Coletas:
    def __init__(self, dados: Path, perguntar=perguntar_ao_windows, relogio=lambda: datetime.now(BRASILIA)):
        self.dados = dados
        self.logs = dados / "logs"
        self._perguntar, self._relogio = perguntar, relogio
        self._trava = threading.Lock()
        self._agenda: tuple[float, dict | None] = (0, None)  # (vale até, resposta): perguntar leva mais de 1 s
        self._lidos: dict[str, tuple[int, dict | None]] = {}  # registro: (tamanho, rodada)
        self._ids: dict[Path, list[str]] = {}  # arquivo de notícias: os ids dele

    def estado(self) -> dict:
        """O que muda de um instante para o outro. A tela pergunta o tempo todo: não abre nenhuma notícia."""
        agora, agenda, rodadas = self._ler()
        ativa = rodadas[-1] if rodadas and rodadas[-1]["tipo"] == "andamento" else None
        proxima = _proxima(agenda, rodadas, agora) if agenda else None
        return {"agenda": agenda and {"ligada": agenda["ligada"], "proxima": proxima and proxima.isoformat()},
                "andamento": ativa and _andamento(ativa, rodadas[:-1], agora),
                "ultima": next((_resumo(r) for r in reversed(rodadas) if r is not ativa), None),
                "hoje": _hoje(rodadas, agenda, proxima, agora)}

    def dias(self, noticias: list[dict]) -> list[dict]:
        """As coletas de cada dia, da mais nova para a mais antiga, e as horas em que nenhuma rodou (as de hoje já
        estão em `estado`). `noticias` é a lista da tela Notícias, com a classe que vale agora."""
        agora, agenda, rodadas = self._ler()
        hoje, por_id = agora.date(), {n["id"]: n for n in noticias}
        dias = []
        for atras in range(DIAS):
            dia = hoje - timedelta(days=atras)
            momentos = [{"quando": r["inicio"].isoformat(), **_resumo(r), **self._contagem(r, por_id)}
                        for r in rodadas if r["inicio"].date() == dia]
            if atras:
                momentos += [{"quando": h.isoformat(), "tipo": "perdida"} for h in _perdidas(dia, rodadas, agenda, agora)]
            if momentos:
                momentos.sort(key=lambda m: m["quando"], reverse=True)
                dias.append({"dia": dia.isoformat(), "momentos": momentos})
        return dias

    def uma(self, id_: str, noticias: list[dict]) -> dict:
        """Uma coleta e as notícias que ela trouxe, no formato da tela Notícias."""
        rodada = next((r for r in self._ler()[2] if r["id"] == id_), None)
        if rodada is None:
            raise NaoEncontrado("O registro dessa coleta não está mais em dados/logs.")
        ids = self._trazidas(rodada)
        dela = set(ids or ())
        lidas = [n for n in noticias if n["id"] in dela]
        return {**_resumo(rodada), "noticias": lidas, "por_ler": len(dela) - len(lidas), "sem_arquivo": ids is None}

    # --- Leitura -----------------------------------------------------------

    def _ler(self) -> tuple[datetime, dict | None, list[dict]]:
        agora = self._relogio()
        with self._trava:
            vale_ate, agenda = self._agenda
            if time.monotonic() > vale_ate or (agenda and agenda["proxima"] and agenda["proxima"] <= agora):
                agenda = self._perguntar()
                self._agenda = (time.monotonic() + 300, agenda)
            return agora, agenda, self._rodadas(agora)

    def _rodadas(self, agora: datetime) -> list[dict]:
        """As rodadas registradas, da mais antiga para a mais nova. Só relê o registro que cresceu."""
        rodadas = []
        for arq in sorted(self.logs.glob("*.log"))[-DIAS * 12:]:
            try:
                tamanho = arq.stat().st_size
                if self._lidos.get(arq.name, (None,))[0] != tamanho:
                    self._lidos[arq.name] = (tamanho, _ler_registro(arq))
            except OSError:
                continue
            if rodada := self._lidos[arq.name][1]:
                rodadas.append(dict(rodada))
        for r in rodadas:
            r["tipo"] = "interrompida" if not r["fim"] else "erro" if r["etapas_com_erro"] else "concluida"
        if (rodadas and not rodadas[-1]["fim"] and agora - rodadas[-1]["escrito"] < PARADA
                and (self.logs / "rodada_em_andamento.trava").exists()):
            rodadas[-1]["tipo"] = "andamento"
        return rodadas

    def _trazidas(self, rodada: dict) -> list[str] | None:
        """Os ids das notícias que a rodada trouxe. None se algum arquivo delas não está mais em dados/."""
        ids = []
        for escrito in rodada["arquivos"]:
            arq = self.dados.joinpath(*PureWindowsPath(escrito).parts[-3:])  # método/site/arquivo: o projeto pode mudar de pasta
            try:
                if arq not in self._ids:
                    self._ids[arq] = [n["id"] for n in json.loads(arq.read_text(encoding="utf-8"))]
            except (OSError, ValueError, KeyError, TypeError):
                return None
            ids += self._ids[arq]
        return ids

    def _contagem(self, rodada: dict, por_id: dict[str, dict]) -> dict:
        """Quantas de cada classe e quantas faltam revisar. Durante a coleta, ou sem os arquivos dela, vale o que a IA
        respondeu na hora, que está no registro, e não dá para saber das revisões."""
        ids = None if rodada["tipo"] == "andamento" else self._trazidas(rodada)
        if ids is None:
            return {**{s: rodada["classes"].count(s) for s in "rinx"}, "por_revisar": None}
        lidas = [por_id[i] for i in ids if i in por_id]
        classes = [_LETRA.get(n["classe"], "x") for n in lidas]
        return {**{s: classes.count(s) for s in "rinx"}, "por_revisar": sum(not n["revisao"] for n in lidas)}


def _ler_registro(arquivo: Path) -> dict | None:
    """Uma rodada, pelo registro dela. None se ela não chegou a começar (havia outra em andamento)."""
    texto = arquivo.read_text(encoding="utf-8", errors="replace")
    marcos = [(datetime.strptime(q, "%d/%m/%Y %H:%M:%S").replace(tzinfo=BRASILIA), nome) for q, nome in _MARCO.findall(texto)]
    if not marcos:
        return None
    quando = {nome.split(":")[0]: q for q, nome in reversed(marcos)}  # a primeira vez de cada um
    fim, lidas = quando.get("rodada terminada"), _LIDA.findall(texto)
    coletadas, a_ler = sum(map(int, _ENTREGUES.findall(texto))), sum(map(int, _A_LER.findall(texto)))
    dias = _DIA_LIDO.findall(texto)
    if dias and datetime.strptime(dias[-1], "%d/%m/%Y").date() < marcos[0][0].date():
        a_ler += coletadas  # ainda está no que sobrou de ontem: as de hoje vêm depois
    return {"id": arquivo.stem, "inicio": marcos[0][0], "fim": fim, "fim_da_coleta": quando.get("análise (G2)") or fim,
            "escrito": datetime.fromtimestamp(arquivo.stat().st_mtime, BRASILIA),
            "etapas_com_erro": int(re.search(r"\d+", marcos[-1][1]).group()) if fim else 0,
            "coletadas": coletadas, "arquivos": _SALVO.findall(texto), "sem_resposta": len(_SEM_RESPOSTA.findall(texto)),
            "sem_ollama": "\nOllama fora do ar" in texto, "a_ler": a_ler, "tempos": [float(t) for t, _ in lidas],
            "classes": "".join(_LETRA.get(classe, "x") for _, classe in lidas)}


def _resumo(r: dict) -> dict:
    coleta = (r["fim_da_coleta"] or r["escrito"]) - r["inicio"]
    return {"id": r["id"], "inicio": r["inicio"].isoformat(), "tipo": r["tipo"], "coletadas": r["coletadas"],
            "sem_resposta": r["sem_resposta"], "sem_ollama": r["sem_ollama"], "coleta_s": int(coleta.total_seconds())}


def _andamento(r: dict, anteriores: list[dict], agora: datetime) -> dict:
    """A rodada que está rodando, com a estimativa do tempo que falta para a leitura terminar."""
    lidas, restam = len(r["classes"]), None
    if r["fim_da_coleta"]:
        # A primeira notícia de cada rodada fica fora da conta: demora mais, porque o modelo ainda está carregando.
        antes = [t for a in anteriores for t in a["tempos"][1:]]
        costume = sum(antes) / len(antes) if antes else SEGUNDOS_POR_NOTICIA
        destas = r["tempos"][1:]
        media = (sum(destas) + 5 * costume) / (len(destas) + 5)  # as rodadas de antes firmam a conta no começo
        desta = max(media - (agora - r["escrito"]).total_seconds(), 0)
        restam = round(max(r["a_ler"] - lidas - 1, 0) * media + desta) if r["a_ler"] > lidas else 0
    return {**_resumo(r), "etapa": "leitura" if r["fim_da_coleta"] else "coleta", "a_ler": r["a_ler"], "lidas": lidas,
            "restam_s": restam}


# ---- O horário ------------------------------------------------------------------

def _proxima(agenda: dict, rodadas: list[dict], agora: datetime) -> datetime | None:
    """Quando a coleta deve rodar. A hora que acabou de passar continua valendo até a rodada começar ou por ESPERA.

    O Windows informa a hora marcada. Mas, quando o dia vira com o computador dormindo, ele roda a atrasada assim que
    volta e conta as seguintes a partir dela: em 17/12/2026, depois de uma às 11:48 veio a das 15:48, e não a das 16h.
    """
    marcada, cada = agenda["proxima"], agenda["cada"]
    if not marcada or not cada:
        return marcada
    comecou = lambda m: any(abs(r["inicio"] - m) < PERTO for r in rodadas)
    virada = datetime.combine(agora.date(), agenda["inicio"].timetz())
    primeira = next((r["inicio"] for r in rodadas if r["inicio"] >= virada), None)
    if primeira and primeira - virada > PERTO and rodadas[0]["inicio"] < virada:
        seguinte = primeira + cada
        while comecou(seguinte):
            seguinte += cada
        if agora - ESPERA < seguinte < virada + timedelta(days=1):
            return seguinte
    if agora - (marcada - cada) < ESPERA and not comecou(marcada - cada):
        return marcada - cada
    return marcada


def _hoje(rodadas: list[dict], agenda: dict | None, proxima: datetime | None, agora: datetime) -> list[dict]:
    """Todas as coletas de hoje, na ordem: as que rodaram, as que não rodaram, a próxima e as seguintes.
    Se a próxima já é a primeira de amanhã, ela fecha o dia."""
    hoje = agora.date()
    horas = [(r["inicio"], r["tipo"], r["id"]) for r in rodadas if r["inicio"].date() == hoje]
    horas += [(h, "perdida", None) for h in _perdidas(hoje, rodadas, agenda, agora, proxima)]
    if proxima:
        horas.append((proxima, "proxima", None))
        seguinte = proxima + agenda["cada"]
        while agenda["cada"] and seguinte.date() == hoje:
            horas.append((seguinte, "programada", None))
            seguinte += agenda["cada"]
    return [{"quando": h.isoformat(), "tipo": tipo, "id": id_} for h, tipo, id_ in sorted(horas, key=lambda x: x[0])]


def _perdidas(dia: date, rodadas: list[dict], agenda: dict | None, agora: datetime,
              proxima: datetime | None = None) -> list[datetime]:
    """As horas marcadas de um dia em que nenhuma coleta rodou. A que rodou atrasada conta na hora mais perto dela."""
    if not (agenda and agenda["ligada"] and agenda["cada"] and rodadas):
        return []
    horas = [datetime.combine(dia, agenda["inicio"].timetz())]
    while horas[-1] < horas[0] + timedelta(days=1):
        horas.append(horas[-1] + agenda["cada"])
    mais_perto = lambda quando: min(horas, key=lambda h: abs(h - quando))
    cobertas = {mais_perto(q) for q in [*(r["inicio"] for r in rodadas), proxima] if q and q.date() == dia}
    return [h for h in horas[:-1] if h not in cobertas and rodadas[0]["inicio"] < h < agora - ESPERA
            and not any(r["inicio"] < h < (r["fim"] or r["escrito"]) for r in rodadas)]


COLETAS = Coletas(RAIZ / "dados")
