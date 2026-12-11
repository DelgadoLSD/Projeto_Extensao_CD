import csv
import json
import tempfile
import unittest
from pathlib import Path

from .. import contrato as c
from ..analisador import analisar_lote
from ..avaliacao import fundamentacao as f
from ..avaliacao.avaliar import main, salvar
from ..integracao import Analise, ErroDeFormato, Noticia, grupo1, grupo2
from ..mock.analisador_mock import AnalisadorMock, Falhas
from .test_mock import AMOSTRA

NOTICIA = Noticia(
    "n1", titulo="Sarna fecha escola em Viçosa",
    texto=("As aulas foram suspensas nesta quarta-feira após 5 casos suspeitos de sarna.\n"
           "A Secretaria de Saúde disse que “acompanha a situação” – e vai investigar a origem."))


class TestEvidencia(unittest.TestCase):
    def confere(self, trecho, esperado):
        self.assertEqual(f.conferir_evidencia(trecho, NOTICIA), esperado)

    def test_literal_mesmo_com_aspas_espacos_e_maiusculas_diferentes(self):
        self.confere("as aulas foram  suspensas\nnesta quarta-feira", f.LITERAL)
        self.confere('"A Secretaria de Saúde disse que "acompanha a situação" - e vai investigar."', f.LITERAL)

    def test_corte_no_meio_so_vale_na_ordem_do_texto(self):
        self.confere("As aulas foram suspensas [...] vai investigar a origem", f.LITERAL)
        self.confere("vai investigar a origem [...] As aulas foram suspensas", f.NAO_ENCONTRADA)
        self.confere("casos ... origem", f.NAO_ENCONTRADA)  # pedaços curtos demais

    def test_titulo(self):
        self.confere("Sarna fecha escola", f.NO_TITULO)

    def test_aproximada(self):
        self.confere("As aulas estão suspensas nesta quarta-feira após 5 casos suspeitos de sarna", f.APROXIMADA)

    def test_numero_trocado_nao_e_aproximada(self):
        self.confere("As aulas foram suspensas nesta quarta-feira após 50 casos suspeitos de sarna", f.NAO_ENCONTRADA)

    def test_inventada_ou_vazia(self):
        self.confere("Dez pessoas morreram no hospital", f.NAO_ENCONTRADA)
        self.confere("...", f.NAO_ENCONTRADA)

    def test_texto_mais_curto_que_o_trecho(self):
        self.assertEqual(f.conferir_evidencia("um trecho bem maior que o texto", Noticia("x", texto="oi")),
                         f.NAO_ENCONTRADA)


class TestForaDoTexto(unittest.TestCase):
    def test_so_acusa_o_que_nao_aparece(self):
        a = Analise("n1", doenca_agravo=("Sarna", "dengue"), localidade=("VICOSA", "Viço"),
                    data_evento="nesta quarta-feira")
        self.assertEqual(f.fora_do_texto(a, NOTICIA), ["doenca_agravo: dengue", "localidade: Viço"])


class TestRodada(unittest.TestCase):
    def test_contagens(self):
        noticias = [NOTICIA, Noticia("n2", texto="abc"), Noticia("n3", extraida=False), Noticia("n4", texto="x")]
        analises = [
            Analise("n1", c.RELEVANTE, evidencias=("As aulas foram suspensas", "Dez mortos"), justificativa="j"),
            Analise("n2", c.INCONCLUSIVA),           # devia ter evidência
            Analise("n3", c.INCONCLUSIVA),           # sem texto
            Analise("n4"),                           # LLM não respondeu
            Analise("outra", c.NAO_RELEVANTE),       # notícia desconhecida
        ]
        m, linhas = f.avaliar(noticias, analises)
        self.assertEqual(m["analises_avaliadas"], 2)
        self.assertEqual(m["nao_avaliadas"], {"sem_texto": 1, "sem_resposta": 1, "sem_noticia": 1})
        self.assertEqual(m["evidencias"]["taxa_literal"], 0.5)
        self.assertEqual(m["evidencias"]["noticias_com_evidencia_nao_encontrada"], 1)
        self.assertEqual(m["evidencias"]["noticias_sem_evidencia_que_deveriam_ter"], 1)
        self.assertEqual(m["justificativas"]["sem_justificativa"], 1)
        self.assertEqual([x["id_noticia"] for x in linhas], ["n1", "n2"])

    def test_sem_evidencias_a_taxa_e_none(self):
        m, _ = f.avaliar([NOTICIA], [Analise("n1", c.NAO_RELEVANTE)])
        self.assertIsNone(m["evidencias"]["taxa_literal"])
        self.assertEqual(m["evidencias"]["noticias_sem_evidencia_que_deveriam_ter"], 0)

    @unittest.skipUnless(AMOSTRA.exists(), "amostra do G1 não encontrada")
    def test_acha_exatamente_as_evidencias_inventadas_pelo_mock(self):
        brutas = grupo1.ler_brutas(AMOSTRA)
        saidas = analisar_lote(brutas, AnalisadorMock(Falhas(evidencia_inventada=0.5)))
        noticias = {n.id: n for n in grupo1.carregar(AMOSTRA)}
        injetadas = {s["id_noticia"] for s in saidas if s["metadados"]["falhas_injetadas"]}
        achadas = {a.id_noticia for a in map(grupo2.converter, saidas)
                   if any(f.conferir_evidencia(e, noticias[a.id_noticia]) != f.LITERAL for e in a.evidencias)}
        self.assertTrue(injetadas)
        self.assertEqual(achadas, injetadas)


class TestJulgamentos(unittest.TestCase):
    analises = [Analise("n1", c.RELEVANTE, justificativa="linha 1\nlinha; 2"),
                Analise("n2", c.RELEVANTE, justificativa="outra")]
    noticias = [NOTICIA, Noticia("n2", texto="abc")]

    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def preencher(self, valor):
        """Gera a planilha como o avaliar.py, preenche n1 e devolve o caminho."""
        _, linhas = f.avaliar(self.noticias, self.analises)
        for x in linhas:
            if x["id_noticia"] == "n1":
                x["julgamento"] = valor
        salvar(self.pasta / "r", {}, fundamentacao=linhas)
        return self.pasta / "r/fundamentacao.csv"

    def test_ida_e_volta(self):
        julgamentos = f.ler_julgamentos(self.preencher("Não sustentada"))
        m, linhas = f.avaliar(self.noticias, self.analises, julgamentos)
        j = m["justificativas"]
        self.assertEqual((j["total"], j["julgadas"], j["nao_sustentada"], j["taxa_sustentada"]), (2, 1, 1, 0))
        self.assertEqual(j["por_classe"][c.RELEVANTE]["julgadas"], 1)
        self.assertIn("nao_sustentada", [x["julgamento"] for x in linhas])  # não se perde na nova planilha

    def test_valor_invalido(self):
        with self.assertRaisesRegex(ErroDeFormato, "talvez"):
            f.ler_julgamentos(self.preencher("talvez"))

    def test_planilha_de_outra_rodada(self):
        julgamentos = f.ler_julgamentos(self.preencher("sustentada"))
        with self.assertRaisesRegex(ErroDeFormato, "outra rodada"):
            f.avaliar(self.noticias, [Analise("n1", c.RELEVANTE, justificativa="mudou")], julgamentos)


class TestLinhaDeComando(unittest.TestCase):
    def test_sem_referencias_avalia_so_a_fundamentacao(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "n.json").write_text(json.dumps([{
                **dict.fromkeys(grupo1.MAPA.values()), "id": "a", "texto": "Há um surto."}]))
            (t / "a.json").write_text(json.dumps([{"id_noticia": "a", "evidencias": ["um surto"],
                                                    "classificacao": c.RELEVANTE}]))
            main(["--analises", str(t / "a.json"), "--noticias", str(t / "n.json"), "--saida", str(t / "s")])
            (pasta,) = (t / "s").iterdir()
            self.assertEqual({x.name for x in pasta.iterdir()}, {"metricas.json", "fundamentacao.csv"})
            with open(pasta / "fundamentacao.csv", encoding="utf-8-sig", newline="") as arq:
                (linha,) = csv.DictReader(arq, delimiter=";")
            self.assertEqual(linha["evidencias"], "[literal] um surto")


if __name__ == "__main__":
    unittest.main()
