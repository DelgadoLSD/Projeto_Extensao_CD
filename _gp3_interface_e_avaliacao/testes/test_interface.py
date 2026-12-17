import csv
import http.client
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from .. import contrato as c
from ..avaliacao import extracao, fundamentacao
from ..integracao import ErroDeFormato, coleta, referencias
from ..integracao.coleta import ColetaFalhou
from ..interface.dados import AVULSAS, COLUNAS_REVISAO, Config, Dados, NaoEncontrado, _juntar_linhas, _marcar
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

    def test_lista_de_todas_usa_a_analise_mais_nova(self):
        for nome, classe, quando in (("r1", c.RELEVANTE, 100), ("r2", c.NAO_RELEVANTE, 200)):
            self.gravar(f"analises/{nome}.json", [{**analise("a", classe), "metadados": {"modelo": "qwen"}}])
            os.utime(self.pasta / f"analises/{nome}.json", (quando, quando))
        self.gravar("analises/r3.json", [analise("b", c.RELEVANTE)])  # simulada: fica de fora
        r = self.dados.lista()
        self.assertEqual([(x["id"], x["rodada"], x["classe"]) for x in r["noticias"]],
                         [("a", "r2", c.NAO_RELEVANTE)])
        self.assertFalse(r["simulada"])

    def test_lista_de_todas_aceita_so_simuladas(self):
        r = self.dados.lista()
        self.assertEqual({x["id"] for x in r["noticias"]}, {"a", "b"})
        self.assertTrue(r["simulada"])

    def test_coleta_nova_aparece_sem_reabrir(self):
        self.assertEqual(self.dados.lista()["sem_analise"], 0)
        self.gravar("noticias.json", [noticia("a"), noticia("b"), noticia("sumiu"), noticia("nova")])
        self.dados.rodadas()
        r = self.dados.lista()
        self.assertIn("sumiu", {x["id"] for x in r["noticias"]})
        self.assertEqual((r["sem_noticia"], r["sem_analise"]), (0, 1))

    def test_coleta_com_defeito_nao_derruba_a_tela(self):
        (self.pasta / "noticias.json").write_text("{", encoding="utf-8")
        with mock.patch("builtins.print"):
            self.assertEqual(len(self.dados.lista()["noticias"]), 2)

    def test_sem_noticias_le_tudo_o_que_o_g1_coletou(self):
        raiz = self.pasta / "repo"
        for nome, ids in (("_gp1_coleta/amostras/x.json", "ab"), ("dados/rss/g1/y.json", "ac"),
                          ("dados/api_wordpress/z/w.json", "d")):
            (raiz / nome).parent.mkdir(parents=True)
            (raiz / nome).write_text(json.dumps([noticia(i) for i in ids]), encoding="utf-8")
        (raiz / "dados/rss/g1/vistos_g1.json").write_text('["a"]', encoding="utf-8")
        with mock.patch("_gp3_interface_e_avaliacao.interface.dados.RAIZ", raiz), \
                mock.patch("_gp3_interface_e_avaliacao.interface.dados.NOTICIAS_PADRAO",
                           raiz / "_gp1_coleta/amostras/x.json"):
            d = Dados(Config(AnalisadorMock(), pasta=self.pasta))
            self.assertEqual({n.id for n in d._noticias}, set("abcd"))
            # "b" só existe na amostra do repositório: não é uma coleta à espera do modelo
            self.assertEqual((d.rodadas()["coletadas"], d.lista()["sem_analise"]), (3, 2))
            self.assertEqual({x["id"] for x in d.anotacoes()["itens"]}, set("ab"))

    def test_nome_da_rodada_diz_o_site_e_as_datas(self):
        self.gravar("noticias.json", [noticia("a", fonte="G1"), noticia("b", fonte="G1", data_publicacao="2026-12-02")])
        for nome in ("rss_g1_2026-12-02", "copia", "mock_20261211_100530"):
            self.gravar(f"analises/{nome}.json", [analise("a", c.RELEVANTE), analise("b", c.RELEVANTE)])
        for nome in ("r1", "r2"):
            (self.pasta / f"analises/{nome}.json").unlink()
        nomes = {r["id"]: r["nome"] for r in self.criar().rodadas()["rodadas"]}
        self.assertEqual(nomes["mock_20261211_100530"], "mock-regras / mock, 11/12 às 10:05:30")
        self.assertEqual(nomes["copia"], "G1, 18/11 a 02/12 (mock-regras / mock), copia")  # repetiria a outra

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


class TestRevisao(Base):
    def revisar(self, id_="a", **campos):
        return self.dados.revisar("r1", id_, campos)

    def certo(self, **x):
        """A resposta do modelo para "a", com o que a pessoa mudou."""
        return {"acertou": "nao", **self.dados.noticia("r1", "a")["resposta"], **x}

    def na_lista(self, id_="a"):
        return next(x for x in self.dados.lista("r1")["noticias"] if x["id"] == id_)

    def julgamento(self):
        return self.dados.noticia("r1", "a")["julgamento"]["valor"]

    def test_desfazer(self):
        self.assertIsNone(self.na_lista()["revisao"])
        self.revisar(acertou="sim")
        self.assertEqual(self.na_lista()["revisao"], {"acertou": "sim", "corrigidos": []})
        self.dados.desfazer_revisao("a")
        self.assertIsNone(self.na_lista()["revisao"])
        self.assertEqual(self.julgamento(), "")

    def test_acertou_guarda_a_resposta_do_modelo(self):
        self.revisar(acertou="sim", comentario="linha 1\nlinha 2", classificacao=c.NAO_RELEVANTE)
        ref, = referencias.carregar(self.pasta / "revisoes.csv")  # também serve de gabarito, se alguém quiser
        self.assertEqual((ref.classificacao, ref.localidade, ref.categorias), (c.RELEVANTE, ("Viçosa", "Ubá"), ()))
        self.assertEqual(self.julgamento(), "sustentada")
        r = self.dados.noticia("r1", "a")["revisao"]
        self.assertEqual((r["acertou"], r["comentario"], r["desta_analise"]), ("sim", "linha 1 linha 2", True))

    def test_o_que_a_pessoa_corrige_vale_na_lista(self):
        r = self.revisar(**self.certo(classificacao=c.NAO_RELEVANTE, localidade="  ubá|VIÇOSA ", evento="Festa"))
        self.assertEqual(r["corrigidos"], ["classificacao", "evento"])  # o local é o mesmo, em outra ordem
        self.assertEqual(self.na_lista()["classe"], c.NAO_RELEVANTE)
        self.assertEqual(self.julgamento(), "")  # corrigiu a classe e não falou da explicação
        self.assertEqual(self.dados.noticia("r1", "a")["classe"], c.RELEVANTE)  # a do modelo continua lá

    def test_explicacao_vira_julgamento(self):
        self.assertEqual(self.revisar(**self.certo(explicacao="parcial"))["corrigidos"], ["explicacao"])
        self.assertEqual(self.julgamento(), "parcial")
        self.revisar(**self.certo(localidade="Viçosa"))  # não mexeu na explicação: está certa
        self.assertEqual(self.julgamento(), "sustentada")
        self.dados.desfazer_revisao("a")
        self.assertEqual(self.julgamento(), "")

    def test_o_arquivo_nao_deixa_campo_em_duvida(self):
        self.revisar(**self.certo(classificacao=c.NAO_RELEVANTE, localidade="", categorias="desastre"))
        with open(self.pasta / "revisoes.csv", encoding="utf-8-sig", newline="") as f:
            linha, = csv.DictReader(f, delimiter=";")
        self.assertEqual((linha["localidade"], linha["explicacao"]), ("NENHUM", "nao_avaliada"))
        self.assertEqual(linha["categorias"], "desastre")  # não relevante pode ter categoria
        relido = self.criar().noticia("r1", "a")["revisao"]
        self.assertEqual((relido["localidade"], relido["explicacao"]), ("NENHUM", ""))

    def test_corrigir_sem_mudar_nada_confirma(self):
        self.assertEqual(self.revisar(**self.certo())["acertou"], "sim")

    def test_recusa(self):
        for id_, campos in (("a", {"acertou": "talvez"}), ("a", {}), ("a", self.certo(classificacao="outra")),
                            ("a", self.certo(explicacao="outra")), ("b", {"acertou": "sim"})):  # em "b" não há classe
            with self.assertRaises(ErroDeFormato, msg=campos):
                self.revisar(id_, **campos)
        with self.assertRaises(NaoEncontrado):
            self.revisar("sumiu", acertou="sim")
        self.assertFalse((self.pasta / "revisoes.csv").exists())

    def test_nao_vira_gabarito_mas_aparece_na_avaliacao(self):
        self.dados = self.criar()
        self.assertEqual(self.dados.avaliacao("r1")["revisoes"]["avaliadas"], 0)
        self.revisar(**self.certo(evento="Festa"))
        self.revisar("b", acertou="nao", classificacao=c.NAO_RELEVANTE)
        self.revisar("a", acertou="sim")
        r = self.dados.avaliacao("r1")
        self.assertFalse(r["tem_referencias"])
        self.assertEqual((r["revisoes"]["avaliadas"], r["revisoes"]["acertou"]), (2, 1))
        self.assertIn(("classificacao", 1), r["revisoes"]["corrigidos"])
        self.assertEqual(self.dados.avaliacao("r2")["revisoes"]["avaliadas"], 0)

    def test_le_o_arquivo_mudado_por_fora(self):
        self.revisar(acertou="sim")
        linha = dict.fromkeys(COLUNAS_REVISAO, "") | {"id_noticia": "b", "acertou": "nao", "classificacao": c.INCONCLUSIVA}
        (self.pasta / "revisoes.csv").write_text(",".join(linha) + "\n" + ",".join(linha.values()), encoding="utf-8")
        os.utime(self.pasta / "revisoes.csv", (1, 1))
        self.assertIsNone(self.na_lista()["revisao"])
        self.assertEqual(self.na_lista("b")["classe"], c.INCONCLUSIVA)

    def test_link_analisado_tambem_pode_ser_avaliado(self):
        n = self.dados.analisar(texto="Surto de dengue em Viçosa.", titulo="Surto de dengue")
        self.dados.revisar(AVULSAS, n["id"], {"acertou": "sim"})
        self.assertEqual(self.dados.noticia(AVULSAS, n["id"])["revisao"]["acertou"], "sim")


class TestDesempenho(Base):
    def revisar(self, id_="a", rodada="r1", **campos):
        self.dados.revisar(rodada, id_, campos)

    def test_junta_o_que_a_ia_disse_com_a_resposta(self):
        self.assertEqual(self.dados.desempenho()["revisadas"], [])
        self.revisar(acertou="sim")
        self.revisar("b", acertou="nao", classificacao=c.NAO_RELEVANTE)
        r = self.dados.desempenho()
        self.assertEqual([(x["id"], x["ia"], x["certo"]) for x in r["revisadas"]],
                         [("a", c.RELEVANTE, c.RELEVANTE), ("b", None, c.NAO_RELEVANTE)])
        self.assertEqual((r["revisadas"][0]["corrigidos"], r["total"], r["de"], r["ate"]),
                         ([], 2, "2026-11-18", "2026-11-18"))

    def test_usa_a_analise_que_a_pessoa_viu(self):
        self.revisar(rodada="r2", acertou="sim")  # em r2, a IA disse não relevante
        self.assertEqual([x["ia"] for x in self.dados.desempenho()["revisadas"]], [c.NAO_RELEVANTE])

    def test_o_mesmo_total_da_lista(self):
        self.revisar(acertou="sim")
        feitas = {x["id"] for x in self.dados.lista()["noticias"] if x["revisao"]}
        self.assertEqual(feitas, {x["id"] for x in self.dados.desempenho()["revisadas"]})

    def test_rodada_que_sumiu_compara_com_a_analise_que_existe(self):
        self.revisar(acertou="sim")  # em r1, a IA disse relevante; em r2, não relevante
        (self.pasta / "analises/r1.json").unlink()
        x, = self.dados.desempenho()["revisadas"]
        self.assertEqual((x["rodada"], x["ia"], x["certo"]), ("r2", c.NAO_RELEVANTE, c.RELEVANTE))
        self.assertEqual(x["corrigidos"], ["classificacao", "localidade"])
        (self.pasta / "analises/r2.json").unlink()  # sem análise nenhuma, some também da lista
        self.assertEqual((self.dados.desempenho()["revisadas"], self.dados.lista()["noticias"]), ([], []))

    def test_revisao_feita_em_outra_pasta_de_analises_continua_contando(self):
        self.revisar(acertou="sim")  # em analises/r1.json
        diarias = self.pasta / "diarias"
        diarias.mkdir()
        (diarias / "2026-12-16.json").write_text(
            json.dumps([analise("a", c.RELEVANTE), analise("b", c.RELEVANTE)]), encoding="utf-8")
        d = Dados(Config(AnalisadorMock(), self.pasta / "noticias.json", None, self.pasta, diarias))
        for classe in (c.NAO_RELEVANTE, c.INCONCLUSIVA):  # corrige, desfaz e corrige de novo
            d.desfazer_revisao("b")
            d.revisar("2026-12-16", "b", {"acertou": "nao", "classificacao": classe})
        self.assertEqual({x["id"] for x in d.lista()["noticias"] if x["revisao"]}, {"a", "b"})
        self.assertEqual({x["id"]: x["certo"] for x in d.desempenho()["revisadas"]},
                         {"a": c.RELEVANTE, "b": c.INCONCLUSIVA})

    def test_antes_da_primeira_coleta_abre_vazia(self):
        raiz = self.pasta / "nova"
        (raiz / "_gp1_coleta/amostras").mkdir(parents=True)
        amostra = raiz / "_gp1_coleta/amostras/x.json"
        amostra.write_text(json.dumps([noticia("a")]), encoding="utf-8")
        with mock.patch("_gp3_interface_e_avaliacao.interface.dados.RAIZ", raiz), \
                mock.patch("_gp3_interface_e_avaliacao.interface.dados.NOTICIAS_PADRAO", amostra):
            d = Dados(Config(AnalisadorMock(), pasta=raiz / "dados/gp3", analises=raiz / "dados/gp2/analises_diarias"))
            self.assertEqual((d.rodadas()["rodadas"], d.rodadas()["coletadas"]), ([], 0))
            self.assertEqual((d.lista()["noticias"], d.desempenho()["revisadas"]), ([], []))


class TestConta(Base):
    def test_avaliacao_guardada_e_refeita_quando_algo_muda(self):
        self.dados.avaliacao("r1")
        with mock.patch.object(self.dados, "_avaliar", side_effect=AssertionError("refez a conta")):
            self.dados.avaliacao("r1")
        self.dados.julgar("r1", "a", "sustentada", "")
        self.assertEqual(self.dados.avaliacao("r1")["fundamentacao"]["justificativas"]["julgadas"], 1)
        self.gravar("analises/r1.json", [analise("a", c.RELEVANTE)])
        self.assertEqual(self.dados.avaliacao("r1")["analisadas"], 1)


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


class TestJuntarLinhas(unittest.TestCase):
    def test_refaz_a_frase_cortada_nos_links(self):
        self.assertEqual(_juntar_linhas("Siga o site no\nFacebook\ne no\nInstagram\nParticipe do grupo de\nWhatsApp\n."),
                         "Siga o site no Facebook e no Instagram\nParticipe do grupo de WhatsApp.")

    def test_nao_junta_o_que_e_outro_paragrafo(self):
        for texto in (TEXTO, "Casos por cidade:\nviçosa 3", "Subtítulo\nPrimeira frase."):
            self.assertEqual(_juntar_linhas(texto), texto)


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
        for caminho in ("/", "/app.js", "/periodo.js", "/noticias.js", "/noticia.js", "/desempenho.js", "/estilo.css", "/api/desempenho", "/api/rodadas",
                        "/api/noticias?rodada=r1", "/api/noticia?rodada=r1&id=a", "/api/avaliacao?rodada=r1",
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

    def test_revisar_e_desfazer(self):
        def enviar(caminho, **corpo):
            return self.pedir("POST", caminho, json.dumps(corpo), **{"Content-Type": "application/json"})
        status, resposta = enviar("/api/revisao", rodada="r1", id="a", acertou="sim")
        self.assertEqual((status, json.loads(resposta)["revisao"]["acertou"]), (200, "sim"))
        self.assertEqual(enviar("/api/revisao", rodada="r1", id="b", acertou="sim")[0], 400)
        self.assertEqual(enviar("/api/revisao/desfazer", id="a")[0], 200)
        self.assertIsNone(json.loads(self.pedir("GET", "/api/noticia?rodada=r1&id=a")[1])["revisao"])

    def test_arquivo_aberto_no_excel(self):
        erro = PermissionError(13, "negado", "x.tmp", None, "pasta/revisoes.csv")
        with mock.patch.object(self.dados, "_gravar_revisoes", side_effect=erro):
            status, resposta = self.pedir("POST", "/api/revisao", json.dumps({"rodada": "r1", "id": "a", "acertou": "sim"}),
                                          **{"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        self.assertIn("revisoes.csv está aberto", json.loads(resposta)["erro"])

    def test_outros_sites_nao_usam_a_interface(self):
        self.assertEqual(self.pedir("GET", "/api/rodadas", Host="site.com")[0], 403)
        corpo = json.dumps({"rodada": "r1", "id": "a", "valor": "sustentada"})
        self.assertEqual(self.pedir("POST", "/api/julgamento", corpo, **{"Content-Type": "text/plain"})[0], 415)
        self.assertFalse((self.pasta / "julgamentos").exists())
        self.assertEqual(self.pedir("POST", "/api/julgamento", corpo, **{"Content-Type": "application/json"})[0], 200)
        self.assertTrue((self.pasta / "julgamentos/r1.csv").exists())


if __name__ == "__main__":
    unittest.main()
