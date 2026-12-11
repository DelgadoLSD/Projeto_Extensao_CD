import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from .. import contrato as c
from ..avaliacao import relatorio
from ..avaliacao.comparar import Rodada
from ..integracao import Analise, Noticia, Referencia, grupo1

REL, NAO, INC = c.RELEVANTE, c.NAO_RELEVANTE, c.INCONCLUSIVA
NOTICIAS = [Noticia(i, f"https://x.com/{i}", f"Título {i}", "Surto de dengue em Viçosa.") for i in "abcd"]
REFS = [Referencia("a", classificacao=REL, categorias=("desastre",)), Referencia("b", classificacao=REL),
        Referencia("c", classificacao=NAO, doenca_agravo=())]


def rodada(nome, modelo="llm", **classes):
    return Rodada(nome, [Analise(i, k, justificativa=f"porque {i}", modelo=modelo) for i, k in classes.items()])


def gerar(*rodadas, refs=REFS, noticias=NOTICIAS):
    return relatorio.montar(relatorio.calcular(noticias, list(rodadas), refs), datetime(2026, 12, 11, 10, 0))


def secao(texto, titulo):
    """Da linha que começa com o título até o próximo título do mesmo nível ou acima."""
    linhas = texto.split("\n")
    i = next(k for k, x in enumerate(linhas) if x.startswith(titulo))
    nivel = len(titulo.split(" ")[0])
    fim = next((k for k in range(i + 1, len(linhas))
                if linhas[k].startswith("#") and len(linhas[k].split(" ")[0]) <= nivel), len(linhas))
    return "\n".join(linhas[i:fim])


class TestRelatorio(unittest.TestCase):
    def test_erros_do_mais_grave_ao_menos_grave(self):
        t = gerar(rodada("v1", a=REL, b=NAO, c=REL))
        self.assertIn("Encontrou 1 das 2 notícias relevantes, com 1 alarme falso.", t)
        self.assertIn("Título b", secao(t, "#### Falsos negativos (1)"))
        self.assertIn("porque c", secao(t, "#### Falsos positivos (1)"))
        self.assertLess(t.index("Falsos negativos"), t.index("Falsos positivos"))
        self.assertIn("| 50,0% | 1 de 2 |", secao(t, "## Q1"))

    def test_sem_gabarito(self):
        t = gerar(rodada("v1", a=REL), refs=None)
        for q in ("## Q1", "## Q2"):
            self.assertIn("Não medida", secao(t, q))
        self.assertIn("## Q3", t)
        self.assertNotIn("None", t)

    def test_so_avisa_que_e_mock_quando_e(self):
        self.assertNotIn("mock", gerar(rodada("v1", a=REL)))
        self.assertIn("não valem como resultado", gerar(rodada("v1", a=REL), rodada("v2", "mock-regras", a=REL)))

    def test_comparacao(self):
        t = gerar(rodada("v1", a=REL, b=NAO, c=NAO), rodada("v2", a=REL, b=REL, c=None))
        self.assertIn("| v2 | 1 | 1 | 3 |", secao(t, "### Entre rodadas"))
        self.assertIn("v1: Não relevante; v2: Sem resposta válida. Certo: Não relevante.", t)
        self.assertIn("| Desastres | 1 | 100,0% | 100,0% |", t)

    def test_tipo_de_noticia_com_uma_rodada_so(self):
        self.assertIn("| Desastres | 1 | 0,0% |", gerar(rodada("v1", a=NAO, b=REL)))

    def test_extracao(self):
        r = Rodada("v1", [Analise("a", REL, ("epizootia",)), Analise("c", NAO, doenca_agravo=("dengue",))])
        t = secao(gerar(r), "## Q2")
        self.assertIn("Certo: Desastres. Modelo: Epizootias.", t)
        self.assertIn("Certo: nada. Modelo: dengue.", t)

    def test_fundamentacao(self):
        r = Rodada("v1", [Analise("a", REL, evidencias=("Surto de dengue", "isto foi inventado pelo modelo"),
                                  localidade=("Ubá",), justificativa="j")],
                   {"a": {"justificativa": "j", "julgamento": "nao_sustentada", "comentario": "exagerou"}})
        t = secao(gerar(r), "## Q3")
        self.assertIn("isto foi inventado", secao(t, "#### Trechos não encontrados (1)"))
        self.assertIn("Local: Ubá", t)
        self.assertIn("exagerou", secao(t, "#### Não sustentadas (1)"))

    def test_texto_de_fora_nao_estraga_o_documento(self):
        ruim = "# a | b\n\n<script> [x](y) *z*"
        n = [Noticia("a", "javascript:alert(1)", ruim, "t")]
        r = Rodada("v|1", [Analise("a", REL, justificativa=ruim)])
        t = gerar(r, refs=[Referencia("a", classificacao=NAO)], noticias=n)
        self.assertNotIn("javascript:", t)
        self.assertNotIn("\n# a", t)
        self.assertIn(r"\# a \| b \<script\> \[x\](y) \*z\*", t)
        for linha in t.split("\n"):
            if linha.startswith("| Rodada"):
                self.assertEqual(linha, r"| Rodada avaliada | v\|1 |")

    def test_muitos_exemplos_sao_cortados(self):
        ns = [Noticia(str(i), titulo=f"T{i}.", texto="t") for i in range(15)]
        t = gerar(rodada("v1", **{str(i): NAO for i in range(15)}), noticias=ns,
                  refs=[Referencia(str(i), classificacao=REL) for i in range(15)])
        s = secao(t, "#### Falsos negativos (15)")
        self.assertEqual(s.count("\n- "), relatorio.EXEMPLOS)
        self.assertIn("Mostrando 10 de 15", s)

    def test_intervalo(self):
        # Valores conhecidos do intervalo de Wilson
        for (certos, total), (baixo, alto) in {(5, 5): (.566, 1), (0, 10): (0, .278), (10, 12): (.552, .953)}.items():
            b, a = relatorio.intervalo(certos, total)
            self.assertAlmostEqual(b, baixo, 3)
            self.assertAlmostEqual(a, alto, 3)


class TestLinhaDeComando(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)
        self.gravar("n.json", [{**dict.fromkeys(grupo1.MAPA.values()), "id": "a", "titulo": "T", "texto": "t"}])
        self.gravar("v1.json", [{"id_noticia": "a", "classificacao": REL, "justificativa": "j"}])

    def gravar(self, nome, dado):
        (self.pasta / nome).write_text(json.dumps(dado), encoding="utf-8")

    def test_salva_sem_sobrescrever(self):
        p = self.pasta
        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()):
                relatorio.main(["--analises", str(p / "v1.json"), "--noticias", str(p / "n.json"), "--saida", str(p / "s")])
        self.assertEqual(len(list(p.glob("s/*/relatorio.md"))), 2)
        self.assertEqual(len(list(p.glob("s/*/fundamentacao.csv"))), 2)

    def test_erro_amigavel(self):
        with contextlib.redirect_stderr(io.StringIO()) as saida, self.assertRaises(SystemExit):
            relatorio.main(["--analises", str(self.pasta / "nada.json"), "--noticias", str(self.pasta / "n.json")])
        self.assertTrue(saida.getvalue().startswith("erro:"))

    def test_julgamentos_da_interface(self):
        (self.pasta / "v1.csv").write_text(
            "id_noticia;justificativa;julgamento;comentario\na;j;sustentada;\n", encoding="utf-8")
        for justificativa, esperado in (("j", 1), ("outra", 0)):  # a segunda mudou depois de julgada
            r = Rodada("v1", [Analise("a", REL, justificativa=justificativa)])
            usados = relatorio.usar_julgamentos_da_interface([r], [self.pasta / "v1.json"], self.pasta)
            self.assertEqual((len(r.julgamentos), len(usados)), (esperado, esperado))


if __name__ == "__main__":
    unittest.main()
