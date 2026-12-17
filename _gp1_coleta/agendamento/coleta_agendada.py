"""Rodada de coleta do Grupo 1, feita para o Agendador de Tarefas do Windows.

Roda os métodos RSS e API do WordPress, um depois do outro, e, assim que a coleta termina,
a análise do Grupo 2 sobre as notícias coletadas no dia. Grava tudo o que eles mostram
num registro em dados/logs/AAAA-MM-DD_HHMMSS.log. Ver README.md desta pasta e
docs/funcionamento_do_pipeline.md.

Uso, de qualquer pasta, com o Python do ambiente virtual do projeto:
    .venv\\Scripts\\python.exe _gp1_coleta\\agendamento\\coleta_agendada.py
    .venv\\Scripts\\python.exe _gp1_coleta\\agendamento\\coleta_agendada.py --limite 2   (teste rápido)
Argumentos extras, como --limite, são repassados aos métodos de coleta (não à análise).

Este arquivo é rodado direto, e não com "python -m", para o Agendador não precisar saber em que
pasta começar: ele mesmo descobre a raiz do repositório e roda cada método a partir dela.
"""

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo  # no Windows, precisa do pacote tzdata (está no requirements.txt)

# Métodos coletados, na ordem. O sitemap entra quando a Mari e o Fernando confirmarem.
METODOS = ["rss", "wordpress"]

# Depois da coleta, a análise do Grupo 2 (_gp2_analise_llm/modulo/pendentes.py) classifica as
# notícias coletadas no dia e grava em dados/gp2/analises_diarias/AAAA-MM-DD.json.
# Precisa do Ollama aberto com o modelo. Para rodar só a coleta, trocar por False.
ANALISAR_DEPOIS_DA_COLETA = True
MODULO_ANALISE = "_gp2_analise_llm.modulo.pendentes"

FUSO_BRASILIA = ZoneInfo("America/Sao_Paulo")
RAIZ_REPO = Path(__file__).resolve().parents[2]

# Pasta dos dados: a mesma que o comum/armazenamento.py usa (GP1_DADOS, se definida, ou dados/).
PASTA_DADOS = Path(os.environ.get("GP1_DADOS", RAIZ_REPO / "dados"))
PASTA_LOGS = PASTA_DADOS / "logs"

# Arquivo que fica aberto enquanto uma rodada está em andamento, para duas rodadas não rodarem ao
# mesmo tempo (ex.: uma manual e uma do Agendador). O Windows não deixa apagar um arquivo em uso:
# se der para apagar a trava, ela sobrou de uma rodada interrompida (ex.: computador desligado).
TRAVA = PASTA_LOGS / "rodada_em_andamento.trava"


def agora():
    return datetime.now(FUSO_BRASILIA)


def escrever(registro, mensagem):
    """Escreve uma linha no registro, com data e hora."""
    registro.write(agora().strftime("%d/%m/%Y %H:%M:%S") + " " + mensagem + "\n")
    registro.flush()  # antes de um método escrever no mesmo arquivo


def pegar_trava():
    """Abre a trava, que precisa ficar aberta até o fim. Devolve None se outra rodada estiver em andamento."""
    try:
        TRAVA.unlink(missing_ok=True)  # dá erro se outra rodada estiver com ela aberta
        return open(TRAVA, "x+")  # "x": dá erro se outra rodada a criou neste mesmo instante
    except OSError:
        return None


def rodar_metodo(metodo, argumentos, registro, trava):
    """Roda um método de coleta como programa separado e devolve o código de saída."""
    return rodar_modulo("_gp1_coleta." + metodo + ".coletar", argumentos, registro, trava)


def rodar_modulo(modulo, argumentos, registro, trava):
    """Roda um módulo como um programa separado e devolve o código de saída (0 = sem erro).

    Como cada etapa é um programa separado, se uma quebrar, as outras rodam normalmente.
    Tudo o que ela mostraria no terminal vai para o registro. Ela também fica com a trava aberta
    (no lugar do teclado, que não usa): se este programa for fechado e ela continuar, a trava vale.
    """
    comando = [sys.executable, "-m", modulo] + argumentos

    ambiente = dict(os.environ)
    ambiente["PYTHONIOENCODING"] = "utf-8"  # acentos no registro
    ambiente["PYTHONUNBUFFERED"] = "1"  # mensagens gravadas na ordem em que acontecem
    # A análise lê também o que sobrou de ontem, se uma rodada foi interrompida antes da meia-noite.
    ambiente.setdefault("GP2_DIAS_PARA_TRAS", "1")

    opcoes = 0
    if os.name == "nt":
        opcoes = subprocess.CREATE_NO_WINDOW  # no Windows, sem abrir janela de terminal

    resultado = subprocess.run(comando, cwd=RAIZ_REPO, env=ambiente, stdin=trava, stdout=registro,
                               stderr=subprocess.STDOUT, creationflags=opcoes)
    return resultado.returncode


def main():
    argumentos = sys.argv[1:]
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    caminho_registro = PASTA_LOGS / (agora().strftime("%Y-%m-%d_%H%M%S") + ".log")

    with open(caminho_registro, "a", encoding="utf-8") as registro:
        trava = pegar_trava()
        if trava is None:
            escrever(registro, "outra rodada ainda está em andamento; esta não foi feita")
            return 0

        falhas = 0
        try:
            for metodo in METODOS:
                escrever(registro, "===== " + metodo + ": início")
                codigo = rodar_metodo(metodo, argumentos, registro, trava)
                escrever(registro, "===== " + metodo + ": fim (código de saída " + str(codigo) + ")")
                if codigo != 0:
                    falhas += 1

            # Análise do G2: roda mesmo que algum método tenha falhado, sobre o que foi coletado.
            if ANALISAR_DEPOIS_DA_COLETA:
                escrever(registro, "===== análise (G2): início")
                codigo = rodar_modulo(MODULO_ANALISE, [], registro, trava)
                escrever(registro, "===== análise (G2): fim (código de saída " + str(codigo) + ")")
                if codigo != 0:
                    falhas += 1
            escrever(registro, "===== rodada terminada: " + str(falhas) + " etapa(s) com erro")
        finally:
            trava.close()  # libera a trava mesmo se algo der errado no meio
            TRAVA.unlink(missing_ok=True)

    # O código de saída aparece no Agendador como "Resultado da última execução" (0 = tudo certo;
    # senão, o número de etapas com erro, contando a análise).
    return falhas


if __name__ == "__main__":
    sys.exit(main())
