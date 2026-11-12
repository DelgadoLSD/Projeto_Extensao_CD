"""Junta tudo: lê o sitemap, extrai o texto das notícias novas e salva um JSON.

Uso (dentro da pasta sitemap/):
    python coletar.py
    python coletar.py https://www.otempo.com.br/sitemap-api/otempo/sitemap_news.xml "O Tempo"
"""

import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from extracao import extrair
from sitemap import FUSO_PADRAO, ler_sitemap

DADOS = Path(__file__).resolve().parents[2] / "dados" / "sitemap"

SITEMAP_PADRAO = "https://www.em.com.br/sitemap-news.xml"
FONTE_PADRAO = "Estado de Minas"
MARGEM = timedelta(hours=1)


def gerar_id(link):
    return hashlib.sha1(link.encode("utf-8")).hexdigest()


def slug(nome):
    return nome.lower().replace(" ", "_")


def carregar_vistos(arquivo):
    """ids já coletados em rodadas anteriores (evita coletar a mesma notícia duas vezes)."""
    if arquivo.exists():
        return set(json.loads(arquivo.read_text(encoding="utf-8")))
    return set()


def main(sitemap_url=SITEMAP_PADRAO, fonte=FONTE_PADRAO):
    DADOS.mkdir(parents=True, exist_ok=True)
    arquivo_vistos = DADOS / f"vistos_{slug(fonte)}.json"
    vistos = carregar_vistos(arquivo_vistos)
    agora = datetime.now(FUSO_PADRAO)

    # 1. Descobrir os links (o sitemap guarda ~2 dias; o filtro por id evita repetidas).
    #    TODO: usar `desde` = data da última coleta - MARGEM, quando houver coleta anterior.
    noticias = ler_sitemap(sitemap_url)
    novas = [n for n in noticias if gerar_id(n["link"]) not in vistos]
    print(f"{fonte}: {len(noticias)} no sitemap, {len(novas)} novas")

    # 2. Extrair o texto de cada nova e montar o formato combinado.
    saida = []
    for i, n in enumerate(novas, 1):
        r = extrair(n["link"])
        saida.append(
            {
                "id": gerar_id(n["link"]),
                "link": n["link"],
                "fonte": fonte,
                "metodo_coleta": "sitemap",
                "secao": n["secao"],
                "titulo": n["titulo"],
                "texto": r["texto"],
                "data_publicacao": n["data_publicacao"].isoformat() if n["data_publicacao"] else None,
                "data_coleta": agora.isoformat(),
                "status_extracao": r["status_extracao"],
                "erro": r["erro"],
            }
        )
        print(f"  [{i}/{len(novas)}] {r['status_extracao']:8} {n['link']}")

    # 3. Salvar o resultado desta rodada e atualizar os ids já vistos.
    arquivo = DADOS / f"{slug(fonte)}_{agora:%Y%m%d_%H%M}.json"
    arquivo.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    arquivo_vistos.write_text(json.dumps(sorted(vistos | {s["id"] for s in saida})), encoding="utf-8")

    # 4. Resumo da rodada (anotem estes números para o README da etapa).
    por_status = {}
    for s in saida:
        por_status[s["status_extracao"]] = por_status.get(s["status_extracao"], 0) + 1
    print(f"\nResumo: {len(noticias)} no sitemap | {len(novas)} novas | status: {por_status}")
    print("Salvo em:", arquivo)


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2:
        main(args[0], args[1])
    else:
        main()
