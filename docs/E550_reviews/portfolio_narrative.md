# E550 — parecer independente de portfólio e narrativa

Revisor iniciado em contexto limpo, somente leitura, com o prompt e o pacote arquivados
em `docs/E550_context_package.md`.

## Achados

| ID | Severidade | Hipótese, evidência e impacto | Ação recomendada |
|---|---|---|---|
| P-01 | bloqueante | E400 é financeiramente neutra, mas não zera beta nem setor; somente E410/E420 recebem overlay. Não satisfaz o invariante da carteira principal. | Reclassificar E400 como benchmark/candidato de pesquisa. |
| P-02 | material | E400 versus E410/E420 muda simultaneamente pesos, hedge, caixa e gross. | Dizer que o pacote risco+neutralização perdeu; não isolar “otimização”. |
| P-03 | material | O limite do otimizador mede giro acionário pré-overlay; o giro final com hedge é apenas reportado/custeado. | Declarar o escopo do limite ou incorporar hedge à restrição. |
| P-04 | bloqueante | Borrow é taxa uniforme hipotética e `short_availability_verified=False`. “Líquido” não prova negociabilidade. | Chamar custos de cenários; não usar “investível/institucional”. |
| P-05 | material | Mínimo de 2 ações por lado, posição máxima 60% e liquidez mínima R$1 mi não constituem teste de capacidade. | Retirar alegações de capacidade; exigir AUM e participação no ADV. |
| P-06 | material | Hedge usa retorno do índice sem instrumento, basis, rolagem, margem ou funding. | Manter E410/E420 como diagnóstico. |
| P-07 | material | E400 gira 177% do NAV/mês e fica em −5,53% a.a. no cenário severo. | Incluir turnover e colapso sob custos no relatório. |
| P-08 | material | “Prova” e “confirmada” excedem gates: retorno, Sharpe, DSR e incremento falham. | Substituir por evidência exploratória condicionada. |
| P-09 | bloqueante | Rascunho tinha 1.061 palavras, sem identidade visual/justificativa do robô e sem seção de IA. | Condensar em cinco páginas e cobrir os sete critérios. |
| P-10 | material | `AlphaTailSelector` removia `realized_return` ausente antes da seleção. | Selecionar sem consultar outcomes futuros. |

## Parecer

**Utilizável apenas com conclusão limitada.** E400 é um benchmark de pesquisa com custos
hipotéticos, não a implementação da carteira market/sector neutral documentada.

