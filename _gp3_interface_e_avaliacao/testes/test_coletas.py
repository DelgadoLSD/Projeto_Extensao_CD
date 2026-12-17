"""A tela Coletas, com registros de mentira no formato dos que a coleta agendada grava em dados/logs."""

import http.client
import json
import os
import subprocess
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from .. import contrato as c
from ..interface import servidor
from ..interface.coletas import BRASILIA, Coletas, perguntar_ao_windows
from ..interface.dados import Config, Dados, NaoEncontrado
from ..mock.analisador_mock import AnalisadorMock

CLASSES = {"r": c.RELEVANTE, "i": c.INCONCLUSIVA, "n": c.NAO_RELEVANTE, "x": "None"}


def em(dia, hora, minuto=0, segundo=0):
    return datetime(2026, 12, dia, hora, minuto, segundo, tzinfo=BRASILIA)


def noticia(id_, classe, revisada=False):
    return {"id": id_, "classe": CLASSES.get(classe), "revisao": {"acertou": "sim"} if revisada else None}


class Base(unittest.TestCase):
    """O computador de mentira: quinta, 17/12, às 17h, com a coleta marcada de 4 em 4 horas desde o dia 16."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)
        (self.pasta / "logs").mkdir()
        self.agora, self.perguntas = em(17, 17), 0
        self.agenda = {"ligada": True, "inicio": em(16, 0), "cada": timedelta(hours=4), "proxima": em(17, 20)}
        self.coletas = Coletas(self.pasta, self.perguntar, lambda: self.agora)

    def perguntar(self):
        self.perguntas += 1
        return self.agenda

    def rodada(self, inicio, ids="", classes="", ate="fim", sobra=0, com_erro=0, ollama=True, fora_do_ar=0, escrito=None):
        """Grava o registro de uma rodada e o arquivo das notícias dela. Cada letra de `ids` é uma notícia; cada letra de
        `classes`, uma que a IA já leu. `ate`: "busca", "leitura" ou "fim"."""
        marco = lambda quando, oque: f"{quando:%d/%m/%Y %H:%M:%S} ===== {oque}\n"
        leitura = inicio + timedelta(seconds=30)
        fim = leitura + timedelta(seconds=20 * len(classes))
        texto = marco(inicio, "rss: início")
        texto += "\nSite parado: coleta falhou (tempo esgotado)\n" * fora_do_ar
        if ids:
            arquivo = self.pasta / "rss/g1" / f"{inicio:%Y-%m-%d_%H%M%S}.json"
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_text(json.dumps([{"id": x} for x in ids]), encoding="utf-8")
            texto += (f"\nG1: 30 notícias no feed, {len(ids)} novas, processando {len(ids)}\n"
                      f"Resumo G1: 30 no feed | {len(ids)} novas | {len(ids)} entregues | processadas por status: {{}}\n"
                      f"Salvo em: D:\\outra pasta\\dados\\rss\\g1\\{arquivo.name}\n")
        if ate != "busca":
            texto += marco(inicio + timedelta(seconds=20), "rss: fim (código de saída 0)") + marco(leitura, "análise (G2): início")
            if not ollama:
                texto += "Ollama fora do ar em http://localhost:11434: a análise fica para a próxima rodada.\n"
            elif sobra:
                texto += f"16/12/2026: 6 arquivo(s) de coleta -> 2026-12-16.json\n9 notícias; 1 já analisadas; {sobra} a analisar agora com m / p\n"
            else:
                texto += f"{inicio:%d/%m/%Y}: 6 arquivo(s) de coleta -> x.json\n9 notícias; 1 já analisadas; {len(ids)} a analisar agora com m / p\n"
            texto += "".join(f"[{k}/9]   {200 if k == 1 else 20}.0s  {CLASSES[x]:24} Título {k}\n" for k, x in enumerate(classes, 1))
        if ate == "fim":
            texto += marco(fim, "análise (G2): fim (código de saída 0)") + marco(fim, f"rodada terminada: {com_erro} etapa(s) com erro")
        registro = self.pasta / "logs" / f"{inicio:%Y-%m-%d_%H%M%S}.log"
        registro.write_text(texto, encoding="utf-8")
        quando = (escrito or fim).timestamp()
        os.utime(registro, (quando, quando))
        return registro.stem

    def hoje(self):
        return [(m["quando"][11:16], m["tipo"]) for m in self.coletas.estado()["hoje"]]

    def proxima(self):
        return self.coletas.estado()["agenda"]["proxima"][5:16]


class TestRodadas(Base):
    def test_o_que_veio_com_a_classe_que_vale_agora(self):
        id_ = self.rodada(em(17, 16), "abcd", "rnnn")
        noticias = [noticia("a", "n", revisada=True), noticia("b", "r"), noticia("c", "n"), noticia("outra", "r")]  # a pessoa corrigiu a primeira
        (dia,) = self.coletas.dias(noticias)
        (m,) = [m for m in dia["momentos"] if m["tipo"] == "concluida"]
        self.assertEqual((m["id"], m["coletadas"], m["r"], m["n"], m["por_revisar"]), (id_, 4, 1, 2, 2))
        uma = self.coletas.uma(id_, noticias)
        self.assertEqual(([n["id"] for n in uma["noticias"]], uma["por_ler"], uma["coleta_s"]), (["a", "b", "c"], 1, 30))

    def test_sem_os_arquivos_vale_o_registro(self):
        id_ = self.rodada(em(17, 16), "abc", "rnx")
        (self.pasta / "rss/g1/2026-12-17_160000.json").unlink()
        m = self.coletas.dias([noticia("a", "r")])[0]["momentos"][0]
        self.assertEqual((m["r"], m["n"], m["x"], m["por_revisar"]), (1, 1, 1, None))
        self.assertTrue(self.coletas.uma(id_, [])["sem_arquivo"])

    def test_em_andamento(self):
        self.rodada(em(16, 20), "abcdef", "nnnnnn")
        self.agora = em(17, 16, 1)
        trava = self.pasta / "logs/rodada_em_andamento.trava"
        trava.touch()
        self.rodada(em(17, 16), "gh", ate="busca", escrito=self.agora)
        a = self.coletas.estado()["andamento"]
        self.assertEqual((a["etapa"], a["coletadas"], a["restam_s"]), ("coleta", 2, None))
        self.rodada(em(17, 16), "ghij", "rn", ate="leitura", escrito=self.agora)
        e = self.coletas.estado()
        self.assertEqual((e["andamento"]["etapa"], e["andamento"]["lidas"], e["andamento"]["a_ler"]), ("leitura", 2, 4))
        self.assertEqual(e["andamento"]["restam_s"], 40)  # duas de 20 s: a primeira, que carrega o modelo, não conta
        self.assertEqual(e["ultima"]["id"], "2026-12-16_200000")
        self.assertIn(("16:00", "andamento"), self.hoje())
        m = self.coletas.dias([])[0]["momentos"][0]
        self.assertEqual((m["tipo"], m["r"], m["n"], m["por_revisar"]), ("andamento", 1, 1, None))
        trava.unlink()
        self.assertIsNone(self.coletas.estado()["andamento"])  # sem a trava, foi interrompida
        self.assertEqual(self.coletas.estado()["ultima"]["tipo"], "interrompida")

    def test_parada_ha_muito_tempo_foi_interrompida(self):
        (self.pasta / "logs/rodada_em_andamento.trava").touch()
        self.rodada(em(17, 16), "ab", "r", ate="leitura", escrito=em(17, 16, 5))
        self.assertIsNone(self.coletas.estado()["andamento"])

    def test_o_que_sobrou_de_ontem_entra_na_conta(self):
        (self.pasta / "logs/rodada_em_andamento.trava").touch()
        self.rodada(em(17, 16, 59), "ab", "r", ate="leitura", sobra=8, escrito=self.agora)
        self.assertEqual(self.coletas.estado()["andamento"]["a_ler"], 10)

    def test_ollama_fechado_e_site_fora_do_ar(self):
        self.rodada(em(17, 16), "ab", ollama=False, com_erro=1, fora_do_ar=2)
        m = self.coletas.dias([])[0]["momentos"][0]
        self.assertEqual((m["tipo"], m["sem_ollama"], m["sem_resposta"], m["coletadas"]), ("erro", True, 2, 2))

    def test_registro_sem_rodada(self):
        (self.pasta / "logs/2026-12-17_120000.log").write_text(
            "17/12/2026 12:00:00 outra rodada ainda está em andamento; esta não foi feita\n", encoding="utf-8")
        self.assertIsNone(self.coletas.estado()["ultima"])
        self.assertEqual(self.coletas.dias([]), [])

    def test_coleta_que_nao_existe(self):
        for id_ in ("2026-12-17_160000", "../../segredo", ""):
            with self.assertRaises(NaoEncontrado):
                self.coletas.uma(id_, [])


class TestHorario(Base):
    def test_dia_normal(self):
        for h in (0, 4, 8, 12, 16):
            self.rodada(em(17, h), "a", "n")
        self.assertEqual(self.hoje(), [(f"{h:02}:00", "concluida") for h in (0, 4, 8, 12, 16)] + [("20:00", "proxima")])

    def test_depois_da_ultima_vem_a_primeira_de_amanha(self):
        self.rodada(em(17, 20), "a", "n")
        self.agora, self.agenda["proxima"] = em(17, 21), em(18, 0)
        hoje = self.coletas.estado()["hoje"]
        self.assertEqual((hoje[-1]["quando"][:16], hoje[-1]["tipo"]), ("2026-12-18T00:00", "proxima"))

    def test_computador_dormindo_quando_o_dia_vira(self):
        """O que aconteceu em 17/12/2026: a atrasada saiu às 11:48, e as seguintes, de 4 em 4 horas a partir dela."""
        self.rodada(em(16, 20), "a", "n")
        self.rodada(em(17, 11, 48, 19), "b", "n")
        self.agora, self.agenda["proxima"] = em(17, 14), em(17, 16)  # o Windows ainda diz 16h
        self.assertEqual(self.proxima(), "12-17T15:48")
        self.rodada(em(17, 15, 48, 18), "c", "n")
        self.agora = em(17, 15, 55)
        self.assertEqual(self.hoje(), [("00:00", "perdida"), ("04:00", "perdida"), ("08:00", "perdida"), ("11:48", "concluida"),
                                       ("15:48", "concluida"), ("19:48", "proxima"), ("23:48", "programada")])
        self.agora, self.agenda["proxima"] = em(17, 19, 55), em(17, 20)  # a das 19:48 não veio: volta a valer o que o Windows diz
        self.coletas._agenda = (0, None)
        self.assertEqual(self.proxima(), "12-17T20:00")

    def test_atrasada_nao_vira_hora_perdida(self):
        self.rodada(em(16, 20), "a", "n")
        self.rodada(em(17, 13), "b", "n")  # as seguintes: 17h e 21h
        self.rodada(em(17, 17), "c", "n")
        self.agora, self.agenda["proxima"] = em(17, 20, 30), em(18, 0)
        self.assertEqual(self.hoje(), [("00:00", "perdida"), ("04:00", "perdida"), ("08:00", "perdida"), ("13:00", "concluida"),
                                       ("17:00", "concluida"), ("21:00", "proxima")])

    def test_rodada_a_mao_nao_muda_o_horario(self):
        self.rodada(em(17, 13), "a", "n")  # a primeira de todas: não há coleta perdida antes dela
        self.assertEqual(self.hoje(), [("13:00", "concluida"), ("16:00", "perdida"), ("20:00", "proxima")])

    def test_na_hora_marcada(self):
        self.rodada(em(17, 0), "a", "n")
        self.rodada(em(17, 16), "b", "n")
        self.agora, self.agenda["proxima"] = em(17, 20, 0, 30), em(18, 0)  # passou agora: o Windows já diz a seguinte
        self.assertEqual(self.proxima(), "12-17T20:00")
        self.agora = em(17, 20, 2)  # não veio
        self.assertEqual(self.proxima(), "12-18T00:00")
        self.assertIn(("20:00", "perdida"), self.hoje())
        self.rodada(em(17, 20, 0, 1), "c", "n")
        self.agora = em(17, 20, 1)
        self.assertEqual(self.proxima(), "12-18T00:00")  # já começou

    def test_as_perdidas_dos_outros_dias_ficam_na_lista(self):
        self.rodada(em(16, 0), "a", "n")
        self.rodada(em(16, 20), "b", "n")
        self.rodada(em(17, 16), "c", "n")
        hoje, ontem = self.coletas.dias([])
        self.assertEqual([m["tipo"] for m in hoje["momentos"]], ["concluida"])
        self.assertEqual([m["quando"][11:13] for m in ontem["momentos"]], ["20", "16", "12", "08", "04", "00"])

    def test_tarefa_desligada_ausente_ou_sem_resposta(self):
        self.rodada(em(17, 4), "a", "n")
        for agenda, esperada in (({**self.agenda, "ligada": False, "proxima": None}, {"ligada": False, "proxima": None}), ({}, {}), (None, None)):
            self.agenda, self.coletas._agenda = agenda, (0, None)
            self.assertEqual(self.coletas.estado()["agenda"], esperada)
            self.assertEqual(self.hoje(), [("04:00", "concluida")])
            self.assertEqual(len(self.coletas.dias([])), 1)

    def test_so_pergunta_de_novo_quando_a_hora_passa(self):
        for _ in range(3):
            self.coletas.estado()
        self.assertEqual(self.perguntas, 1)
        self.agora = em(17, 20, 1)
        self.coletas.estado()
        self.assertEqual(self.perguntas, 2)


class TestWindows(unittest.TestCase):
    def perguntar(self, resposta):
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(stdout=resposta)):
            return perguntar_ao_windows()

    def test_tarefa(self):
        t = self.perguntar('{"ligada":true,"proxima":"2026-12-17T20:00:00","inicio":"2026-12-16T00:00:00-03:00","intervalo":"PT4H"}')
        self.assertEqual(t, {"ligada": True, "inicio": em(16, 0), "cada": timedelta(hours=4), "proxima": em(17, 20)})
        self.assertIsNone(self.perguntar('{"ligada":false,"proxima":null,"inicio":"2026-12-16T00:00:00","intervalo":"PT4H30M"}')["proxima"])

    def test_sem_tarefa_ou_sem_resposta(self):
        self.assertEqual(self.perguntar("{}"), {})
        for ruim in ("", "erro", '{"ligada":true}', "[1]"):
            self.assertIsNone(self.perguntar(ruim))
        with mock.patch.object(subprocess, "run", side_effect=FileNotFoundError):  # fora do Windows
            self.assertIsNone(perguntar_ao_windows())


class TestServidor(Base):
    def test_enderecos(self):
        self.rodada(em(17, 16), "a", "r")
        (self.pasta / "analises").mkdir()
        (self.pasta / "noticias.json").write_text(json.dumps([{
            "id": "a", "link": "https://x.com/a", "titulo": "T", "texto": "Texto.", "fonte": "G1", "data_publicacao": None, "status_extracao": "ok"}]), encoding="utf-8")
        (self.pasta / "analises/r.json").write_text(json.dumps([{
            "id_noticia": "a", **{k: [] if t == "lista" else None for k, t in c.CAMPOS_LLM.items()}, "classificacao": c.RELEVANTE, "justificativa": "j",
            "metadados": {"modelo": "m", "versao_prompt": "p"}}]), encoding="utf-8")
        s = servidor.criar_servidor(Dados(Config(AnalisadorMock(), self.pasta / "noticias.json", None, self.pasta)), porta=0)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)

        def pedir(caminho):
            con = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
            self.addCleanup(con.close)
            con.request("GET", caminho)
            r = con.getresponse()
            return r.status, r.read()

        with mock.patch.object(servidor, "COLETAS", self.coletas):
            for caminho in ("/coletas.js", "/coletas.css", "/api/coletas"):
                self.assertEqual(pedir(caminho)[0], 200, caminho)
            (dia,) = json.loads(pedir("/api/coletas/dias")[1])
            self.assertEqual(dia["momentos"][0]["r"], 1)
            uma = json.loads(pedir("/api/coleta?id=2026-12-17_160000")[1])
            self.assertEqual([n["titulo"] for n in uma["noticias"]], ["T"])
            self.assertEqual(pedir("/api/coleta?id=x")[0], 404)


if __name__ == "__main__":
    unittest.main()
