# E120 — diagnóstico do Ridge e decisão sobre a árvore

## Pergunta

O IC global pequeno vem de qual feature, existe ordenação entre ou dentro dos quatro
grupos, e as perdas são explicadas por instabilidade temporal, concentração ou dados
anômalos?

O diagnóstico reutiliza exatamente os 67 testes mensais de abril de 2020 a outubro de
2025, o mesmo Ridge, custos e folds do `E100`. As seis combinações foram registradas em
`configs/E120_ridge_diagnostics.yaml`. Como todas foram observadas no mesmo teste, a
melhor delas é apenas candidata de pesquisa, não uma nova evidência fora da amostra.

## 1. Ablação das features

| Features | IC médio | Retorno líquido a.a. | Volatilidade a.a. | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|---:|
| Momentum | 0,0887 | 15,23% | 34,35% | 0,586 | −41,79% |
| Volatilidade | −0,0830 | −47,60% | 35,68% | −1,584 | −96,65% |
| Liquidez | 0,0096 | −8,96% | 22,62% | −0,300 | −62,93% |
| Momentum + volatilidade | 0,0386 | −0,64% | 30,58% | 0,130 | −51,11% |
| Momentum + liquidez | 0,0727 | 12,93% | 29,17% | 0,569 | −30,50% |
| Todas | 0,0245 | 0,23% | 27,82% | 0,148 | −57,78% |

O momentum é a única feature cujo coeficiente do Ridge foi positivo em todos os 67
folds. O coeficiente de liquidez foi negativo em todos os folds das especificações em
que acompanha momentum. Volatilidade isolada produziu IC negativo em todos os três
subperíodos e seu coeficiente mudou de sinal. Logo, a primeira causa do IC global fraco
é mistura de um sinal persistente de momentum com features sem capacidade de ranking —
especialmente volatilidade.

## 2. Efeito entre e dentro dos grupos

| Componente | IC médio | Desvio do IC | ICIR | Hit rate |
|---|---:|---:|---:|---:|
| Universo global | 0,0245 | 0,1710 | 0,143 | 61,2% |
| Entre os quatro grupos | 0,0507 | 0,6153 | 0,082 | 50,7% |
| Dentro dos grupos, removida a média do grupo | 0,0130 | 0,1917 | 0,068 | 47,8% |
| Média ponderada dos ICs internos | −0,0024 | 0,1857 | −0,013 | 50,7% |

Existe uma diferença média pequena entre grupos, mas seu sinal troca quase como moeda
ao longo do tempo. Dentro de cada grupo, o Ridge não ordena as ações de forma estável.
Isso explica por que multiplicar o score pela confiança dos grupos piorou o resultado:
o `E210` atribuiu convicção a subdivisões sem ranking persistente.

## 3. Estabilidade temporal

| Modelo | 2020–2021: retorno / IC | 2022–2023: retorno / IC | 2024–2025: retorno / IC |
|---|---:|---:|---:|
| Momentum | 28,45% / 0,0809 | 14,27% / 0,1107 | 4,85% / 0,0720 |
| Todas | 35,34% / 0,0601 | −9,57% / 0,0030 | −15,83% / 0,0140 |
| Volatilidade | −60,64% / −0,0491 | −38,81% / −0,1267 | −41,85% / −0,0675 |

Momentum manteve IC positivo nos três blocos, embora o retorno tenha enfraquecido no
período recente. O conjunto completo depende de 2020–2021 e perde sinal depois disso.

## 4. Auditoria das perdas e dos preços

- A carteira `E210` teve em média apenas 5,1 posições e chegou a pesos absolutos de
  100%. Exemplos: short de MGLU3 com alta mensal de 66,7% e short de VALE3 com alta de
  24,4%. A segmentação e a confiança criaram concentração extrema.
- O Ridge global teve peso de 20% em PCAR3 durante a queda ajustada de 75,6% em agosto
  de 2023. A descontinuidade diária de −66,6% coincide com a segregação do Grupo Éxito;
  o histórico Yahoo não preserva de forma auditável o valor distribuído ao acionista.
- O candidato momentum teve 8 a 10 posições e peso máximo de 25%. Uma venda de HAPV3
  atravessou a queda diária de 42,2% em 13/11/2025, data da divulgação oficial do 3T25.
  Excluir esse mês reduz o retorno anualizado de 15,23% para 11,29% e o Sharpe de 0,586
  para 0,488; o resultado não depende exclusivamente do evento.
- Excluir o mês contaminado de PCAR3 eleva o Ridge completo de 0,23% para 3,86% a.a.,
  mas não resolve a diluição do IC pelas features ruins.
- Concentração setorial point-in-time e negociabilidade/taxa de aluguel dos shorts não
  são verificáveis no Yahoo. Esses testes permanecem bloqueantes antes de uma alegação
  institucional.

Nenhum retorno foi apagado ou corrigido à mão. O pipeline agora grava descontinuidades,
cruza cada uma com o intervalo real de posse e produz uma sensibilidade excluindo os
meses afetados. A classificação corporativa continua separada do cálculo do sinal.

## 5. Decisão e correção

1. O modelo de todas as features e o `E210` são rejeitados como especificação principal.
2. A árvore fica suspensa: liquidez × volatilidade não revelou heterogeneidade interna
   estável e aumentar flexibilidade agora elevaria o risco de overfitting.
3. Momentum sozinho é materializado como `E130_momentum_candidate`. Ele preserva o
   mesmo relógio causal, Ridge, carteira D10–D1 e custos.
4. `E130` está marcado por máquina como `research_candidate_not_confirmed`, porque foi
   escolhido após observar o teste de `E120`. Sua promoção exige dados realmente
   intocados ou correção formal pelos seis testes realizados.
5. Antes da carteira final, a fonte de retorno total deve ser substituída ou conciliada
   com eventos corporativos B3/CVM, e devem ser adicionados setor PIT e aluguel histórico.

## Artefatos reproduzíveis

O comando `python -m mosaico.cli run-diagnostics` produz:

- `reports/artifacts/E120_ridge_diagnostics/feature_ablation_summary.csv`;
- `between_within_summary.csv` e `between_within_period.csv`;
- `subperiod_metrics.csv`, `worst_contributors.csv` e
  `portfolio_concentration.csv`;
- `daily_price_discontinuities.csv`, `held_price_discontinuities.csv` e
  `discontinuity_sensitivity.csv`;
- `reports/artifacts/E130_momentum_candidate/`, incluindo o status de seleção legível
  por máquina.

