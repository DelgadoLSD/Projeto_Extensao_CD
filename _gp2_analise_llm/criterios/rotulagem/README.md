# Rotulagem para validar os critérios

Rodadas em que os integrantes B e C rotulam as mesmas notícias **separadamente**, usando o [documento de critérios](../criterios_de_relevancia.md), e depois comparam. Cada divergência aponta uma regra que falta ou está ambígua.

## Rodada 1: `rodada1_criterios.xlsx`

- **20 notícias:** 14 da amostra do G1 (com texto completo) e 6 da planilha do professor (ler pelo link), em ordem embaralhada.
- A mistura inclui casos claros e casos difíceis: desastres, previsão do tempo, Mpox, textos explicativos sobre saúde, violência e algumas das zonas cinzentas dos critérios.
- Ficaram **de fora** as notícias candidatas a exemplo da v3 do prompt (ver [`../../prompts/v3_exemplos/exemplos.md`](../../prompts/v3_exemplos/exemplos.md)).

| Aba | Para quê |
|---|---|
| `Instrucoes` | Como rotular, legenda e uma linha de exemplo |
| `Noticias` | Título, link e texto de cada notícia |
| `Rotulo_B`, `Rotulo_C` | Onde cada anotador preenche (células amarelas, com listas de valores) |
| `Comparacao` | Calculada sozinha: onde B e C concordam, % de concordância, matriz de confusão e kappa de Cohen, mais colunas para registrar a decisão do grupo |

### Como fazer

1. Cada um baixa **a sua cópia** do arquivo e preenche só a própria aba, sem olhar a do outro.
2. No fim, uma pessoa cola a aba do outro na sua cópia e confere a `Comparacao`.
3. Reunião: discutir cada divergência e cada caso marcado com dúvida; registrar a decisão nas colunas amarelas da `Comparacao`.
4. Levar as decisões para a v0.2 dos critérios e fazer commit da planilha preenchida (uma pessoa só, para evitar conflito no Git, já que `.xlsx` não se mescla).

Kappa acima de 0,6 indica boa concordância; abaixo de 0,4, os critérios precisam de revisão antes de seguir.
