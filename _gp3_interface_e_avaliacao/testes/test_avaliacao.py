import tempfile
import unittest
from pathlib import Path

from .. import contrato as c
from ..avaliacao import classificacao
from ..avaliacao.alinhamento import alinhar, chave_link
from ..avaliacao.avaliar import avaliar_com_referencias, resumo, salvar
from ..integracao import Analise, ErroDeFormato, Noticia, Referencia

REL, NAO, INC = c.RELEVANTE, c.NAO_RELEVANTE, c.INCONCLUSIVA


class TestClassificacao(unittest.TestCase):
    def test_valores_calculados_a_mao(self):
        m = classificacao.avaliar([(REL, REL), (REL, REL), (REL, NAO), (REL, INC), (REL, None),
                                   (NAO, NAO), (NAO, NAO), (NAO, REL), (INC, INC), (INC, NAO)])
        rel = m["por_classe"][REL]
        self.assertAlmostEqual(rel["precisao"], 2 / 3)
        self.assertAlmostEqual(rel["recall"], 2 / 5)       # a resposta inválida conta como erro
        self.assertAlmostEqual(rel["f1"], 1 / 2)
        self.assertAlmostEqual(m["por_classe"][NAO]["f1"], 4 / 7)
        self.assertAlmostEqual(m["por_classe"][INC]["f1"], 1 / 2)
        self.assertAlmostEqual(m["f1_macro"], (1 / 2 + 4 / 7 + 1 / 2) / 3)
        self.assertAlmostEqual(m["acuracia"], 5 / 10)
        self.assertAlmostEqual(m["recall_triagem"], 3 / 5)
        self.assertEqual(m["sem_resposta_valida"], 1)

    def test_classe_fora_da_referencia_nao_entra_no_macro(self):
        m = classificacao.avaliar([(REL, REL), (NAO, NAO)])
        self.assertIsNone(m["por_classe"][INC]["f1"])
        self.assertEqual(m["f1_macro"], 1.0)

    def test_classe_nunca_prevista_tem_f1_zero(self):
        m = classificacao.avaliar([(REL, NAO), (NAO, NAO)])
        self.assertIsNone(m["por_classe"][REL]["precisao"])
        self.assertEqual(m["por_classe"][REL]["f1"], 0)

    def test_tipos_de_erro(self):
        t = classificacao.tipo_de_erro
        self.assertIsNone(t(REL, REL))
        self.assertEqual(t(REL, NAO), "falso_negativo")
        self.assertEqual(t(NAO, REL), "falso_positivo")
        self.assertEqual(t(REL, INC), "relevante_para_revisao")
        self.assertEqual(t(REL, None), "sem_resposta_valida")


class TestAlinhamento(unittest.TestCase):
    noticias = [Noticia("n1", "https://www.g1.com/a/"), Noticia("n2", "https://g1.com/b")]

    def test_por_id_por_link_e_sobras(self):
        refs = [Referencia(link="http://g1.com/a?utm_source=x#topo"), Referencia(id_noticia="n2"),
                Referencia(link="http://g1.com/outra")]
        al = alinhar(self.noticias, [Analise("n1")], refs)
        self.assertEqual([p.noticia.id for p in al.pares], ["n1"])
        self.assertEqual(al.sem_analise, [refs[1]])
        self.assertEqual(al.sem_noticia, [refs[2]])

    def test_parametro_que_identifica_a_pagina_e_mantido(self):
        self.assertNotEqual(chave_link("http://x.com/?p=1"), chave_link("http://x.com/?p=2"))

    def test_repeticao_e_erro(self):
        refs = [Referencia(id_noticia="n1"), Referencia(link="https://g1.com/a")]
        with self.assertRaises(ErroDeFormato):
            alinhar(self.noticias, [Analise("n1")], refs)
        with self.assertRaises(ErroDeFormato):
            alinhar(self.noticias, [Analise("n1"), Analise("n1")], [])


class TestRodada(unittest.TestCase):
    def test_metricas_erros_e_arquivos(self):
        noticias = [Noticia(x, titulo=x, texto="texto") for x in "abc"]
        analises = [Analise("a", REL, modelo="mock-regras"), Analise("b", NAO), Analise("c")]
        refs = [Referencia("a", classificacao=REL), Referencia("b", classificacao=REL),
                Referencia("c", localidade=("Viçosa",))]  # sem classe: fora da classificação
        metricas, planilhas = avaliar_com_referencias(noticias, analises, refs)
        self.assertEqual(metricas["cobertura"]["avaliadas"], 3)
        self.assertEqual(metricas["classificacao"]["total"], 2)
        self.assertEqual([(e["id_noticia"], e["erro"]) for e in planilhas["erros"]], [("b", "falso_negativo")])
        self.assertIn("mock", resumo({"modelos": ["mock / x"], **metricas}))
        with tempfile.TemporaryDirectory() as t:
            salvar(Path(t) / "r", metricas, **planilhas)
            self.assertIn("falso_negativo", (Path(t) / "r/erros.csv").read_text("utf-8-sig"))

    def test_noticia_sem_texto_fica_fora_das_metricas_e_e_contada(self):
        noticias = [Noticia("a", texto="texto"), Noticia("b", texto="texto"),
                    Noticia("c", texto="", extraida=False)]
        analises = [Analise("a", REL), Analise("b", NAO), Analise("c", c.INCONCLUSIVA)]
        refs = [Referencia(i, classificacao=REL) for i in "abc"]
        metricas, planilhas = avaliar_com_referencias(noticias, analises, refs)
        self.assertEqual(metricas["cobertura"]["sem_texto"], 1)
        self.assertEqual(metricas["cobertura"]["avaliadas"], 3)
        self.assertEqual(metricas["classificacao"]["total"], 2)
        self.assertEqual([e["id_noticia"] for e in planilhas["erros"]], ["b"])
        self.assertIn("falha na extração", resumo({"modelos": ["m / x"], **metricas}))

    def test_sem_nada_em_comum_e_erro(self):
        with self.assertRaises(ErroDeFormato):
            avaliar_com_referencias([Noticia("a")], [Analise("a", REL)], [Referencia("z", classificacao=REL)])


if __name__ == "__main__":
    unittest.main()
