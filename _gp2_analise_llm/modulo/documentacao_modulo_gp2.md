# Módulo de análise de notícias do Grupo 2

O módulo do G2 recebe uma notícia preparada pelo G1, consulta um modelo de linguagem pelo Ollama e devolve uma análise estruturada para a interface e a avaliação do G3. Prompts e critérios ficam versionados, respectivamente,  em `_gp2_analise_llm/prompts/` e `_gp2_analise_llm/criterios/`.

## Entrada e saída

A principal função é `analisar(noticia, modelo=None, versao_prompt=None)`, em `modulo/analise.py`. A entrada é um dicionário no formato do G1, com `id`, `titulo`, `texto`, `fonte`, `data_publicacao` e `status_extracao`. O módulo usa os campos da notícia para montar o prompt. O `id` acompanha a resposta para permitir a associação com a notícia original.

A saída contém os campos: `id_noticia`, `evento`, `evidencias`, `doenca_agravo`, `localidade`, `data_evento`, `incertezas`, `categorias`, `justificativa`, `classificacao` e `metadados`. As classes permitidas são: `potencialmente_relevante`, `nao_relevante` e `inconclusiva`. O arquivo `modulo/esquema.py` define os campos, os tipos e os valores aceitos. Esse formato é o ponto de integração com o que é esperado pelo G3.

Quando a extração falha ou a notícia não tem texto, a função retorna `inconclusiva` com a incerteza `texto não extraído`. Nesse caso, o modelo não é chamado. Para notícias com texto, o módulo solicita uma resposta JSON no formato definido pelo esquema, valida o resultado e registra em `metadados` o modelo, a versão do prompt, o horário, o tempo de inferência e eventuais problemas de formato.

## Configuração e execução

Os padrões atuais em `modulo/config.py` são `qwen3:4b` e `v3_exemplos`, combinação escolhida na comparação do conjunto de desenvolvimento. O endereço padrão do Ollama é `http://localhost:11434`. As variáveis `GP2_MODELO`, `GP2_PROMPT` e `OLLAMA_URL` permitem alterar esses valores sem editar o código. A **temperatura** controla quanto o modelo pode variar ao escolher as palavras da resposta. Com temperatura **zero**, ele tende a escolher as opções mais prováveis, o que ajuda a obter classificações mais consistentes. A **semente fixa** ajuda a repetir uma execução nas mesmas condições. A janela de contexto de 12.288 tokens define a quantidade máxima de texto que o modelo pode considerar de uma vez.

Na raiz do repositório, após instalar as dependências de `_gp2_analise_llm/requirements.txt` e disponibilizar o modelo no Ollama, o processamento de um arquivo JSON de notícias usa:

```text
python -m _gp2_analise_llm.modulo.lote --entrada caminho/para/noticias.json
```

Para informar outra combinação, o lote aceita `--modelo` e `--prompt`. Ele grava uma análise por notícia em `_gp2_analise_llm/experimentos/<modelo>_<prompt>/<nome-da-entrada>.json`. Os resultados existentes são reutilizados quando a mesma entrada e a mesma combinação são processadas novamente. O arquivo é salvo após cada notícia, o que permite continuar um lote interrompido.

A planilha de desenvolvimento também pode ser preparada para uso pelo módulo e pelo avaliador do G3:

```text
python -m _gp2_analise_llm.modulo.preparar_dev
```

Esse comando lê `_gp2_analise_llm/dados/conjunto_desenvolvimento_gp2.xlsx` e grava `dados/gp2/dev_noticias.json` e `dados/gp2/dev_gabarito.csv`. Os resultados das rodadas já realizadas estão em `_gp2_analise_llm/experimentos/`.

## Alcance do módulo

A resposta estruturada permite rastrear o modelo, o prompt e a notícia analisada. A classificação representa uma triagem para apoiar a vigilância baseada em eventos. As evidências e a justificativa mostram por que o modelo escolheu a classe, mas precisam ser interpretadas no contexto da notícia. O desempenho observado no conjunto de 45 notícias está documentado na comparação dos experimentos.
