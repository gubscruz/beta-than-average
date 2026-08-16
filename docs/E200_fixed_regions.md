# E200/E210 — Regiões fixas e confiança com shrinkage

## Status e decisão

Executado em 16 de agosto de 2026 sobre o mesmo painel, folds e custos do
`E100_ridge_global`. O resultado **não sustenta a promoção das regiões fixas**: a
heterogeneidade observada na validação não persistiu no teste e a carteira ajustada por
confiança piorou materialmente o benchmark.

Decisão do portão: **revisar o sinal; não avançar automaticamente para a árvore como
modelo principal**.

## Protocolo congelado antes da execução

A configuração executável é `configs/E200_fixed_regions.yaml`.

- Quatro regiões mutuamente exclusivas: liquidez baixa/alta × volatilidade baixa/alta.
- Corte: mediana transversal calculada separadamente em cada data.
- Mínimo para IC mensal: 8 ações por região.
- Mínimo para confiança: 12 ICs mensais válidos na validação.
- Shrinkage: $T/(T+12)$.
- Piso do desvio-padrão do IC: 0,05.
- Referência para saturar a confiança: ICIR ajustado de 0,50.
- Mínimo para investir: 10 ações elegíveis.
- Ridge treinado somente no treino; IC/ICIR e confiança estimados somente na validação;
  teste sem participação na calibração.

Para cada região $g$:

$$
\widetilde{IC}_g=\frac{T_g}{T_g+12}\overline{IC}_g,
\qquad
ICIR^{shrunk}_g=
\frac{\widetilde{IC}_g}{\max(\sigma(IC_g),0{,}05)},
$$

$$
c_g=\operatorname{clip}\left(
\frac{\max(ICIR^{shrunk}_g,0)}{0{,}50},0,1
\right),
\qquad
\alpha_{i,t}=Score_{i,t}\,c_{g(i),t}.
$$

## IC por região no teste externo

| Região | Meses | IC médio | Desvio do IC | Hit rate | ICIR |
|---|---:|---:|---:|---:|---:|
| Liquidez baixa, volatilidade baixa | 67 | −0,0073 | 0,2720 | 53,73% | −0,0267 |
| Liquidez baixa, volatilidade alta | 67 | −0,0124 | 0,2708 | 43,28% | −0,0458 |
| Liquidez alta, volatilidade baixa | 67 | −0,0105 | 0,3380 | 44,78% | −0,0312 |
| Liquidez alta, volatilidade alta | 67 | 0,0063 | 0,3359 | 49,25% | 0,0189 |

Nenhuma região apresentou IC externo positivo e estável. Embora o IC do universo tenha
sido 0,0245, o IC dentro das quatro regiões ficou próximo de zero. Isso sugere que parte
do ranking global pode estar vindo de diferenças entre regiões, e não de capacidade de
ordenar ações dentro de cada uma; essa interpretação ainda precisa de ablação específica.

## Carteira ajustada por confiança

| Portfólio líquido | Retorno anualizado | Volatilidade | Sharpe | Max drawdown | Turnover médio |
|---|---:|---:|---:|---:|---:|
| Ridge global D10–D1 | 0,23% | 27,82% | 0,148 | −57,78% | 1,10 |
| Regiões fixas + confiança | −28,31% | 39,89% | −0,601 | −89,88% | 1,75 |

A versão ajustada ficou investida em 58 dos 67 meses e teve, em média, 26,9 ações
elegíveis. Seu retorno bruto anualizado também foi negativo (−26,70%); portanto, custos
mais altos agravaram, mas não explicam, a falha.

## Interpretação proporcional à evidência

1. Os cortes manuais liquidez × volatilidade não encontraram regiões persistentes de
   previsibilidade dentro da amostra disponível.
2. IC/ICIR de validação não generalizaram para o teste externo.
3. Zerar regiões e reescalar o alpha concentrou a seleção e aumentou o turnover.
4. Não serão escolhidos novos cortes ou parâmetros observando este teste.
5. Antes da árvore, a próxima análise deve decompor o Ridge global e verificar se seu IC
   vem de efeitos entre grupos, features específicas ou poucos períodos.

