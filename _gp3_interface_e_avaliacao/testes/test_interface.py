import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from .. import contrato as c
from ..avaliacao import extracao, fundamentacao
from ..integracao import ErroDeFormato, coleta, referencias
from ..integracao.coleta import ColetaFalhou
from ..interface.dados import AVULSAS, Config, Dados, NaoEncontrado, _marcar
from ..interface.servidor import criar_servidor
from ..mock.analisador_mock import AnalisadorMock

TEXTO = "Cinco casos de sarna em Viçosa.\nA escola “fechou” ontem. Outra frase."


def noticia(id_, **extra):
    return {"id": id_, "link": f"https://x.com/{id_}", "titulo": f"Título {id_}", "texto": TEXTO, "fonte": None,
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


class TestAnotacao(Base):
    def campos(self, **x):
        return {"classificacao": c.RELEVANTE, "categorias": "desastre|epizootia", "doenca_agravo": "NENHUM",
                "localidade": "Viçosa", "data_evento": "ontem", "evento": "Algo; com \"aspas\"", **x}

    def test_o_avaliador_le_o_que_foi_anotado(self):
        self.assertEqual(self.dados.anotar("a", self.campos())["situacao"], "completa")
        self.assertEqual(self.dados.anotacao("a")["anotacao"]["evento"], 'Algo; com "aspas"')
        ref, = referencias.carregar(self.pasta / "anotacoes.csv")
        self.assertEqual((ref.id_noticia, ref.classificacao, ref.categorias, ref.doenca_agravo, ref.localidade),
                         ("a", c.RELEVANTE, ("desastre", "epizootia"), (), ("Viçosa",)))

    def test_situacoes(self):
        for campos, esperada in ((self.campos(evento=""), "incompleta"), ({"localidade": "Viçosa"}, "incompleta"),
                                 ({"classificacao": c.NAO_RELEVANTE}, "completa"), ({}, "vazia")):
            self.assertEqual(self.dados.anotar("a", campos)["situacao"], esperada)
            self.assertEqual({x["id"]: x["situacao"] for x in self.dados.anotacoes()["itens"]}["a"], esperada)

    def test_anotar_uma_nao_muda_as_outras(self):
        self.dados.anotar("a", self.campos())
        self.dados.anotar("b", {"classificacao": c.NAO_RELEVANTE, "comentario": "linha 1\nlinha 2"})
        self.dados.anotar("a", {})  # desmarcou tudo
        ref, = referencias.carregar(self.pasta / "anotacoes.csv")
        self.assertEqual(ref.id_noticia, "b")

    def test_nao_mostra_a_resposta_do_modelo(self):
        n = json.dumps(self.dados.anotacao("a"), ensure_ascii=False)
        for resposta in ("porque a", "isto foi inventado", "Ubá"):
            self.assertNotIn(resposta, n)

    def test_recusa_o_que_o_avaliador_nao_leria(self):
        for campos in ({"classificacao": "talvez"}, {"categorias": "outra"}):
            with self.assertRaises(ErroDeFormato):
                self.dados.anotar("a", campos)
        with self.assertRaises(NaoEncontrado):
            self.dados.anotar("sumiu", self.campos())
        self.assertFalse((self.pasta / "anotacoes.csv").exists())

    def test_proxima_da_a_volta_e_pula_as_completas(self):
        ids = [x["id"] for x in self.dados.anotacoes()["itens"]]
        self.assertEqual(self.dados.anotacao(ids[1])["proxima"], ids[0])
        self.dados.anotar(ids[0], self.campos())
        self.assertIsNone(self.dados.anotacao(ids[1])["proxima"])

    def test_vira_gabarito_so_sem_o_arquivo_de_referencias(self):
        sem = self.criar()
        sem.anotar("a", self.campos(classificacao=c.INCONCLUSIVA))
        r = sem.avaliacao("r1")
        self.assertTrue(r["gabarito_da_interface"])
        self.assertEqual(r["classificacao"]["total"], 1)
        r = self.dados.avaliacao("r1")  # aberta com --referencias
        self.assertFalse(r["gabarito_da_interface"])
        self.assertEqual(r["classificacao"]["total"], 2)

    def test_anotacao_de_noticia_fora_da_rodada_nao_atrapalha(self):
        sem = self.criar()
        self.gravar("analises/r3.json", [analise("b", c.NAO_RELEVANTE)])
        sem.anotar("a", self.campos())
        self.assertFalse(sem.avaliacao("r3")["tem_referencias"])
        sem.comparacao("r1", "r3")


class TestEventos(Base):
    def setUp(self):
        super().setUp()
        self.gravar("analises/r1.json", [analise("a", c.RELEVANTE, evento="Sarna na escola"),
                                         analise("b", c.NAO_RELEVANTE, evento="Inventado")])
        self.anotar("Surto de sarna")
        self.dados = self.criar(self.pasta / "ref.csv")

    def anotar(self, evento):
        (self.pasta / "ref.csv").write_text(
            f"id_noticia,classificacao,categorias,evento\na,{c.RELEVANTE},desastre|epizootia,{evento}\n"
            f"b,{c.NAO_RELEVANTE},NENHUM,NENHUM\n", encoding="utf-8")

    def julgar(self, valor="correto", id_="a", referencia="Surto de sarna"):
        self.dados.julgar_evento("r1", id_, referencia, "Sarna na escola", valor)

    def evento(self):
        r = self.dados.avaliacao("r1")
        x = next(x for x in r["extracao"] if x["nome"] == "Evento")
        return x["acerto"], x["a_julgar"], r["eventos_para_julgar"]

    def test_so_pede_os_que_uma_pessoa_precisa_julgar(self):
        # Em "b" o modelo inventou um evento: já é erro, sem precisar julgar.
        self.assertEqual([(x["id"], x["referencia"], x["llm"], x["valor"]) for x in self.dados.eventos("r1")["eventos"]],
                         [("a", "Surto de sarna", "Sarna na escola", "")])
        self.assertEqual(self.criar().eventos("r1")["eventos"], [])  # sem gabarito

    def test_entra_na_nota_e_desmarcar_tira(self):
        self.assertEqual(self.evento(), (0, 1, 1))
        self.julgar()
        self.assertEqual(self.evento(), (0.5, 0, 1))
        self.assertEqual(self.dados.eventos("r1")["eventos"][0]["valor"], "correto")
        self.julgar("")
        self.assertEqual(self.evento(), (0, 1, 1))

    def test_entra_na_comparacao(self):
        self.julgar()
        linhas = {x["nome"]: x["valores"] for x in self.dados.comparacao("r1", "r2")["linhas"]}
        self.assertEqual(linhas["Extração: eventos corretos"], ["50,0%", "50,0%"])

    def test_o_avaliador_le(self):
        self.julgar("parcial")
        lidos = extracao.ler_julgamentos(self.pasta / "julgamentos_eventos/r1__ref.csv")
        self.assertEqual(lidos["a"]["julgamento"], "parcial")

    def test_nao_vale_se_o_gabarito_mudar(self):
        self.julgar()
        self.anotar("Outra coisa")
        self.dados = self.criar(self.pasta / "ref.csv")
        self.assertEqual(self.evento(), (0, 1, 1))
        with self.assertRaises(ErroDeFormato):  # página aberta antes da mudança
            self.julgar()

    def test_outro_gabarito_nao_apaga_os_julgamentos(self):
        self.julgar()
        sem = self.criar()
        sem.anotar("a", {"classificacao": c.RELEVANTE, "evento": "Caso de sarna"})
        sem.julgar_evento("r1", "a", "Caso de sarna", "Sarna na escola", "incorreto")
        self.assertEqual(self.evento(), (0.5, 0, 1))

    def test_recusa(self):
        with self.assertRaises(ErroDeFormato):
            self.julgar("talvez")
        with self.assertRaises(NaoEncontrado):
            self.julgar(id_="b")

    def test_acerto_por_categoria(self):
        r = self.dados.comparacao("r1", "r2")
        self.assertTrue(r["tem_categorias"])
        self.assertEqual([(x["nome"], x["noticias"], x["valores"], x["melhor"]) for x in r["por_categoria"]], [
            ("Epizootias", 1, ["100,0%", "0,0%"], [True, False]),
            ("Desastres", 1, ["100,0%", "0,0%"], [True, False]),
            ("Nenhuma categoria", 1, ["100,0%", "100,0%"], [False, False])])
        self.assertEqual(self.criar().comparacao("r1", "r2")["por_categoria"], [])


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
                        "/api/comparacao?a=r1&b=r2", "/api/planilhas?rodada=r1",
                        "/api/anotacoes", "/api/anotacao?id=a", "/api/eventos?rodada=r1"):
            self.assertEqual(self.pedir("GET", caminho)[0], 200, caminho)

    def test_erros(self):
        for caminho, codigo in (("/servidor.py", 404), ("/../servidor.py", 404),
                                ("/api/noticias?rodada=x", 404), ("/api/comparacao?a=r1&b=r1", 400)):
            status, corpo = self.pedir("GET", caminho)
            self.assertEqual(status, codigo, caminho)
            self.assertIn("erro", json.loads(corpo))

    def test_anotar_e_baixar(self):
        self.assertEqual(self.pedir("GET", "/api/gabarito")[0], 404)
        corpo = json.dumps({"id": "a", "classificacao": c.RELEVANTE})
        status, resposta = self.pedir("POST", "/api/anotacao", corpo, **{"Content-Type": "application/json"})
        self.assertEqual((status, json.loads(resposta)), (200, {"situacao": "incompleta"}))
        self.assertIn(c.RELEVANTE, self.pedir("GET", "/api/gabarito")[1].decode())

    def test_outros_sites_nao_usam_a_interface(self):
        self.assertEqual(self.pedir("GET", "/api/rodadas", Host="site.com")[0], 403)
        corpo = json.dumps({"rodada": "r1", "id": "a", "valor": "sustentada"})
        self.assertEqual(self.pedir("POST", "/api/julgamento", corpo, **{"Content-Type": "text/plain"})[0], 415)
        self.assertFalse((self.pasta / "julgamentos").exists())
        self.assertEqual(self.pedir("POST", "/api/julgamento", corpo, **{"Content-Type": "application/json"})[0], 200)
        self.assertTrue((self.pasta / "julgamentos/r1.csv").exists())


if __name__ == "__main__":
    unittest.main()
