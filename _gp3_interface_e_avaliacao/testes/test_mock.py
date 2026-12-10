import json
import unittest
from pathlib import Path

from .. import contrato as c
from ..analisador import AdaptadorGP2, analisar_lote, obter_analisador
from ..mock.analisador_mock import AnalisadorMock, Falhas

AMOSTRA = (Path(__file__).resolve().parents[2]
           / "_gp1_coleta" / "amostras" / "rss_g1_zona_da_mata_2026-11-25.json")

NOTICIA = {
    "id": "n1",
    "titulo": "Aulas são suspensas após suspeita de casos de sarna em escola de Viçosa",
    "texto": ("As aulas foram suspensas nesta quarta-feira após cinco casos suspeitos de "
              "sarna em Viçosa. A Secretaria de Saúde acompanha a situação."),
    "status_extracao": "ok",
}


def sem_tempo(analise):
    """Tira o que muda a cada execução (hora e tempo)."""
    a = json.loads(json.dumps(analise))
    a[c.CAMPO_METADADOS].pop("data_hora")
    return a


class TestMock(unittest.TestCase):
    def test_saida_valida_no_contrato(self):
        self.assertEqual(c.validar(AnalisadorMock().analisar(NOTICIA)), [])

    def test_classifica_caso_obvio(self):
        a = AnalisadorMock().analisar(NOTICIA)
        self.assertEqual(a["classificacao"], c.RELEVANTE)
        self.assertIn("perfil_epidemiologico", a["categorias"])
        self.assertEqual(a["localidade"], ["Viçosa"])
        self.assertEqual(a["data_evento"], "nesta quarta-feira")

    def test_deterministico(self):
        m = AnalisadorMock(falhas=Falhas(0.5, 0.5, 0.5), semente=7)
        self.assertEqual(sem_tempo(m.analisar(NOTICIA)), sem_tempo(m.analisar(NOTICIA)))

    def test_sem_texto_vira_inconclusiva(self):
        a = AnalisadorMock().analisar({"id": "n2", "texto": "", "status_extracao": "falha"})
        self.assertEqual(a["classificacao"], c.INCONCLUSIVA)
        self.assertIn("texto não extraído", a["incertezas"])

    def test_evidencia_inventada_nao_esta_no_texto(self):
        a = AnalisadorMock(falhas=Falhas(evidencia_inventada=1.0)).analisar(NOTICIA)
        self.assertIn("evidencia_inventada", a[c.CAMPO_METADADOS]["falhas_injetadas"])
        self.assertNotIn(a["evidencias"][0], NOTICIA["texto"])

    def test_erro_formato_e_detectado_pela_validacao(self):
        a = AnalisadorMock(falhas=Falhas(erro_formato=1.0)).analisar(NOTICIA)
        self.assertTrue(a[c.CAMPO_METADADOS]["erro_formato"])
        self.assertTrue(c.validar(a))

    @unittest.skipUnless(AMOSTRA.exists(), "amostra do G1 não encontrada")
    def test_amostra_do_g1_sem_falhas(self):
        noticias = json.loads(AMOSTRA.read_text(encoding="utf-8"))
        for noticia, a in zip(noticias, analisar_lote(noticias, AnalisadorMock())):
            with self.subTest(id=noticia["id"]):
                self.assertEqual(c.validar(a), [])
                self.assertEqual(a[c.CAMPO_ID], noticia["id"])
                for trecho in a["evidencias"] + a["localidade"] + a["doenca_agravo"]:
                    self.assertIn(trecho, noticia["texto"])  # tudo copiado literalmente


# --- Troca pelo módulo do G2 ---------------------------------------------------

def funcao_que_devolve_json(noticia):
    return json.dumps({"classificacao": "nao_relevante"})


class ClasseDoGP2:
    def analisar(self, noticia):
        return {"classificacao": "inconclusiva"}


def funcao_que_quebra(noticia):
    raise RuntimeError("modelo fora do ar")


class TestAdaptadorGP2(unittest.TestCase):
    alvo = __name__

    def test_funcao_que_devolve_json_em_texto(self):
        a = AdaptadorGP2(f"{self.alvo}:funcao_que_devolve_json").analisar({"id": "x"})
        self.assertEqual(a["classificacao"], "nao_relevante")
        self.assertEqual(a[c.CAMPO_ID], "x")  # id reposto se o G2 não mandar

    def test_classe_com_metodo_analisar(self):
        a = obter_analisador("gp2", alvo=f"{self.alvo}:ClasseDoGP2").analisar({"id": "x"})
        self.assertEqual(a["classificacao"], "inconclusiva")

    def test_erro_numa_noticia_nao_para_o_lote(self):
        analisador = AdaptadorGP2(f"{self.alvo}:funcao_que_quebra")
        saida = analisar_lote([{"id": "a"}, {"id": "b"}], analisador)
        self.assertEqual([s[c.CAMPO_ID] for s in saida], ["a", "b"])
        self.assertIn("modelo fora do ar", saida[0][c.CAMPO_METADADOS]["erro_execucao"])


if __name__ == "__main__":
    unittest.main()
