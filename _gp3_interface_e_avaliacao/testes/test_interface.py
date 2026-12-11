import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from .. import contrato as c
from ..avaliacao import fundamentacao
from ..integracao import ErroDeFormato, coleta
from ..integracao.coleta import ColetaFalhou
from ..interface.dados import AVULSAS, Config, Dados, NaoEncontrado, _marcar
from ..interface.servidor import criar_servidor
from ..mock.analisador_mock import AnalisadorMock

TEXTO = "Cinco casos de sarna em Viçosa.\nA escola “fechou” ontem. Outra frase."


def noticia(id_, **extra):
    return {"id": id_, "link": f"https://x.com/{id_}", "titulo": f"Título {id_}", "texto": TEXTO,
            "data_publicacao": "2026-11-18T10:00:00-03:00", "status_extracao": "ok", **extra}


def analise(id_, classe, **extra):
    return {"id_noticia": id_, **{k: [] if t == "lista" else None for k, t in c.CAMPOS_LLM.items()},
            "classificacao": classe, "justificativa": f"porque {id_}",
            "metadados": {"modelo": "mock-regras", "versao_prompt": "mock"}, **extra}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)
        (self.pasta / "analises").mkdir()
        self.gravar("noticias.json", [noticia("a"), noticia("b", data_publicacao=None)])
        self.gravar("analises/r1.json", [
            analise("a", c.RELEVANTE, evidencias=["casos de sarna em Viçosa", "isto foi inventado"],
                    localidade=["Viçosa", "Ubá"]),
            analise("b", "classe inventada"), analise("sumiu", c.NAO_RELEVANTE)])
        self.gravar("analises/r2.json", [analise("a", c.NAO_RELEVANTE), analise("b", c.NAO_RELEVANTE)])
        (self.pasta / "ref.csv").write_text(
            f"id_noticia,classificacao\na,{c.RELEVANTE}\nb,{c.NAO_RELEVANTE}\n", encoding="utf-8")
        self.dados = self.criar(self.pasta / "ref.csv")

    def gravar(self, nome, dado):
        (self.pasta / nome).write_text(json.dumps(dado), encoding="utf-8")

    def criar(self, refs=None):
        return Dados(Config(AnalisadorMock(), self.pasta / "noticias.json", refs, self.pasta))


class TestDados(Base):
    def test_rodada_com_defeito_nao_derruba_as_outras(self):
        (self.pasta / "analises/ruim.json").write_text("{", encoding="utf-8")
        r = self.dados.rodadas()
        self.assertEqual({x["id"] for x in r["rodadas"]}, {"r1", "r2"})
        self.assertEqual([x["id"] for x in r["com_erro"]], ["ruim"])
        self.assertTrue(r["rodadas"][0]["simulada"])

    def test_lista(self):
        r = self.dados.lista("r1")
        self.assertEqual([(x["id"], x["classe"], x["dia"]) for x in r["noticias"]],
                         [("a", c.RELEVANTE, "2026-11-18"), ("b", None, None)])
        self.assertEqual(r["sem_noticia"], 1)

    def test_detalhe_marca_so_o_que_esta_no_texto(self):
        n = self.dados.noticia("r1", "a")
        self.assertEqual([(e["marcada"], e["situacao"]) for e in n["evidencias"]],
                         [(True, fundamentacao.LITERAL), (False, fundamentacao.NAO_ENCONTRADA)])
        self.assertEqual(n["fora_do_texto"], ["localidade: Ubá"])
        self.assertEqual("".join(p["t"] for p in n["paragrafos"][0]), "Cinco casos de sarna em Viçosa.")
        self.assertIn({"t": "casos de sarna em Viçosa", "n": 1}, n["paragrafos"][0])

    def test_rodada_que_nao_existe(self):
        for id_ in ("nada", "../noticias", ""):
            with self.assertRaises(NaoEncontrado):
                self.dados.lista(id_)

    def test_avaliacao(self):
        r = self.dados.avaliacao("r1")
        self.assertEqual(r["classificacao"]["por_classe"][c.RELEVANTE]["recall"], 1)
        self.assertEqual([(e["id"], e["modelo"]) for e in r["erros"]], [("b", None)])
        sem = self.criar().avaliacao("r1")
        self.assertIsNone(sem["classificacao"])
        self.assertFalse(sem["tem_referencias"])

    def test_comparacao(self):
        r = self.dados.comparacao("r1", "r2")
        self.assertEqual([(p["id"], p["a"], p["b"]) for p in r["pares"]],
                         [("a", c.RELEVANTE, c.NAO_RELEVANTE), ("b", None, c.NAO_RELEVANTE)])
        self.assertEqual(r["contra_a_base"], {"noticias": 2, "passou_a_acertar": 1, "passou_a_errar": 1})
        with self.assertRaises(ErroDeFormato):
            self.dados.comparacao("r1", "r1")


class TestJulgamento(Base):
    def test_salva_troca_apaga_e_o_avaliador_le(self):
        self.dados.julgar("r1", "a", "parcial", 'com; "aspas"\ne linha')
        self.dados.julgar("r1", "b", "sustentada", "")
        self.assertEqual(self.dados.noticia("r1", "a")["julgamento"],
                         {"valor": "parcial", "comentario": 'com; "aspas"\ne linha'})
        self.dados.julgar("r1", "a", "nao_sustentada", "")
        lidos = fundamentacao.ler_julgamentos(self.pasta / "julgamentos/r1.csv")
        self.assertEqual({k: v["julgamento"] for k, v in lidos.items()}, {"a": "nao_sustentada", "b": "sustentada"})
        self.dados.julgar("r1", "a", "", "")
        self.assertEqual(self.dados.avaliacao("r1")["fundamentacao"]["justificativas"]["julgadas"], 1)

    def test_julgamento_nao_vale_para_outra_justificativa(self):
        self.dados.julgar("r1", "a", "sustentada", "")
        self.gravar("analises/r1.json", [analise("a", c.RELEVANTE, justificativa="mudou")])
        self.assertEqual(self.dados.noticia("r1", "a")["julgamento"]["valor"], "")
        self.dados.avaliacao("r1")  # e não quebra a avaliação

    def test_recusa_valor_desconhecido(self):
        with self.assertRaises(ErroDeFormato):
            self.dados.julgar("r1", "a", "talvez", "")


class TestAnalisar(Base):
    def test_texto_colado(self):
        n = self.dados.analisar(texto="Surto de dengue em Viçosa.", titulo="Surto de dengue")
        self.assertEqual(self.dados.noticia(AVULSAS, n["id"])["titulo"], "Surto de dengue")
        self.assertIsNone(n["julgamento"])

    def test_erro_do_modelo_vira_mensagem(self):
        with mock.patch.object(AnalisadorMock, "analisar", side_effect=RuntimeError("caiu")):
            with self.assertRaisesRegex(ErroDeFormato, "caiu"):
                self.dados.analisar(texto="algo")

    def test_so_abre_paginas_da_internet(self):
        for link in ("file:///etc/passwd", "http://127.0.0.1/", "http://192.168.0.1/", "http://[::1]/", "texto"):
            with self.assertRaises(ColetaFalhou, msg=link):
                coleta.buscar(link)


class TestMarcar(unittest.TestCase):
    def marcado(self, texto, *evidencias):
        _, ps, _ = _marcar(texto, evidencias)
        return [p["t"] for linha in ps for p in linha if p["n"]]

    def test_tolera_aspas_espacos_e_maiusculas(self):
        self.assertEqual(self.marcado(TEXTO, 'a  ESCOLA "fechou" ontem.'), ["A escola “fechou” ontem."])

    def test_trecho_com_corte(self):
        self.assertEqual(self.marcado(TEXTO, "Cinco casos [...] fechou” ontem"), ["Cinco casos", "fechou” ontem"])

    def test_sobrepostos_e_vazios(self):
        self.assertEqual(self.marcado("um dois três", "um dois", "dois três", "", "..."), ["um dois", " três"])

    def test_nao_perde_texto(self):
        _, ps, _ = _marcar(TEXTO, ["sarna em Viçosa. A escola"])
        self.assertEqual("\n".join("".join(p["t"] for p in linha) for linha in ps), TEXTO)


class TestServidor(Base):
    def setUp(self):
        super().setUp()
        self.servidor = criar_servidor(self.dados, porta=0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)

    def pedir(self, metodo, caminho, corpo=None, **cabecalhos):
        con = http.client.HTTPConnection("127.0.0.1", self.servidor.server_port, timeout=5)
        self.addCleanup(con.close)
        con.request(metodo, caminho, corpo, cabecalhos)
        r = con.getresponse()
        return r.status, r.read()

    def test_paginas_e_dados(self):
        for caminho in ("/", "/app.js", "/estilo.css", "/api/rodadas", "/api/noticias?rodada=r1",
                        "/api/noticia?rodada=r1&id=a", "/api/avaliacao?rodada=r1",
                        "/api/comparacao?a=r1&b=r2", "/api/planilhas?rodada=r1"):
            self.assertEqual(self.pedir("GET", caminho)[0], 200, caminho)

    def test_erros(self):
        for caminho, codigo in (("/servidor.py", 404), ("/../servidor.py", 404),
                                ("/api/noticias?rodada=x", 404), ("/api/comparacao?a=r1&b=r1", 400)):
            status, corpo = self.pedir("GET", caminho)
            self.assertEqual(status, codigo, caminho)
            self.assertIn("erro", json.loads(corpo))

    def test_outros_sites_nao_usam_a_interface(self):
        self.assertEqual(self.pedir("GET", "/api/rodadas", Host="site.com")[0], 403)
        corpo = json.dumps({"rodada": "r1", "id": "a", "valor": "sustentada"})
        self.assertEqual(self.pedir("POST", "/api/julgamento", corpo, **{"Content-Type": "text/plain"})[0], 415)
        self.assertFalse((self.pasta / "julgamentos").exists())
        self.assertEqual(self.pedir("POST", "/api/julgamento", corpo, **{"Content-Type": "application/json"})[0], 200)
        self.assertTrue((self.pasta / "julgamentos/r1.csv").exists())


if __name__ == "__main__":
    unittest.main()
