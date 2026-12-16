"""Analisa um arquivo de notícias do G1 inteiro.

Uso (na raiz do repositório):

    python -m _gp2_analise_llm.modulo.lote --entrada <arquivo.json>
    python -m _gp2_analise_llm.modulo.lote --entrada <arquivo.json> --modelo qwen3:8b --prompt v1_simples
    python -m _gp2_analise_llm.modulo.lote --entrada <arquivo.json> --indices 20,49,53,74

As respostas do LLM são exportadas para

    _gp2_analise_llm/experimentos/<modelo>_<prompt>/<nome do arquivo de entrada>.json

(ex.: experimentos/qwen3-4b_v2_criterios/dev_noticias.json; o ":" do nome do
modelo vira "-", porque o Windows não aceita ":" em nomes de pasta).

O arquivo é regravado a cada notícia analisada. Rodar de novo com o mesmo
modelo, prompt e entrada pula as notícias que já estão nele, então dá para
interromper e continuar depois. Para refazer do zero, apagar o arquivo.
"""

import argparse
import json
import os
import time
from collections import Counter
from pathlib import Path

from . import config
from .analise import analisar

PASTA_EXPERIMENTOS = config.RAIZ_GP2 / "experimentos"


def pasta_da_rodada(modelo: str, prompt: str) -> Path:
    nome_modelo = modelo.replace(":", "-").replace("/", "-")
    return PASTA_EXPERIMENTOS / f"{nome_modelo}_{prompt}"


def carregar(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def gravar(caminho: Path, respostas: list[dict]) -> None:
    """Grava num arquivo temporário e troca no fim: uma interrupção no meio da
    gravação não corrompe o arquivo que já existia."""
    temporario = caminho.with_suffix(".json.tmp")
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(respostas, f, ensure_ascii=False, indent=2)
    for _ in range(10):
        try:
            os.replace(temporario, caminho)
            return
        except PermissionError:  # no Windows, acontece se outro programa (ex.: a interface) estiver lendo
            time.sleep(0.5)
    os.replace(temporario, caminho)


def analisar_pendentes_de(noticias: list[dict], saida: Path, modelo: str, prompt: str,
                          limite: int | None = None) -> tuple[list[dict], Counter]:
    """Analisa as notícias que ainda não estão em `saida` e as acrescenta ao arquivo.

    O arquivo é regravado a cada notícia, então uma interrupção não perde o que já foi feito
    e a próxima execução continua de onde parou. Usada pelo lote e pelo pipeline.
    """
    saida.parent.mkdir(parents=True, exist_ok=True)
    respostas = carregar(saida)
    feitas = {r["id_noticia"] for r in respostas}
    pendentes = [n for n in noticias if n.get("id") not in feitas]
    ja_feitas = len(noticias) - len(pendentes)
    if limite:
        pendentes = pendentes[:limite]
    print(f"{len(noticias)} notícias; {ja_feitas} já analisadas; "
          f"{len(pendentes)} a analisar agora com {modelo} / {prompt}")

    contagem = Counter()
    for i, noticia in enumerate(pendentes, 1):
        r = analisar(noticia, modelo=modelo, versao_prompt=prompt)
        respostas.append(r)
        gravar(saida, respostas)
        meta = r["metadados"]
        rotulo = "ERRO_FORMATO" if meta["erro_formato"] else r["classificacao"]
        contagem[rotulo] += 1
        print(f"[{i}/{len(pendentes)}] {meta['tempo_inferencia_s']:>6.1f}s  {rotulo:<24} "
              f"{(noticia.get('titulo') or '')[:70]}")
    return respostas, contagem


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--entrada", required=True, help="JSON do G1 (lista de notícias)")
    p.add_argument("--modelo", default=config.MODELO_PADRAO)
    p.add_argument("--prompt", default=config.PROMPT_PADRAO, help="pasta em prompts/, ex.: v2_criterios")
    p.add_argument("--indices", help="posições na lista a analisar, separadas por vírgula (ex.: 0,5,12)")
    p.add_argument("--limite", type=int, help="analisar no máximo N notícias novas")
    args = p.parse_args()

    with open(args.entrada, encoding="utf-8") as f:
        noticias = json.load(f)
    if args.indices:
        noticias = [noticias[int(i)] for i in args.indices.split(",")]

    saida = pasta_da_rodada(args.modelo, args.prompt) / Path(args.entrada).name
    respostas, contagem = analisar_pendentes_de(noticias, saida, args.modelo, args.prompt, args.limite)

    print("\nResumo desta execução:", dict(contagem))
    _resumo_de_tempo(respostas)
    print("Arquivo:", saida)


def _resumo_de_tempo(respostas: list[dict]) -> None:
    """Tempo de inferência de todas as análises do arquivo (inclusive as de execuções anteriores)."""
    tempos = sorted(r["metadados"]["tempo_inferencia_s"] for r in respostas
                    if r["metadados"].get("chamou_llm", True))
    if not tempos:
        return
    mediana = tempos[len(tempos) // 2] if len(tempos) % 2 else (tempos[len(tempos) // 2 - 1] + tempos[len(tempos) // 2]) / 2
    print(f"Tempo de inferência ({len(tempos)} análises com LLM): total {sum(tempos) / 60:.1f} min; "
          f"mediana {mediana:.1f} s; mínimo {tempos[0]:.1f} s; máximo {tempos[-1]:.1f} s")


if __name__ == "__main__":
    main()
