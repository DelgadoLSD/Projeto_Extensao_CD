"""Testes do contrato G2 -> G3.

O teste `test_prompts_do_gp2_batem_com_o_contrato` é o alarme de mudança: se
o G2 alterar campos, categorias ou classes nos prompts, ele falha e diz o que
mudou. Nesse caso, conversar com o G2 e atualizar `integracao/grupo2.py` (nome
trocado) ou `contrato.py` (campo ou valor novo).
"""

import unittest
from pathlib import Path

from .. import contrato as c
from ..integracao import grupo2

PROMPTS = Path(__file__).resolve().parents[2] / "_gp2_analise_llm" / "prompts"


class TestPromptsDoGP2(unittest.TestCase):
    def test_prompts_do_gp2_batem_com_o_contrato(self):
        arquivos = sorted(PROMPTS.glob("*/sistema.txt"))
        if not arquivos:
            self.skipTest("prompts do G2 não encontrados")
        for arq in arquivos:
            with self.subTest(prompt=arq.parent.name):
                self.assertEqual(grupo2.diferencas_do_prompt(arq), [])


class TestNormalizar(unittest.TestCase):
    def analise_valida(self):
        return {
            c.CAMPO_ID: "abc",
            "evento": "Surto de dengue",
            "evidencias": ["trecho"],
            "doenca_agravo": ["dengue"],
            "localidade": ["Viçosa"],
            "data_evento": None,
            "incertezas": [],
            "categorias": ["perfil_epidemiologico"],
            "justificativa": "Aumento de casos.",
            "classificacao": c.RELEVANTE,
            c.CAMPO_METADADOS: {"modelo": "x"},
        }

    def test_analise_valida_nao_tem_problemas(self):
        self.assertEqual(c.validar(self.analise_valida()), [])

    def test_campo_ausente_vira_vazio_e_e_registrado(self):
        a = self.analise_valida()
        del a["incertezas"]
        n = c.normalizar(a)
        self.assertEqual(n["incertezas"], [])
        self.assertIn("campo ausente: incertezas", n["_problemas"])

    def test_texto_em_campo_de_lista_vira_lista(self):
        a = self.analise_valida()
        a["localidade"] = "Viçosa"
        self.assertEqual(c.normalizar(a)["localidade"], ["Viçosa"])

    def test_valores_com_maiusculas_ou_espacos_sao_aceitos(self):
        a = self.analise_valida()
        a["classificacao"] = "Potencialmente Relevante"
        a["categorias"] = ["Perfil-Epidemiologico"]
        n = c.normalizar(a)
        self.assertEqual(n["classificacao"], c.RELEVANTE)
        self.assertEqual(n["categorias"], ["perfil_epidemiologico"])
        self.assertEqual(n["_problemas"], [])

    def test_classe_invalida_vira_none(self):
        a = self.analise_valida()
        a["classificacao"] = "Relevante"
        n = c.normalizar(a)
        self.assertIsNone(n["classificacao"])
        self.assertTrue(n["_problemas"])

    def test_campos_extras_do_gp2_sao_mantidos(self):
        a = self.analise_valida()
        a["recomendacao"] = "encaminhar"
        self.assertEqual(c.normalizar(a)["recomendacao"], "encaminhar")

    def test_nao_altera_a_entrada(self):
        a = self.analise_valida()
        a["localidade"] = "Viçosa"
        c.normalizar(a)
        self.assertEqual(a["localidade"], "Viçosa")


if __name__ == "__main__":
    unittest.main()
