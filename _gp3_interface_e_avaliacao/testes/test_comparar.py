import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from .. import contrato as c
from ..avaliacao import fundamentacao
from ..avaliacao.avaliar import salvar as salvar_avaliacao
from ..avaliacao.comparar import Rodada, aplicar_julgamentos, comparar, main, montar_rodadas, resumo
from ..integracao import Analise, ErroDeFormato, Noticia, Referencia, grupo1

REL, NAO, INC = c.RELEVANTE, c.NAO_RELEVANTE, c.INCONCLUSIVA


def rodada(nome, modelo="m", **classes):
    return Rodada(nome, [Analise(i, k, modelo=modelo, versao_prompt=nome) for i, k in classes.items()])


NOTICIAS = [Noticia(i, titulo=i, texto="texto") for i in "abcd"]
REFS = [Referencia("a", classificacao=REL, categorias=("desastre",)),
        Referencia("b", classificacao=REL, categorias=("desastre", "epizootia")),
        Referencia("c", classificacao=NAO, categorias=())]


class TestComparar(unittest.TestCase):
    def test_metricas_e_mudancas(self):
        r = comparar(NOTICIAS, [rodada("v1", a=REL, b=NAO, c=NAO, d=REL),
                                rodada("v2", a=REL, b=REL, c=REL, d=NAO)], REFS)
        self.assertAlmostEqual(r["rodadas"]["v1"]["classificacao"]["acuracia"], 2 / 3)
        self.assertEqual(r["contra_a_base"]["v2"], {"noticias": 3, "passou_a_acertar": 1, "passou_a_errar": 1})
        self.assertEqual(r["por_categoria"]["desastre"], {"noticias": 2, "acuracia": {"v1": 0.5, "v2": 1.0}})
        self.assertEqual(r["por_categoria"]["nenhuma"]["acuracia"], {"v1": 1.0, "v2": 0.0})
        # d não tem gabarito: aparece nas diferenças, por último
        self.assertEqual([x["id_noticia"] for x in r["diferencas"]], ["b", "c", "d"])

    def test_so_compara_o_que_todas_analisaram(self):
        r = comparar(NOTICIAS, [rodada("v1", a=REL, b=NAO), rodada("v2", a=REL, zzz=REL)], REFS)
        self.assertEqual(r["noticias_comparadas"], 1)
        self.assertEqual(r["fora_da_comparacao"], {"v1": 1, "v2": 1})
        self.assertEqual(r["rodadas"]["v1"]["classificacao"]["acuracia"], 1)  # o erro em b ficou fora

    def test_resposta_invalida_conta_como_erro(self):
        r = comparar(NOTICIAS, [rodada("v1", a=REL), rodada("v2", a=None)], REFS)
        self.assertEqual(r["contra_a_base"]["v2"]["passou_a_errar"], 1)
        self.assertEqual(r["rodadas"]["v2"]["execucao"]["sem_classe_valida"], 1)

    def test_conta_erro_de_formato(self):
        v2 = Rodada("v2", [Analise("a", REL, erro_formato=True), Analise("b", REL, erro_formato=False),
                           Analise("c", NAO)])
        r = comparar(NOTICIAS, [rodada("v1", a=REL, b=REL, c=NAO), v2], REFS)
        self.assertEqual(r["rodadas"]["v1"]["execucao"]["erros_de_formato"], 0)
        self.assertEqual(r["rodadas"]["v2"]["execucao"]["erros_de_formato"], 1)

    def test_noticia_sem_texto_fica_fora_do_gabarito_da_comparacao(self):
        noticias = [Noticia("a", texto="texto"), Noticia("b", texto="", extraida=False)]
        refs = [Referencia("a", classificacao=REL), Referencia("b", classificacao=REL)]
        r = comparar(noticias, [rodada("v1", a=REL, b=INC), rodada("v2", a=REL, b=NAO)], refs)
        self.assertEqual([x["noticias"] for x in r["contra_a_base"].values()], [1] * len(r["contra_a_base"]))  # só a notícia a

    def test_tempo_ignora_noticia_sem_texto(self):
        noticias = [Noticia("a", texto="t"), Noticia("b", texto="t"), Noticia("s", extraida=False)]
        analises = [Analise("a", REL, tempo_inferencia_s=2.0), Analise("b", REL, tempo_inferencia_s=4.0),
                    Analise("s", INC, tempo_inferencia_s=0.0)]
        r = comparar(noticias, [Rodada("x", analises), Rodada("y", analises)])
        self.assertEqual(r["rodadas"]["x"]["execucao"]["tempo_mediano_s"], 3.0)

    def test_sem_referencias(self):
        r = comparar(NOTICIAS, [rodada("v1", a=REL), rodada("v2", a=NAO)])
        self.assertEqual((r["por_categoria"], r["contra_a_base"], len(r["diferencas"])), ({}, {}, 1))
        self.assertNotIn("F1 macro", resumo(r))

    def test_erros(self):
        with self.assertRaisesRegex(ErroDeFormato, "duas rodadas"):
            comparar(NOTICIAS, [rodada("v1", a=REL)])
        with self.assertRaisesRegex(ErroDeFormato, "em comum"):
            comparar(NOTICIAS, [rodada("v1", a=REL), rodada("v2", b=REL)])

    def test_melhor_so_e_marcado_quando_ha_diferenca(self):
        texto = resumo(comparar(NOTICIAS, [rodada("v1", a=REL, c=NAO), rodada("v2", a=NAO, c=NAO)], REFS))
        linha = next(x for x in texto.splitlines() if x.startswith("Classificação: acurácia"))
        self.assertEqual(linha.split()[-2:], ["100.0%*", "50.0%"])
        igual = resumo(comparar(NOTICIAS, [rodada("v1", a=REL), rodada("v2", a=REL)], REFS))
        self.assertNotIn("%*", igual)


class TestArquivos(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def analises(self, nome, prompt, **classes):
        caminho = self.pasta / nome
        caminho.write_text(json.dumps([
            {"id_noticia": i, "classificacao": k, "justificativa": f"{nome} {i}",
             "metadados": {"modelo": "m", "versao_prompt": prompt}} for i, k in classes.items()]))
        return caminho

    def test_nomes(self):
        a, b, d = (self.analises(n, p, a=REL) for n, p in (("1.json", "v1"), ("2.json", "v2"), ("3.json", "v2")))
        self.assertEqual([r.nome for r in montar_rodadas([a, b])], ["m / v1", "m / v2"])
        self.assertEqual([r.nome for r in montar_rodadas([b, d])], ["m / v2 [2]", "m / v2 [3]"])
        self.assertEqual([r.nome for r in montar_rodadas([b, d], ["x", "y"])], ["x", "y"])
        with self.assertRaises(ErroDeFormato):
            montar_rodadas([b, d], ["x"])

    def test_julgamento_vai_para_a_rodada_certa(self):
        rodadas = montar_rodadas([self.analises("1.json", "v1", a=REL), self.analises("2.json", "v2", a=REL)])
        _, linhas = fundamentacao.avaliar(NOTICIAS, rodadas[1].analises)
        linhas[0]["julgamento"] = "sustentada"
        salvar_avaliacao(self.pasta / "r", {}, fundamentacao=linhas)
        aplicar_julgamentos(rodadas, NOTICIAS, None, [self.pasta / "r/fundamentacao.csv"])
        self.assertEqual([len(r.julgamentos) for r in rodadas], [0, 1])
        r = comparar(NOTICIAS, rodadas)
        self.assertEqual([m["fundamentacao"]["justificativas"]["julgadas"] for m in r["rodadas"].values()], [0, 1])
        with self.assertRaisesRegex(ErroDeFormato, "nenhuma das rodadas"):
            aplicar_julgamentos(rodadas[:1], NOTICIAS, None, [self.pasta / "r/fundamentacao.csv"])

    def test_linha_de_comando(self):
        noticias = self.pasta / "n.json"
        noticias.write_text(json.dumps([{**dict.fromkeys(grupo1.MAPA.values()), "id": i, "titulo": i, "texto": "t"}
                                        for i in "ab"]))
        refs = self.pasta / "r.csv"
        refs.write_text(f"id_noticia,classificacao\na,{REL}\nb,{NAO}\n")
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--analises", str(self.analises("1.json", "v1", a=REL, b=REL)),
                  str(self.analises("2.json", "v2", a=REL, b=NAO)), "--referencias", str(refs),
                  "--noticias", str(noticias), "--saida", str(self.pasta / "s")])
        (pasta,) = (self.pasta / "s").iterdir()
        self.assertEqual({x.name for x in pasta.iterdir()}, {"comparacao.csv", "comparacao.json", "diferencas.csv"})
        with open(pasta / "diferencas.csv", encoding="utf-8-sig", newline="") as f:
            (linha,) = csv.DictReader(f, delimiter=";")
        self.assertEqual((linha["referencia"], linha["m / v1"], linha["m / v2"]), (NAO, REL, NAO))


if __name__ == "__main__":
    unittest.main()
