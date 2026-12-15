# Coleta agendada

Roda a coleta do Grupo 1 de 4 em 4 horas pelo Agendador de Tarefas do Windows. Cada rodada executa os métodos RSS e API do WordPress, um depois do outro, e grava tudo o que eles mostrariam no terminal num registro em `dados/logs/`.

O sitemap fica de fora por enquanto. Para incluí-lo, basta acrescentar `"sitemap"` na lista `METODOS`, no início do `coleta_agendada.py`.

## O que cada rodada faz

1. Cria uma trava em `dados/logs/`. Se outra rodada ainda estiver em andamento (por exemplo, uma rodada manual), esta desiste e anota isso no registro.
2. Roda cada método como um programa separado: se um quebrar, o outro roda normalmente.
3. Grava o registro da rodada em `dados/logs/AAAA-MM-DD_HHMMSS.log` e apaga a trava.

O código de saída é o número de métodos que terminaram com erro (0 quando tudo deu certo). O Agendador mostra esse número em "Resultado da última execução". Um site que falha dentro de um método (ex.: fora do ar) aparece no registro como "coleta falhou", mas não muda o código de saída: o método continua nos outros sites.

## Preparação (uma vez)

No PowerShell, na raiz do repositório. É preciso o Python 3.10 ou mais novo, instalado no Windows.

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r _gp1_coleta\requirements.txt
```

Depois, rode uma vez à mão para conferir que tudo funciona. Essa já é a primeira rodada da coleta:

```
.venv\Scripts\python.exe _gp1_coleta\agendamento\coleta_agendada.py
```

O resultado fica no registro mais recente em `dados\logs\`, e as notícias em `dados\rss\` e `dados\api_wordpress\`.

## Configurar o Agendador de Tarefas

### Opção 1: pelo PowerShell

Trocar o caminho na primeira linha pelo caminho do repositório e colar tudo no PowerShell:

```powershell
$repo = "C:\caminho\do\Projeto_Extensao_CD"
$acao = New-ScheduledTaskAction -Execute "$repo\.venv\Scripts\pythonw.exe" -Argument "`"$repo\_gp1_coleta\agendamento\coleta_agendada.py`""
$gatilho = New-ScheduledTaskTrigger -Daily -At "00:00"
$gatilho.Repetition = (New-ScheduledTaskTrigger -Once -At "00:00" -RepetitionInterval (New-TimeSpan -Hours 4) -RepetitionDuration (New-TimeSpan -Days 1)).Repetition
$opcoes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "Coleta de noticias - Grupo 1" -Action $acao -Trigger $gatilho -Settings $opcoes
```

A tarefa roda às 0h, 4h, 8h, 12h, 16h e 20h. Ela aparece no Agendador de Tarefas, na Biblioteca do Agendador, com o nome "Coleta de noticias - Grupo 1".

### Opção 2: pela tela do Agendador

Abrir o Agendador de Tarefas e clicar em "Criar Tarefa..." (e não em "Criar Tarefa Básica", que não tem todas as opções):

- **Geral:** nome "Coleta de noticias - Grupo 1". Manter "Executar somente quando o usuário estiver conectado".
- **Disparadores:** Novo, "Diariamente", início às 00:00:00. Em "Configurações avançadas", marcar "Repetir a tarefa a cada: 4 horas" e "por: 1 dia".
- **Ações:** Novo, "Iniciar um programa".
  - Programa/script: `C:\caminho\do\Projeto_Extensao_CD\.venv\Scripts\pythonw.exe`
  - Adicionar argumentos: `"C:\caminho\do\Projeto_Extensao_CD\_gp1_coleta\agendamento\coleta_agendada.py"`, com as aspas
  - "Iniciar em" pode ficar vazio: o script descobre sozinho a pasta do repositório.
- **Condições:** desmarcar "Iniciar a tarefa somente se o computador estiver ligado na rede elétrica". Essa opção vem marcada e, num notebook, impede a coleta na bateria.
- **Configurações:**
  - marcar "Executar a tarefa o mais cedo possível após uma inicialização agendada ter sido perdida";
  - marcar "Interromper a tarefa se ela for executada por mais de: 2 horas";
  - em "Se a tarefa já estiver em execução, a seguinte regra se aplicará", escolher "Não iniciar uma nova instância".

### Por que `pythonw.exe`

É o mesmo Python, mas sem abrir uma janela de terminal. Com o `python.exe`, uma janela apareceria na tela a cada 4 horas, durante a coleta. Como tudo vai para o registro, a janela não faz falta.

## Acompanhar

- No Agendador de Tarefas, a coluna "Resultado da última execução" mostra `(0x0)` quando a rodada terminou sem erro. Qualquer outro valor indica quantos métodos falharam: ver o registro da rodada.
- Os registros ficam em `dados\logs\`, um por rodada. Eles têm o resumo de cada site, com quantas notícias vieram, quantas eram novas e quantas falharam.
- Para rodar fora de hora, clicar com o botão direito na tarefa e em "Executar".
- Para pausar, clicar com o botão direito e em "Desabilitar". Para remover, em "Excluir".

## Cuidados

- **Só um computador roda a coleta.** A pasta `dados/` não vai para o git e cada computador tem o seu próprio registro de notícias já coletadas. Com a coleta agendada em dois computadores, as mesmas notícias seriam coletadas nos dois.
- **O computador precisa estar ligado e com o usuário conectado** nos horários da coleta. Se uma rodada for perdida (computador desligado ou dormindo), ela roda assim que o computador voltar. O WordPress recupera tudo o que foi publicado desde a última coleta; o RSS recupera o que ainda estiver no feed (no G1, cerca de 11 dias; em outros feeds, bem menos).
- **Uma rodada interrompida** (ex.: computador desligado no meio) deixa a trava em `dados\logs\`. Ela é ignorada depois de 3 horas, então a rodada seguinte já roda normalmente.
- **O registro não é apagado sozinho.** São seis arquivos pequenos por dia; dá para apagar os antigos quando quiser.
