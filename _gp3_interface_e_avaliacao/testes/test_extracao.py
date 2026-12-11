import tempfile
import unittest
from pathlib import Path

from .. import contrato as c
from ..avaliacao import extracao as x
from ..avaliacao.alinhamento import Par
from ..avaliacao.avaliar import avaliar_com_referencias, resumo, salvar
from ..integracao import Analise, ErroDeFormato, Noticia, Referencia

REL = c.RELEVANTE


def par(id_="n", ref=None, texto="texto", **analise):
    analise.setdefault("classificacao", REL)
    return Par(Noticia(id_, titulo=id_, texto=texto), Analise(id_, **analise), Referencia(id_, **(ref or {})))


class TestChave(unittest.TestCase):
    def iguais(self, campo, *valores):
        self.assertEqual(len({x.chave(campo, v) for v in valores}), 1, valores)

    def diferentes(self, campo, *valores):
        self.assertEqual(len({x.chave(campo, v) for v in valores}), len(valores), valores)

    def test_doenca(self):
        self.iguais("doenca_agravo", "Mpox", "varíola dos macacos", "Monkeypox")
        self.iguais("doenca_agravo", "Covid-19", "COVID 19", "coronavírus")
        self.diferentes("doenca_agravo", "gripe", "gripe aviária", "dengue", "dengue grave")

    def test_local(self):
        self.iguais("localidade", "Viçosa", "VICOSA/MG", "Viçosa (MG)", "Viçosa - MG", "Viçosa, Minas Gerais",
                    "Viçosa MG", "município de Viçosa")
        self.iguais("localidade", "MG", "Minas Gerais", "estado de Minas Gerais")
        self.diferentes("localidade", "Viçosa", "Viçosa (AL)", "Minas Gerais", "Norte de Minas Gerais")

    def test_data(self):
        self.iguais("data_evento", "15 de novembro", "15/11", "no dia 15/11")
        self.iguais("data_evento", "15/11/2026", "2026-11-15", "15 de novembro de 2026")
        self.iguais("data_evento", "nesta segunda-feira", "segunda", "na segunda-feira")
        self.iguais("data_evento", "1º de maio", "01/05")
        self.diferentes("data_evento", "novembro", "dia 11", "15/11", "segunda-feira", "segunda-feira (16)")


class TestAvaliar(unittest.TestCase):
    def test_valores_calculados_a_mao(self):
        pares = [
            par("a", {"localidade": ("Viçosa", "Ubá")}, localidade=("Viçosa/MG", "Muriaé")),  # 1 certo, 1 falta, 1 sobra
            par("b", {"localidade": ("Ubá",)}, localidade=("ubá",)),                          # certo
            par("c", {"localidade": ()}),                                                      # certo: não tem
            par("d", {"localidade": ()}, localidade=("Leopoldina",)),                          # sobrou
            par("e", {"doenca_agravo": ("dengue",)}, localidade=("Cataguases",)),              # local não anotado
        ]
        m, _ = x.avaliar(pares)
        loc = m["campos"]["localidade"]
        self.assertEqual((loc["anotadas"], loc["certos"], loc["faltaram"], loc["sobraram"]), (4, 2, 1, 2))
        self.assertAlmostEqual(loc["precisao"], 2 / 4)
        self.assertAlmostEqual(loc["recall"], 2 / 3)
        self.assertAlmostEqual(loc["f1"], 4 / 7)
        self.assertAlmostEqual(loc["acuracia"], 2 / 4)
        self.assertEqual(m["campos"]["doenca_agravo"]["recall"], 0)
        self.assertNotIn("data_evento", m["campos"])  # ninguém anotou

    def test_sinonimos_repetidos_contam_uma_vez(self):
        m, _ = x.avaliar([par(ref={"doenca_agravo": ("mpox",)}, doenca_agravo=("Mpox", "varíola dos macacos"))])
        self.assertEqual(m["campos"]["doenca_agravo"]["certos"], 1)
        self.assertEqual(m["campos"]["doenca_agravo"]["acuracia"], 1)

    def test_data_com_alternativas(self):
        ref = {"data_evento": ("nesta segunda-feira", "16/11")}
        m, _ = x.avaliar([par("a", ref, data_evento="16 de novembro"), par("b", ref, data_evento="terça"),
                          par("c", ref)])
        d = m["campos"]["data_evento"]
        # alternativas não contam como várias respostas que faltaram
        self.assertEqual((d["certos"], d["faltaram"], d["sobraram"]), (1, 2, 1))

    def test_sem_resposta_do_llm_e_erro_mesmo_quando_o_certo_era_nada(self):
        m, linhas = x.avaliar([par(ref={"localidade": (), "evento": ()}, classificacao=None)])
        self.assertEqual(m["campos"]["localidade"]["acuracia"], 0)
        self.assertEqual(m["campos"]["evento"]["incorreto"], 1)
        self.assertEqual(linhas[0]["llm"], "SEM RESPOSTA")

    def test_noticia_sem_texto_fica_fora(self):
        m, linhas = x.avaliar([par(ref={"localidade": ("Ubá",)}, texto="")])
        self.assertEqual((m["sem_texto"], m["campos"], linhas), (1, {}, []))

    def test_planilha_comeca_pelos_erros(self):
        _, linhas = x.avaliar([par("a", {"localidade": ("Ubá",)}, localidade=("Ubá",)),
                               par("b", {"localidade": ("Ubá",)}, localidade=("Muriaé",))])
        self.assertEqual([y["resultado"] for y in linhas], ["incorreto", "correto"])
        self.assertEqual((linhas[0]["faltou"], linhas[0]["sobrou"]), ("Ubá", "Muriaé"))


class TestEvento(unittest.TestCase):
    pares = [par("a", {"evento": ("Surto de sarna",)}, evento="Casos de sarna em escola"),
             par("b", {"evento": ()}),
             par("c", {"evento": ()}, evento="Inventado"),
             par("d", {"evento": ("Enchente",)}, evento="Chuva")]

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def preencher(self, valor, campo="a"):
        _, linhas = x.avaliar(self.pares)
        for y in linhas:
            if y["id_noticia"] == campo:
                y["julgamento"] = valor
        salvar(self.pasta / "r", {}, extracao=linhas)
        return self.pasta / "r/extracao.csv"

    def test_sem_julgamento(self):
        e = x.avaliar(self.pares)[0]["campos"]["evento"]
        self.assertEqual((e["anotadas"], e["a_julgar"], e["correto"], e["incorreto"]), (4, 2, 1, 1))

    def test_com_julgamento(self):
        j = x.ler_julgamentos(self.preencher("Correto"))
        m, linhas = x.avaliar(self.pares, j)
        e = m["campos"]["evento"]
        self.assertEqual((e["a_julgar"], e["correto"], e["incorreto"]), (1, 2, 1))
        self.assertAlmostEqual(e["taxa_correta"], 2 / 3)
        self.assertIn("correto", [y["julgamento"] for y in linhas])

    def test_valor_invalido(self):
        with self.assertRaisesRegex(ErroDeFormato, "talvez"):
            x.ler_julgamentos(self.preencher("talvez"))

    def test_planilha_de_outra_rodada(self):
        j = x.ler_julgamentos(self.preencher("correto"))
        with self.assertRaisesRegex(ErroDeFormato, "outra rodada"):
            x.avaliar([par("a", {"evento": ("Surto de sarna",)}, evento="Outro")], j)
        with self.assertRaisesRegex(ErroDeFormato, "outra rodada"):
            x.avaliar([par("z", {"evento": ("Y",)}, evento="X")], j)


class TestIntegrada(unittest.TestCase):
    def test_referencia_so_com_extracao(self):
        m, planilhas = avaliar_com_referencias(
            [Noticia("a", texto="t")], [Analise("a", REL, localidade=("Ubá",))],
            [Referencia("a", localidade=("Ubá",))])
        self.assertNotIn("classificacao", m)
        self.assertEqual(set(planilhas), {"extracao"})
        self.assertIn("EXTRAÇÃO", resumo({"modelos": ["m / v"], **m}))


if __name__ == "__main__":
    unittest.main()
