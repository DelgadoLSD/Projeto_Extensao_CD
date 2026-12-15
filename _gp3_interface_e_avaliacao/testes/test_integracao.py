"""Testes da camada que isola o G3 dos formatos dos outros grupos."""

import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .. import contrato as c
from ..integracao import ErroDeFormato, grupo1, grupo2, referencias
from ..integracao.leitura import ler_json

FORMATO_G1 = Path(__file__).resolve().parents[2] / "_gp1_coleta/comum/noticia.py"
ANALISE = {
    "id_noticia": "n1", "evento": "Surto", "evidencias": ["trecho"], "doenca_agravo": ["dengue"],
    "localidade": ["Viçosa"], "data_evento": None, "incertezas": [], "categorias": ["epizootia"],
    "justificativa": "Porque sim.", "classificacao": "potencialmente_relevante",
    "metadados": {"modelo": "m", "versao_prompt": "v2"},
}


class ComPasta(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def arquivo(self, nome, conteudo, encoding="utf-8"):
        caminho = self.pasta / nome
        caminho.write_text(conteudo, encoding=encoding)
        return caminho


class TestGrupo1(ComPasta):
    def test_campo_renomeado_so_muda_o_mapa(self):
        with patch.dict(grupo1.MAPA, {"id": "codigo", "texto": "conteudo.corpo"}):
            n = grupo1.converter({"codigo": 7, "conteudo": {"corpo": "abc"}})
        self.assertEqual((n.id, n.texto), ("7", "abc"))

    def test_sem_id_diz_onde_ajustar(self):
        with self.assertRaisesRegex(ErroDeFormato, "grupo1.py"):
            grupo1.converter({"codigo": "x"})

    def test_texto_nulo_e_falha_na_coleta(self):
        n = grupo1.converter({"id": "x", "texto": None, "status_extracao": "falha"})
        self.assertEqual((n.texto, n.extraida), ("", False))


    def noticias(self, **extra):
        boa = {"id": "x", "link": None, "titulo": "T", "texto": "abc", "fonte": None,
               "data_publicacao": None, "status_extracao": "ok"}
        return self.arquivo("n.json", json.dumps([boa, {**boa, "id": "y", **extra}]))

    def test_campo_vazio_nao_e_problema(self):
        self.assertEqual(len(grupo1.carregar(self.noticias(texto=None, titulo=None))), 2)

    def test_avisa_se_um_campo_sumir(self):
        for campo in grupo1.MAPA.values():
            brutas = json.loads(self.noticias().read_text())
            brutas[1]["novo_nome"] = brutas[1].pop(campo)
            caminho = self.arquivo("n.json", json.dumps(brutas))
            with self.subTest(campo=campo), self.assertRaises(ErroDeFormato) as erro:
                grupo1.carregar(caminho)
            for trecho in (repr(campo), "1 de 2", "novo_nome", "grupo1.py"):
                self.assertIn(trecho, str(erro.exception))

    def test_avisa_se_surgir_um_status(self):
        with self.assertRaisesRegex(ErroDeFormato, "bloqueada"):
            grupo1.carregar(self.noticias(status_extracao="bloqueada"))

    def test_nome_antigo_continua_valendo(self):
        with patch.dict(grupo1.MAPA, {"texto": "conteudo"}):
            self.assertEqual(grupo1.carregar(self.noticias())[0].texto, "abc")

    def test_codigo_do_g1_bate_com_o_mapa(self):
        """Alarme de mudança: falha se o G1 renomear um campo ou mudar os status.

        Nesse caso, falar com o G1 e atualizar MAPA ou STATUS em integracao/grupo1.py.
        Se o arquivo do G1 mudou de lugar, atualizar FORMATO_G1 neste teste.
        """
        # Só lê o arquivo, sem importar: assim não depende das bibliotecas do G1.
        valores = {}
        for x in ast.parse(FORMATO_G1.read_text(encoding="utf-8")).body:
            if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name) \
                    and x.targets[0].id in ("CAMPOS", "STATUS"):
                valores[x.targets[0].id] = set(ast.literal_eval(x.value))
        usados = {externo.split(".")[0] for externo in grupo1.MAPA.values()}
        self.assertEqual(usados - valores["CAMPOS"], set(), "campos que o G1 não manda mais")
        self.assertEqual(valores["STATUS"], set(grupo1.STATUS))


class TestGrupo2(unittest.TestCase):
    def test_converte(self):
        a = grupo2.converter(ANALISE)
        self.assertEqual(a.classificacao, c.RELEVANTE)
        self.assertEqual(a.localidade, ("Viçosa",))
        self.assertEqual((a.modelo, a.versao_prompt), ("m", "v2"))
        self.assertEqual(a.problemas, ())

    def test_campo_e_valor_renomeados_so_mudam_a_traducao(self):
        nova = {k: v for k, v in ANALISE.items() if k != "classificacao"}
        nova["resultado"] = {"classe": "Relevante"}
        with patch.dict(grupo2.MAPA, {"classificacao": "resultado.classe"}), \
                patch.dict(grupo2.VALORES, {"relevante": c.RELEVANTE}):
            self.assertEqual(grupo2.converter(nova), grupo2.converter(ANALISE))

    def test_rodada_antiga_continua_legivel_depois_da_mudanca(self):
        with patch.dict(grupo2.MAPA, {"classificacao": "resultado.classe"}):
            self.assertEqual(grupo2.converter(ANALISE).classificacao, c.RELEVANTE)

    def test_valor_nao_combinado_e_problema(self):
        a = grupo2.converter({**ANALISE, "classificacao": "Relevante"})
        self.assertIsNone(a.classificacao)
        self.assertTrue(a.problemas)

    def test_le_data_hora_e_erro_formato(self):
        a = grupo2.converter({"id_noticia": "n", "metadados": {
            "data_hora": "2026-12-10T14:00:00-03:00", "erro_formato": True}})
        self.assertEqual(a.data_hora, "2026-12-10T14:00:00-03:00")
        self.assertIs(a.erro_formato, True)
        self.assertIsNone(grupo2.converter({"id_noticia": "n"}).erro_formato)

    def test_erro_de_execucao_vira_analise_sem_classe(self):
        a = grupo2.converter({"id_noticia": "n", "metadados": {"erro_execucao": "caiu"}})
        self.assertIsNone(a.classificacao)
        self.assertEqual(a.erro_execucao, "caiu")

    def test_sem_id_diz_onde_ajustar(self):
        with self.assertRaisesRegex(ErroDeFormato, "grupo2.py"):
            grupo2.converter({"classificacao": "inconclusiva"})


class TestLerJson(ComPasta):
    def test_lista_objeto_com_lista_e_jsonl(self):
        esperado = [{"id": "a"}, {"id": "b"}]
        for texto in (json.dumps(esperado), json.dumps({"versao": 1, "itens": esperado}),
                      '{"id": "a"}\n{"id": "b"}\n'):
            with self.subTest(texto):
                self.assertEqual(ler_json(self.arquivo("x.json", texto)), esperado)

    def test_json_invalido(self):
        with self.assertRaises(ErroDeFormato):
            ler_json(self.arquivo("x.json", "não é json"))


class TestReferencias(ComPasta):
    def test_vazio_nenhum_e_varios(self):
        arq = self.arquivo("r.csv", "link;classificacao;doenca_agravo;localidade;data_evento\n"
                           "http://a;Nao Relevante;dengue|zika;NENHUM;\n", encoding="cp1252")
        (r,) = referencias.carregar(arq)
        self.assertEqual(r.classificacao, c.NAO_RELEVANTE)
        self.assertEqual(r.doenca_agravo, ("dengue", "zika"))
        self.assertEqual(r.localidade, ())      # anotado: não tem
        self.assertIsNone(r.data_evento)        # não anotado
        self.assertIsNone(r.categorias)         # coluna nem existe

    def test_classe_errada_diz_a_linha(self):
        arq = self.arquivo("r.csv", "id_noticia,classificacao\na,inconclusiva\nb,talvez\n")
        with self.assertRaisesRegex(ErroDeFormato, "linha 3"):
            referencias.carregar(arq)

    def test_rotulagem_usa_so_o_que_concorda(self):
        def rotulo(n, classe, cat=""):
            return {"Nº": n, "Classificação": classe, "Categoria principal": cat}
        noticias = [{"Nº": n, "Link": f"http://{n}"} for n in ("N1", "N2", "N3", "N4")]
        rel, nao = c.RELEVANTE, c.NAO_RELEVANTE
        refs = referencias.juntar_rotulos_g2(
            noticias,
            [rotulo("N1", rel, "desastre"), rotulo("N2", rel, "epizootia"), rotulo("N3", rel), rotulo("N4", "")],
            [rotulo("N1", rel, "desastre"), rotulo("N2", rel, "desastre"), rotulo("N3", nao), rotulo("N4", "")])
        self.assertEqual([(r.link, r.categorias) for r in refs],
                         [("http://N1", ("desastre",)), ("http://N2", None)])


if __name__ == "__main__":
    unittest.main()
