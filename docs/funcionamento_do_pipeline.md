# Funcionamento do pipeline

O pipeline coleta notícias e as classifica automaticamente, de 4 em 4 horas: o Grupo 1 coleta as notícias dos sites, o Grupo 2 analisa cada uma com o modelo de linguagem (`qwen3:4b`, prompt `v3_exemplos`) e o Grupo 3 mostra o resultado na interface.

```
Agendador de Tarefas do Windows (0h, 4h, 8h, 12h, 16h e 20h)
        │
        ▼
_gp1_coleta/agendamento/coleta_agendada.py
  ├── 1. Coleta (G1)    RSS, API do WordPress e sitemap
  │                     → dados/<método>/<fonte>/AAAA-MM-DD_HHMMSS.json
  │
  └── 2. Análise (G2)   assim que a coleta termina: _gp2_analise_llm/modulo/pendentes.py
                        → dados/gp2/analises_diarias/AAAA-MM-DD.json
        │
        ▼
Interface do G3: mostra as notícias e as análises juntas
```

## Como ligar a execução automática

Não é preciso editar nenhum arquivo do projeto nem trocar caminhos. No computador que vai rodar o pipeline:

1. **Instalar o Python** (3.10 ou mais novo) e, no PowerShell, na pasta do projeto, criar o ambiente virtual com as dependências dos dois grupos:
   ```
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r _gp1_coleta\requirements.txt
   .venv\Scripts\python.exe -m pip install -r _gp2_analise_llm\requirements.txt
   ```
2. **Instalar o Ollama** ([ollama.com](https://ollama.com)) e baixar o modelo:
   ```
   ollama pull qwen3:4b
   ```
3. **Testar uma rodada à mão** (opcional, mas recomendado). Essa já é a primeira coleta e análise:
   ```
   .venv\Scripts\python.exe _gp1_coleta\agendamento\coleta_agendada.py
   ```
   O resultado aparece no registro mais recente em `dados\logs\`.
4. **Agendar:** abrir o PowerShell na pasta do projeto e colar os comandos da seção "Configurar o Agendador de Tarefas" de [`_gp1_coleta/agendamento/README.md`](../_gp1_coleta/agendamento/README.md). O caminho do projeto é descoberto pela pasta onde os comandos são rodados.

Pronto: a tarefa **"Coleta e analise de noticias - CRIS"** passa a rodar às 0h, 4h, 8h, 12h, 16h e 20h.

## Como acompanhar e desligar

- **Resultado das rodadas:** no Agendador de Tarefas, a coluna "Resultado da última execução" mostra `(0x0)` quando tudo deu certo. Outro valor é o número de etapas com erro: ver o registro da rodada em `dados\logs\`.
- **Rodar fora de hora:** botão direito na tarefa, no Agendador, e "Executar".
- **Desligar:** no Agendador, botão direito na tarefa e "Desabilitar" (pausa) ou "Excluir". Os dados já coletados e analisados não são apagados.
- **Rodar só a análise**, sem coletar: `.venv\Scripts\python.exe -m _gp2_analise_llm.modulo.pendentes`.

## Onde ficam os resultados

Tudo fica na pasta `dados/` do projeto, que não vai para o git.

| Pasta ou arquivo | Conteúdo |
|---|---|
| `dados/<método>/<fonte>/AAAA-MM-DD_HHMMSS.json` | notícias de uma rodada de coleta, um arquivo por fonte (G1) |
| `dados/gp2/analises_diarias/AAAA-MM-DD.json` | **classificações do modelo**, um arquivo por dia, com todas as fontes (G2) |
| `dados/logs/AAAA-MM-DD_HHMMSS.log` | registro de cada rodada: coleta e análise |

## Detalhes técnicos

### Arquivos envolvidos

| Arquivo | Papel |
|---|---|
| `_gp1_coleta/agendamento/coleta_agendada.py` | a rodada: coleta e, em seguida, análise. É o arquivo que o Agendador executa |
| `_gp1_coleta/agendamento/README.md` | preparação e comandos para registrar a tarefa no Agendador |
| `_gp2_analise_llm/modulo/pendentes.py` | a etapa de análise |
| `_gp2_analise_llm/modulo/config.py` | modelo, prompt, pastas e `DIAS_PARA_TRAS` |

### 1. Coleta (Grupo 1)

A cada rodada, a coleta busca as notícias novas das fontes configuradas (hoje, 3 por RSS e 3 pela API do WordPress) e grava um arquivo por fonte que trouxe notícia nova. As notícias já coletadas ficam registradas em `vistos_<fonte>.json` e não voltam nas rodadas seguintes. Essa separação por fonte é só da coleta: a análise junta todas as fontes num arquivo por dia, e a interface do G3 filtra por fonte usando o campo `fonte` de cada notícia. Detalhes em [`_gp1_coleta/agendamento/README.md`](../_gp1_coleta/agendamento/README.md).

### 2. Análise (Grupo 2)

Quando a coleta termina, a mesma rodada roda a análise, mesmo que algum método de coleta tenha falhado. Ela:

1. confere se o Ollama está aberto. Se não estiver, anota no registro e deixa a análise para a próxima rodada;
2. lê todos os arquivos de coleta do dia, de todas as fontes, sem repetir notícia;
3. classifica as notícias que ainda não estão no arquivo do dia;
4. acrescenta cada análise ao arquivo do dia assim que ela termina.

O arquivo do dia (`dados/gp2/analises_diarias/2026-12-16.json`, por exemplo) vai acumulando ao longo das seis rodadas. O dia é o da coleta, tirado do nome do arquivo do G1. Como o arquivo é salvo a cada notícia, uma rodada interrompida não perde o que já foi feito, e a seguinte continua de onde parou. Cada análise traz a classe, a categoria, as evidências, a justificativa e os metadados (modelo, prompt e tempo). O formato está em [`_gp2_analise_llm/modulo/documentacao_modulo_gp2.md`](../_gp2_analise_llm/modulo/documentacao_modulo_gp2.md).

Por padrão, a análise cobre só as coletas do dia. Para recuperar dias que ficaram com notícias sem análise (por exemplo, com o computador desligado), aumentar `DIAS_PARA_TRAS` em `_gp2_analise_llm/modulo/config.py`. Com `1`, a rodada também completa o dia anterior; é o que a rodada agendada usa, para o caso de o computador ser desligado antes do fim. Para rodar só a coleta, sem análise, trocar `ANALISAR_DEPOIS_DA_COLETA` para `False` no início do `coleta_agendada.py`.

`_gp2_analise_llm/experimentos/` não faz parte do pipeline: guarda só os testes usados para escolher o modelo e o prompt.

### 3. Interface (Grupo 3)

A interface lê as análises de `dados/gp2/analises_diarias/` e mostra cada dia como uma rodada. Ela liga notícia e análise pelo identificador (`id` da notícia e `id_noticia` da análise) e lê as notícias coletadas pelo G1 sozinha. As coletas e análises novas aparecem ao recarregar a página.

```
python -m _gp3_interface_e_avaliacao.interface
```

Para ver outra pasta de análises, a opção `--analises`. Por exemplo, as análises feitas durante os experimentos sobre as amostras do G1, que ficam em `dados/gp3/analises/`:

```
python -m _gp3_interface_e_avaliacao.interface --analises dados/gp3/analises
```

Detalhes em [`_gp3_interface_e_avaliacao/README.md`](../_gp3_interface_e_avaliacao/README.md).

## Cuidados

- **Coleta e análise rodam no mesmo computador.** A pasta `dados/` não vai para o git, e a análise precisa do Ollama com o modelo. O computador precisa estar ligado e com o usuário conectado nos horários das rodadas.
- **O Ollama precisa estar aberto.** Se não estiver, a coleta roda normalmente e as notícias são analisadas numa rodada seguinte.
- **Tempo de análise.** São cerca de 25 segundos por notícia numa GPU como a GTX 1060. Sem GPU, fica bem mais lento. A tarefa interrompe uma rodada que passe de 3h30, e o que sobrar é analisado na rodada seguinte.
- **Duas rodadas não se sobrepõem.** Uma trava em `dados\logs\rodada_em_andamento.trava` impede isso. Se uma rodada for interrompida, a seguinte pode começar logo depois e continua de onde ela parou.
- **Nada é apagado sozinho.** Dá para apagar os registros antigos de `dados\logs\` quando quiser; as coletas deles só deixam de aparecer na tela Coletas. As notícias, as análises e as revisões precisam ficar: sem elas, as notícias somem da interface, e as respostas de quem revisou perdem o uso para avaliar ou treinar o modelo.
