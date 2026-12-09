# Prompts do Grupo 2

Prompts usados pelo módulo de análise para classificar as notícias e extrair as informações estruturadas.

**Responsável:** integrante B. **Base:** [`../criterios/criterios_de_relevancia.md`](../criterios/criterios_de_relevancia.md) (v0.2).

---

## 1. Organização

Cada versão de prompt fica numa pasta própria, com dois arquivos:

| Arquivo | Papel | Muda entre versões? |
|---|---|---|
| `sistema.txt` | Instruções fixas: tarefa, critérios, formato de saída, exemplos | **Sim**, é o que está sendo testado |
| `usuario.txt` | A notícia a analisar, preenchida pelo módulo | **Não**, é igual em todas as versões |

```
prompts/
├── README.md          este arquivo
├── v1_simples/        tarefa + formato de saída
├── v2_criterios/      v1 + critérios de relevância e categorias
└── v3_exemplos/       v2 + exemplos resolvidos (few-shot)
    └── exemplos.md    regras de escolha, candidatos e registro dos exemplos
```

### Marcadores

O módulo substitui os marcadores de `usuario.txt` pelos campos da notícia do Grupo 1:

| Marcador | Campo do G1 |
|---|---|
| `{{titulo}}` | `titulo` |
| `{{fonte}}` | `fonte` |
| `{{data_publicacao}}` | `data_publicacao` |
| `{{texto}}` | `texto` |

> **Para o integrante A:** use substituição simples de texto (trocar `{{titulo}}` pelo valor). Não use a formatação de strings do Python (`str.format`), porque os prompts contêm chaves `{ }` no exemplo de JSON e ela quebraria.

`link`, `id`, `metodo_coleta` e `secao` **não** vão para o modelo. O `id` é reinserido na saída pelo módulo, junto com os metadados (modelo, versão do prompt, tempo).

---

## 2. As três versões

As versões formam o **experimento 2** da proposta ("prompt simples versus prompt com critérios e exemplos"). Para que a comparação seja justa, cada versão acrescenta **uma** coisa à anterior, e todo o resto é idêntico.

| Versão | O que tem | Pergunta que responde |
|---|---|---|
| **v1_simples** | Papel do modelo, as três classes (só os nomes), formato de saída e regras de extração | Quanto o modelo acerta sem saber o que é "relevante" para nós? |
| **v2_criterios** | v1 + princípios, procedimento de decisão, categorias a–f, exclusões e casos especiais | Explicar os critérios melhora o resultado? |
| **v3_exemplos** | v2 + 4 a 6 notícias resolvidas | Exemplos melhoram além dos critérios? |

O **bloco de formato de saída é idêntico nas três** (copiado, não referenciado). Assim:
- o Grupo 3 recebe sempre o mesmo formato, qualquer que seja a versão;
- a diferença de resultado entre versões vem só dos critérios e dos exemplos.

---

## 3. Decisões de desenho

### 3.1 Ordem dos campos: primeiro as evidências, por último a classificação

O modelo gera a resposta de cima para baixo. Pedindo primeiro o evento, as evidências e as incertezas, a classificação é escrita depois de o modelo "olhar" o texto, e não antes. A ordem é:

`evento → evidencias → doenca_agravo → localidade → data_evento → incertezas → categorias → justificativa → classificacao`

O Grupo 3 pode reordenar os campos na interface; a ordem só importa na geração.

### 3.2 Evidências literais

`evidencias` deve conter trechos **copiados exatamente** do texto. Isso permite que o integrante C verifique automaticamente se o trecho existe na notícia (fundamentação, Q3). Uma evidência que não aparece no texto é sinal de alucinação.

### 3.3 Nada de inferência

Localidade e data são extraídas **como aparecem no texto**. O modelo não deve deduzir o estado a partir da cidade, a cidade a partir do nome do jornal, nem calcular datas ("ontem" → data). Esse é o erro que a CRIS atual comete com o campo `Territorio`.

### 3.4 Categorias com nomes, não letras

Na saída, as categorias usam nomes fixos em vez das letras a–f, para evitar confusão do modelo e facilitar a leitura:

| Critério | Valor na saída |
|---|---|
| a) Alterações do perfil epidemiológico | `perfil_epidemiologico` |
| b) Irregularidades de produtos/serviços | `produto_servico` |
| c) Doenças inusitadas ou desconhecidas | `doenca_inusitada` |
| d) Epizootias | `epizootia` |
| e) Desastres | `desastre` |
| f) Desassistência | `desassistencia` |

A categoria "outros" (ver critérios, seção 4) **ainda não entrou**: espera a resposta do professor.

### 3.5 Tamanho do prompt

Se o modelo escolhido for pequeno (o G1 cita modelos de 1 a 4 bilhões de parâmetros para o filtro deles), prompts longos pioram o resultado e ocupam a janela de contexto. Na amostra do G1, o texto das notícias tem mediana de ~3.100 caracteres e máximo de ~9.500. Por isso:
- a v2 resume os critérios em vez de copiar o documento inteiro;
- a lista de ~100 doenças do professor **não** entra no prompt (fica como possível experimento);
- os exemplos da v3 usam **trechos** das notícias, não o texto completo.

### 3.6 O que fica fora do prompt (responsabilidade do módulo)

- Notícias com `status_extracao = "falha"` ou texto vazio não vão ao modelo: o módulo gera direto `inconclusiva` com a incerteza "texto não extraído".
- Garantir JSON válido (modo JSON / esquema do *runtime*, nova tentativa) é do integrante A. O esquema passado ao *runtime* deve ter **os mesmos campos** do bloco de formato.
- Limpeza de "lixo" no texto (ex.: "Adicione o g1 como Fonte Preferida no Google", que aparece nas notícias do G1): combinar com o G1 se a limpeza é deles ou nossa.

---

## 4. Exemplos da v3 e o risco de vazamento

As notícias usadas como exemplo na v3 **não podem estar no conjunto de desenvolvimento** que o integrante C usa para medir os prompts. Se estiverem, a v3 vai parecer melhor só porque "já viu a resposta". Antes de escolher os exemplos, combinar com C e registrar quais notícias foram usadas.

As regras de escolha, os candidatos e o registro estão em [`v3_exemplos/exemplos.md`](v3_exemplos/exemplos.md). Por enquanto, a v3 tem só o exemplo ilustrativo da proposta e **não pode ser usada** até os outros espaços serem preenchidos.

---

## 5. Regras de versionamento

- Uma versão usada para gerar resultados **não é mais editada**. Correções viram uma versão nova (`v2_criterios` → `v2.1_criterios`).
- Toda mudança é registrada no histórico (seção 7), com o motivo.
- Quando os critérios mudarem (ex.: decisão sobre uma zona cinzenta), atualizar primeiro o documento de critérios e depois criar uma versão nova do prompt.

---

## 6. Como testar antes do módulo existir

Enquanto o integrante A não termina o módulo, dá para iterar à mão:

1. Rodar o modelo candidato localmente (ex.: no Ollama, se for o escolhido) ou na interface que o A indicar.
2. Colar o conteúdo de `sistema.txt` como prompt de sistema e o de `usuario.txt`, preenchido à mão, como mensagem.
3. Usar ~10 notícias variadas da amostra do G1 (`_gp1_coleta/amostras/`) e algumas da planilha do professor.
4. Anotar numa tabela: notícia, versão, classificação esperada, classificação obtida, JSON válido?, evidências literais?, observações.

Resultados de modelos diferentes não são comparáveis entre si: testem sempre com o modelo candidato do A.

---

## 7. Pendências

- [ ] **Regra sobre ação governamental** (discutida no grupo, já incluída na v2): acrescentar ao documento de critérios. Ação de rotina → não relevante; ação que responde a um evento → classificar pelo evento.
- [ ] Zonas cinzentas: Z1, Z5 e Z8 foram decididas na v0.2 dos critérios (só MG; violência fora). A v2 ainda usa as **propostas iniciais** para Z2, Z6, Z7 e Z11. Atualizar quando o grupo decidir.
- [ ] Categoria "outros": aguardando o professor.
- [ ] Modelo escolhido (integrante A): pode exigir encurtar a v2.
- [ ] Formato de saída: confirmar com o Grupo 3.
- [ ] Escolher os exemplos da v3, junto com o integrante C.
- [x] Local não informado: resolvido na v0.2 dos critérios. A falta de local não descarta a notícia; vira incerteza (como no Exemplo 1 da v3).
- [ ] Avisar o G1: a mesma notícia pode ser republicada com outra data no link (ex.: tratamento de canal, `/2026/11/17/` e `/2026/11/18/`), gerando dois `id` diferentes.

## 8. Histórico

| Versão | Data | Mudança |
|---|---|---|
| v1_simples, v2_criterios | 2026-11-30 | Rascunhos iniciais |
| v3_exemplos | 2026-11-30 | Estrutura com 1 exemplo (da proposta) e espaços para os demais |
| v2_criterios, v3_exemplos | 2026-12-09 | Alinhadas aos critérios v0.2: escopo só Minas Gerais, clima e violência fora, desastre só com dano real, local ausente vira incerteza. Editadas no lugar porque ainda não geraram resultados. |
