# Coleta agendada (com a análise do Grupo 2)

Roda a coleta do Grupo 1 de 4 em 4 horas pelo Agendador de Tarefas do Windows. Cada rodada executa os métodos RSS, API do WordPress e sitemap, um depois do outro, e, assim que a coleta termina, a **análise do Grupo 2** sobre as notícias coletadas no dia. Tudo o que as etapas mostrariam no terminal vai para um registro em `dados/logs/`. O fluxo completo está em [`docs/funcionamento_do_pipeline.md`](../../docs/funcionamento_do_pipeline.md).

O sitemap guarda até 2 dias de notícias. Na primeira coleta de cada site, só entram as das últimas 4 horas. Depois de muito tempo com o computador desligado, a rodada seguinte traz tudo o que saiu nesse intervalo (até umas 400 notícias) e demora mais.

## O que cada rodada faz

1. Cria uma trava em `dados/logs/`. Se outra rodada ainda estiver em andamento (por exemplo, uma rodada manual), esta desiste e anota isso no registro.
2. Roda cada método como um programa separado: se um quebrar, o outro roda normalmente.
3. Roda a análise do Grupo 2 (`python -m _gp2_analise_llm.modulo.pendentes`), também como programa separado, mesmo que algum método tenha falhado. Ela classifica as notícias coletadas no dia com o modelo de linguagem e grava em `dados/gp2/analises_diarias/AAAA-MM-DD.json`. Se o Ollama não estiver aberto, a análise fica para a rodada seguinte. Para rodar só a coleta, trocar `ANALISAR_DEPOIS_DA_COLETA` para `False` no início do `coleta_agendada.py`.
4. Grava o registro da rodada em `dados/logs/AAAA-MM-DD_HHMMSS.log` e apaga a trava.

O código de saída é o número de etapas que terminaram com erro, contando a análise (0 quando tudo deu certo). O Agendador mostra esse número em "Resultado da última execução". Um site que falha dentro de um método (ex.: fora do ar) aparece no registro como "coleta falhou", mas não muda o código de saída: o método continua nos outros sites.

## Preparação (uma vez)

No PowerShell, na raiz do repositório. É preciso o Python 3.10 ou mais novo, instalado no Windows.

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r _gp1_coleta\requirements.txt
.venv\Scripts\python.exe -m pip install -r _gp2_analise_llm\requirements.txt
```

A análise precisa do Ollama ([ollama.com](https://ollama.com)) instalado e aberto, com o modelo baixado:

```
ollama pull qwen3:4b
```

Depois, rode uma vez à mão para conferir que tudo funciona. Essa já é a primeira rodada da coleta:

```
.venv\Scripts\python.exe _gp1_coleta\agendamento\coleta_agendada.py
```

O resultado fica no registro mais recente em `dados\logs\`, as notícias em `dados\rss\`, `dados\api_wordpress\` e `dados\sitemap\`, e as análises em `dados\gp2\analises_diarias\`.

## Configurar o Agendador de Tarefas

A tarefa roda a coleta e, em seguida, a análise às 0h, 4h, 8h, 12h, 16h e 20h. Não é preciso editar nenhum arquivo: o caminho do projeto é descoberto pela pasta onde os comandos são rodados.

### Opção 1: pelo PowerShell

Abrir o PowerShell **na raiz do projeto** e colar:

```powershell
$repo = (Get-Location).Path
$acao = New-ScheduledTaskAction -Execute "$repo\.venv\Scripts\pythonw.exe" -Argument "`"$repo\_gp1_coleta\agendamento\coleta_agendada.py`""
$gatilhos = 0, 4, 8, 12, 16, 20 | ForEach-Object { New-ScheduledTaskTrigger -Daily -At "$($_):00" }
$opcoes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3 -Minutes 30)
Register-ScheduledTask -TaskName "Coleta e analise de noticias - CRIS" -Action $acao -Trigger $gatilhos -Settings $opcoes
```

São seis horários fixos, e não um só que se repete a cada 4 horas. Com um só, uma coleta perdida (computador dormindo) que roda atrasada passa a contar as 4 horas a partir dela, e o Windows continua informando a hora marcada: em 17/12/2026, ele dizia 16h e rodou às 15:48. Com os seis, a atrasada roda assim que o computador volta, e as seguintes ficam nas horas certas.

Uma tarefa criada antes, com um horário só, pode ser trocada sem apagar, com o PowerShell na raiz do projeto:

```powershell
$gatilhos = 0, 4, 8, 12, 16, 20 | ForEach-Object { $h = (Get-Date).Date.AddHours($_); if ($h -le (Get-Date)) { $h = $h.AddDays(1) }; New-ScheduledTaskTrigger -Daily -At $h }
Set-ScheduledTask -TaskName "Coleta e analise de noticias - CRIS" -Trigger $gatilhos
```

As horas que já passaram hoje começam amanhã: assim o Windows não as toma por perdidas e não roda uma coleta na hora.

A tarefa aparece na Biblioteca do Agendador com o nome "Coleta e analise de noticias - CRIS". Se a tarefa antiga, só de coleta, estiver registrada no mesmo computador, ela deve ser removida, senão a coleta roda duas vezes:

```powershell
Unregister-ScheduledTask -TaskName "Coleta de noticias - Grupo 1" -Confirm:$false
```

Para desligar o agendamento (os dados em `dados\` não são apagados):

```powershell
Unregister-ScheduledTask -TaskName "Coleta e analise de noticias - CRIS" -Confirm:$false
```

### Opção 2: pela tela do Agendador

Abrir o Agendador de Tarefas e clicar em "Criar Tarefa..." (e não em "Criar Tarefa Básica", que não tem todas as opções):

- **Geral:** nome "Coleta e analise de noticias - CRIS". Manter "Executar somente quando o usuário estiver conectado".
- **Disparadores:** seis disparadores "Diariamente", um para cada horário: 00:00, 04:00, 08:00, 12:00, 16:00 e 20:00. Não marcar "Repetir a tarefa a cada" (ver acima por quê).
- **Ações:** Novo, "Iniciar um programa".
  - Programa/script: `C:\caminho\do\Projeto_Extensao_CD\.venv\Scripts\pythonw.exe`
  - Adicionar argumentos: `"C:\caminho\do\Projeto_Extensao_CD\_gp1_coleta\agendamento\coleta_agendada.py"`, com as aspas
  - "Iniciar em" pode ficar vazio: o script descobre sozinho a pasta do repositório.
- **Condições:** desmarcar "Iniciar a tarefa somente se o computador estiver ligado na rede elétrica". Essa opção vem marcada e, num notebook, impede a coleta na bateria.
- **Configurações:**
  - marcar "Executar a tarefa o mais cedo possível após uma inicialização agendada ter sido perdida";
  - marcar "Interromper a tarefa se ela for executada por mais de: 3 horas e 30 minutos". A análise é a parte demorada (cerca de 25 segundos por notícia numa GPU como a GTX 1060), e o que ficar para trás é analisado na rodada seguinte;
  - em "Se a tarefa já estiver em execução, a seguinte regra se aplicará", escolher "Não iniciar uma nova instância".

### Por que `pythonw.exe`

É o mesmo Python, mas sem abrir uma janela de terminal. Com o `python.exe`, uma janela apareceria na tela a cada 4 horas, durante a coleta. Como tudo vai para o registro, a janela não faz falta.

## Acompanhar

- No Agendador de Tarefas, a coluna "Resultado da última execução" mostra `(0x0)` quando a rodada terminou sem erro. Qualquer outro valor indica quantas etapas falharam (métodos de coleta ou a análise): ver o registro da rodada.
- Os registros ficam em `dados\logs\`, um por rodada. Eles têm o resumo de cada site, com quantas notícias vieram, quantas eram novas e quantas falharam.
- Para rodar fora de hora, clicar com o botão direito na tarefa e em "Executar".
- Para pausar, clicar com o botão direito e em "Desabilitar". Para remover, em "Excluir".

## Cuidados

- **Só um computador roda a coleta.** A pasta `dados/` não vai para o git e cada computador tem o seu próprio registro de notícias já coletadas. Com a coleta agendada em dois computadores, as mesmas notícias seriam coletadas nos dois.
- **O computador precisa estar ligado e com o usuário conectado** nos horários da coleta. Se uma rodada for perdida (computador desligado ou dormindo), ela roda assim que o computador voltar. O WordPress recupera tudo o que foi publicado desde a última coleta; o RSS recupera o que ainda estiver no feed (no G1, cerca de 11 dias; em outros feeds, bem menos).
- **Uma rodada interrompida** (ex.: computador desligado no meio) não atrapalha a seguinte, que pode ser iniciada logo depois e analisa também o que tinha faltado.
- **O registro não é apagado sozinho.** São seis arquivos pequenos por dia; dá para apagar os antigos quando quiser.
