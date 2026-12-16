"""Abre a interface do CRIS no navegador.

Na raiz do repositório:

    python -m _gp3_interface_e_avaliacao.interface
    python -m _gp3_interface_e_avaliacao.interface --referencias referencias.csv
    python -m _gp3_interface_e_avaliacao.interface --rede     # para abrir no celular
"""

from __future__ import annotations

import argparse
import socket
import webbrowser
from pathlib import Path

from ..analisador import obter_analisador
from ..integracao import ErroDeFormato
from .dados import RAIZ, Config, Dados
from .servidor import criar_servidor


def ip_na_rede() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # não envia nada; só descobre por qual placa sairia
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--noticias", type=Path, help="arquivo ou pasta do G1 (padrão: as amostras e tudo o que há em dados/)")
    p.add_argument("--referencias", type=Path, help="gabarito, para a tela de avaliação")
    p.add_argument("--analisador", choices=["mock", "gp2"], help="quem analisa os links colados")
    p.add_argument("--alvo", help="função do G2, no formato modulo:funcao")
    p.add_argument("--analises", type=Path, default=RAIZ / "dados" / "gp2" / "analises_diarias",
                   help="pasta das análises do G2 (padrão: dados/gp2/analises_diarias, uma por dia)")
    p.add_argument("--porta", type=int, default=8000)
    p.add_argument("--rede", action="store_true",
                   help="aceita outros aparelhos da mesma rede, como o celular (não pede senha)")
    p.add_argument("--sem-navegador", action="store_true")
    a = p.parse_args(argv)

    try:
        dados = Dados(Config(obter_analisador(a.analisador, alvo=a.alvo), a.noticias, a.referencias, analises=a.analises))
        servidor = criar_servidor(dados, "0.0.0.0" if a.rede else "127.0.0.1", a.porta)
    except (ErroDeFormato, ValueError, ImportError, OSError) as erro:
        p.exit(1, f"erro: {erro}\n")

    endereco = f"http://localhost:{a.porta}"
    print(f"Interface em {endereco}")
    if a.rede:
        print(f"No celular, na mesma rede: http://{ip_na_rede()}:{a.porta}")
    print("Para encerrar, Ctrl+C.", flush=True)
    if not a.sem_navegador:
        webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
