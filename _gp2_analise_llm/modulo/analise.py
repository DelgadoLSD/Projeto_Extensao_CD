"""Análise de uma notícia com o LLM.

Ponto de entrada usado pelo G3:

    from _gp2_analise_llm.modulo.analise import analisar
    resultado = analisar(noticia)   # noticia no formato do G1

A saída segue o contrato combinado com o G3: `id_noticia`, os 9 campos do LLM
e `metadados`.
"""

import json
import time
from datetime import datetime, timedelta, timezone

import requests

from . import config, prompts
from .esquema import ESQUEMA_JSON, analise_vazia, validar

FUSO_BRASILIA = timezone(timedelta(hours=-3))


def analisar(noticia: dict, modelo: str | None = None, versao_prompt: str | None = None) -> dict:
    """Analisa uma notícia e devolve a análise no formato combinado.

    Erros de conexão com o Ollama são levantados (o lote para ou o G3 registra
    o erro). Respostas com formato inválido não levantam erro: voltam com
    `metadados.erro_formato = True` e os campos vazios.
    """
    modelo = modelo or config.MODELO_PADRAO
    versao_prompt = versao_prompt or config.PROMPT_PADRAO
    metadados = {
        "modelo": modelo,
        "versao_prompt": versao_prompt,
        "data_hora": datetime.now(FUSO_BRASILIA).isoformat(timespec="seconds"),
        "tempo_inferencia_s": 0.0,
        "erro_formato": False,
    }

    # Sem texto não há o que analisar: não gasta uma chamada do LLM.
    if noticia.get("status_extracao") == "falha" or not (noticia.get("texto") or "").strip():
        campos = analise_vazia()
        campos["incertezas"] = ["texto não extraído"]
        campos["justificativa"] = "O texto da notícia não pôde ser obtido."
        campos["classificacao"] = "inconclusiva"
        metadados["chamou_llm"] = False
        return _saida(noticia, campos, metadados)

    sistema, usuario = prompts.montar(versao_prompt, noticia)
    problemas: list[str] = []
    bruta = ""
    inicio = time.perf_counter()

    for tentativa in range(1, config.TENTATIVAS + 1):
        bruta, info = _chamar_ollama(modelo, sistema, usuario)
        try:
            resposta = json.loads(bruta)
        except json.JSONDecodeError as e:
            problemas = [f"JSON inválido: {e}"]
        else:
            problemas = validar(resposta)
        if not problemas:
            break

    metadados["tempo_inferencia_s"] = round(time.perf_counter() - inicio, 2)
    metadados["tentativas"] = tentativa
    metadados["tokens_entrada"] = info.get("prompt_eval_count")
    metadados["tokens_saida"] = info.get("eval_count")

    if problemas:
        metadados["erro_formato"] = True
        metadados["problemas"] = problemas
        metadados["resposta_bruta"] = bruta
        return _saida(noticia, analise_vazia(), metadados)

    return _saida(noticia, resposta, metadados)


def _chamar_ollama(modelo: str, sistema: str, usuario: str) -> tuple[str, dict]:
    """Faz uma chamada ao Ollama e devolve (texto da resposta, resposta completa)."""
    corpo = {
        "model": modelo,
        "messages": [
            {"role": "system", "content": sistema},
            {"role": "user", "content": usuario},
        ],
        "format": ESQUEMA_JSON,
        "think": False,  # desliga o "raciocínio" do Qwen3 antes da resposta
        "stream": False,
        "options": config.OPCOES_GERACAO,
    }
    # Erros 5xx do Ollama costumam ser passageiros (o processo do modelo caiu
    # ou ficou sem memória e é recarregado): espera e tenta de novo.
    for tentativa in range(1, config.TENTATIVAS_SERVIDOR + 1):
        try:
            r = requests.post(f"{config.OLLAMA_URL}/api/chat", json=corpo, timeout=config.TIMEOUT_S)
        except requests.ConnectionError as e:
            raise RuntimeError(
                f"Não foi possível conectar ao Ollama em {config.OLLAMA_URL}. Ele está aberto?"
            ) from e
        if r.status_code < 500 or tentativa == config.TENTATIVAS_SERVIDOR:
            break
        print(f"  Ollama respondeu {r.status_code} ({_erro_do_ollama(r)}); "
              f"nova tentativa em {config.ESPERA_SERVIDOR_S} s")
        time.sleep(config.ESPERA_SERVIDOR_S)
    if r.status_code == 404:
        raise RuntimeError(f"Modelo {modelo!r} não encontrado. Rode: ollama pull {modelo}")
    if r.status_code >= 400:
        raise RuntimeError(f"O Ollama respondeu {r.status_code}: {_erro_do_ollama(r)}")
    info = r.json()
    return info["message"]["content"], info


def _saida(noticia: dict, campos: dict, metadados: dict) -> dict:
    """Monta a saída final: id, campos do LLM na ordem do prompt e metadados."""
    return {"id_noticia": noticia.get("id"), **campos, "metadados": metadados}


def _erro_do_ollama(r) -> str:
    """Mensagem de erro que o Ollama manda no corpo da resposta."""
    try:
        return r.json().get("error") or r.text[:300]
    except ValueError:
        return r.text[:300] or "sem detalhes"
