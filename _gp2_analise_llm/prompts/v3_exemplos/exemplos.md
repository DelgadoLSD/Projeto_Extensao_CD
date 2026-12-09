# Exemplos da v3

Este arquivo orienta a escolha dos exemplos resolvidos que entram em `sistema.txt` e registra de onde cada um veio.

**A v3 só pode ser usada depois que os espaços `[[A PREENCHER ...]]` de `sistema.txt` forem substituídos.** Se forem enviados ao modelo como estão, vão confundi-lo.

## Regras para escolher

1. **Um exemplo por situação** que o modelo precisa aprender: relevante, desastre, inconclusiva, e não relevante *com tema de saúde*. Este último é o mais importante, porque o filtro do G1 só deixa passar notícias ligadas à saúde, e é aí que a CRIS atual mais erra.
2. **Trechos curtos:** no máximo ~600 caracteres de texto por exemplo, cortados nos pontos mais informativos. O prompt já é longo.
3. **Evidências literais:** os trechos em `evidencias` têm de estar copiados exatamente do texto do exemplo. Se o exemplo não segue a regra, o modelo também não vai seguir.
4. **Saída conferida com os critérios:** cada resposta esperada deve seguir o documento de critérios, e não a intuição de quem escreveu.
5. **Sem vazamento:** as notícias usadas aqui **saem do conjunto de desenvolvimento** do integrante C. Registrar na tabela abaixo e avisar o C antes de fechar.

## Candidatos

Da amostra do G1 (`_gp1_coleta/amostras/rss_g1_zona_da_mata_2026-11-25.json`; o índice é a posição na lista):

| Espaço | Índice | Notícia | Classificação esperada | Por que é um bom exemplo |
|---|---|---|---|---|
| Exemplo 2 | 49 | Aulas suspensas após suspeita de casos de sarna humana em escola de São João del Rei | potencialmente_relevante (perfil_epidemiologico) | Aglomerado de casos suspeitos, com local, número de casos e ação da Secretaria. Curto (~1.500 caracteres). |
| Exemplo 3 | 20 | Juiz de Fora registra 16 ocorrências após chuva de mais de 76 mm | potencialmente_relevante (desastre) | Dano concreto (alagamentos, desabamentos), com Defesa Civil, local e data. Contrasta com a previsão do tempo comum. |
| Exemplo 4 | 53 | Mulher morre durante tratamento de canal; Polícia Civil investiga | inconclusiva | Morte com causa aguardando laudo: mostra o uso de `incertezas` e da classe inconclusiva. |
| Exemplo 5 | 74 | Vai precisar de guarda-chuva? Veja quando pode chover em Juiz de Fora | nao_relevante | Previsão do tempo comum: ensina a diferença em relação ao Exemplo 3. |

Alternativas e casos difíceis (melhores para o conjunto de desenvolvimento do que como exemplo):

- **38** "O que saber antes de ir ao dentista": texto explicativo, mas que começa relatando a morte do Exemplo 4. Bom teste do princípio "explicativo não é evento".
- **55** "Mpox: Juiz de Fora é a 2ª cidade com mais casos em MG": evento real misturado com conteúdo explicativo.
- **26** "Desabastecimento de água em 27 bairros de Barbacena": não se encaixa claramente em nenhuma categoria; levar para as zonas cinzentas dos critérios.
- **2** "MP aciona Justiça por atraso de repasses a hospitais": desassistência ou não? Também é zona cinzenta.

## Atenção: o Exemplo 1 e os critérios

O Exemplo 1 é o exemplo ilustrativo da proposta do professor, que o classifica como relevante mesmo **sem município informado** (só "uma região"). O documento de critérios v0.1 diz que "local pouco claro" pode levar a inconclusiva. É preciso decidir qual regra vale e alinhar o documento de critérios. Sugestão: seguir a proposta (local ausente vira incerteza, não muda a classe), já que ela vem do professor.

## Registro dos exemplos usados

| Espaço | Origem (arquivo + índice ou linha) | ID da notícia | Quem preencheu | Data |
|---|---|---|---|---|
| Exemplo 1 | Proposta do projeto, seção 3 (exemplo ilustrativo) | — | — | 2026-11-30 |
| Exemplo 2 | | | | |
| Exemplo 3 | | | | |
| Exemplo 4 | | | | |
| Exemplo 5 | | | | |
