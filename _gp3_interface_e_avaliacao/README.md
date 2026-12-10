> **Ressalvas:** o código desta pasta usa, por enquanto, um **mock** (análise simulada, sem LLM) no lugar do módulo do Grupo 2, que ainda não existe. O formato da análise foi tirado dos prompts e do README do G2 e **ainda não foi confirmado com eles**: os nomes `id_noticia` e `metadados` e os subcampos dos metadados, a assinatura `analisar(noticia: dict) -> dict` e a categoria "outros", que depende do professor. Resultados do mock não medem nada do projeto; servem só para desenvolver e testar a interface e a avaliação.

# Grupo 3 - Interface e avaliação

Interface do protótipo, visualização dos resultados, comparação com as referências, métricas e análise de erros.

Segundo a proposta, as referências serão fornecidas pelo professor posteriormente; até lá, o grupo pode construir a infraestrutura e fazer testes funcionais. Métricas citadas: precisão, recall e F1 para a classificação, acurácia por campo para a extração, além da análise qualitativa das justificativas. Uma classificação correta não garante que a justificativa também esteja correta, então as duas devem ser avaliadas separadamente.

Entregas: interface do protótipo; métricas e relatório de avaliação.

## Mock da análise do LLM

Enquanto o módulo do Grupo 2 não fica pronto, o G3 usa um analisador simulado próprio (mock), que devolve análises no formato que o G2 definiu nos prompts. Assim a interface e a avaliação andam em paralelo.

### Como rodar

Na raiz do repositório (só biblioteca padrão, Python 3.10+):

```
python -m _gp3_interface_e_avaliacao.executar                       # mock sobre a amostra do G1
python -m _gp3_interface_e_avaliacao.executar --falhas realistas    # com erros simulados
python -m unittest discover -s _gp3_interface_e_avaliacao/testes -t .
```

As análises vão para `dados/gp3/analises/<analisador>_<data>.json` (fora do git), exatamente como o analisador devolveu. Uma rodada nunca sobrescreve outra.

### Como o código se protege de mudanças do G2

O formato do G2 ainda pode mudar (categoria "outros", campos novos, nomes). Por isso o código é dividido em camadas, e só uma delas conhece o formato:

| Arquivo | Papel | Quando mexer |
|---|---|---|
| `contrato.py` | Único lugar com os nomes dos campos, classes e categorias. `normalizar()` aceita pequenas variações (campo ausente, texto em vez de lista, maiúsculas) e registra os problemas em `_problemas`, em vez de quebrar. | Quando o G2 mudar o formato. |
| `analisador.py` | Ponto de troca: `obter_analisador("mock")` ou `obter_analisador("gp2", alvo="modulo:funcao")`. Aceita do G2 uma função, uma classe com `analisar`, JSON em texto ou objeto pydantic. Um erro numa notícia não para o lote. | Só se o G2 entregar algo muito diferente de "recebe notícia, devolve dict". |
| `mock/` | O analisador simulado. As regras de palavras-chave ficam em `mock/regras.py`, separadas da lógica. | Para ajustar o comportamento do mock. |
| `executar.py` | Linha de comando: lê notícias do G1, roda o analisador e salva. | — |

Interface e avaliação devem **sempre** ler as análises com `contrato.normalizar()` e usar as constantes de `contrato.py`, nunca nomes de campo escritos à mão.

**Alarme de mudança.** O teste `test_prompts_do_gp2_batem_com_o_contrato` lê o bloco "FORMATO DA RESPOSTA" de cada `_gp2_analise_llm/prompts/*/sistema.txt` e compara com o `contrato.py`. Se o G2 mudar o formato, o teste falha e mostra a diferença. Rodem os testes depois de cada `git merge` da `main`.

**Troca pelo módulo real.** Quando o G2 entregar o módulo, não é preciso mudar código do G3:

```
python -m _gp3_interface_e_avaliacao.executar --analisador gp2 --alvo <modulo>:<funcao>
# ou: GP3_ANALISADOR=<modulo>:<funcao> python -m _gp3_interface_e_avaliacao.executar
```

### O que o mock faz

- **Regras simples por palavras-chave**, inspiradas nos critérios v0.2 do G2: clima sem dano e violência no título viram `nao_relevante`; termos de uma categoria viram `potencialmente_relevante`; termos de saúde sem categoria viram `inconclusiva`. O mock **não** é um bom classificador e não deve ser avaliado como tal. Na amostra do G1, a distribuição é de 74 não relevantes, 13 relevantes e 8 inconclusivas, com erros óbvios. Isso é bom para testar a análise de erros.
- **Cópia literal:** evidências, doenças e locais são trechos exatos do texto, como o G2 pede ao LLM.
- **Determinístico:** a mesma notícia com a mesma `--semente` dá a mesma saída.
- **Notícia sem texto** (`status_extracao = "falha"`) vira `inconclusiva` com a incerteza "texto não extraído", como o G2 definiu.
- **Falhas injetáveis** (`--falhas realistas`: 10% de evidência inventada, 5% de erro de formato e 10% de classe trocada). Elas servem para conferir se a validação e as métricas do G3 detectam os problemas. As falhas injetadas ficam registradas em `metadados.falhas_injetadas`, campo que só existe no mock.

### Saída (uma por notícia)

`id_noticia`, os 9 campos do LLM na ordem do prompt do G2 (`evento`, `evidencias`, `doenca_agravo`, `localidade`, `data_evento`, `incertezas`, `categorias`, `justificativa`, `classificacao`) e `metadados` (`modelo`, `versao_prompt`, `data_hora`, `tempo_inferencia_s`, `erro_formato`).

### Pontos a confirmar com o G2

- Os nomes `id_noticia` e `metadados` e os subcampos dos metadados vêm do README do G2 (seção 3), mas ainda não existem em código.
- A assinatura da função: o G3 espera `analisar(noticia: dict) -> dict`.
- A categoria "outros", se o professor confirmar: basta acrescentar em `CATEGORIAS` e `ROTULOS_CATEGORIA`.
