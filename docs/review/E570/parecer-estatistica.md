# Parecer estatístico

Decisão: **rejeitar como validação incremental; aprovar como resultado exploratório misto**.

## Bloqueadores de interpretação

- A estratégia condicional não superou o Ridge global: delta de −1,58 p.p. ao ano, `p_Holm=0,750`. Isso não demonstra melhoria nem equivalência.
- O Ridge por folha sem confiança foi inferior ao global: −11,55 p.p. ao ano, `p_Holm=0,000116`.
- O IC condicional usa 81 meses estimáveis, não 96. O resumo que sobrescrevia essa contagem foi corrigido para separar `ic_months` e `return_months`.
- O portão de confirmação não foi satisfeito: placebo temporal ausente e universo retrospectivo.

## Ressalvas maiores

- “Confiança” é multiplicador heurístico do ICIR, não probabilidade.
- HAC(4) comprime lacunas de IC e usa aproximação normal.
- A folha de baixa liquidez e alta volatilidade foi a única positiva após Holm, mas não há teste que prove diferença contra as demais.
- A permutação transversal não testa persistência temporal.
- Bootstrap e Deflated Sharpe são diagnósticos condicionais; não incorporam seleção ou viés de sobrevivência.
- O achado setorial de Saúde tem apenas 12 meses e não deve ser apresentado como robusto.

## Linguagem permitida

- “O protocolo gerou 96 retornos de teste, incluindo quatro meses em caixa.”
- “O IC foi 0,056 em 81 meses estimáveis.”
- “A confiança recuperou descritivamente parte da perda, sem superar o global.”

## Linguagem proibida

- “A árvore/ICIR agregou valor”, “as estratégias são equivalentes” ou “o resultado foi validado”.
- Qualquer alegação de prontidão para capital real ou generalização à B3 histórica.
