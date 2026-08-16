# E300/E310 — árvore rasa de regiões de previsibilidade

## Protocolo congelado

O `E300` testa se uma árvore rasa consegue localizar onde o score de momentum funciona.
Antes da primeira execução foram fixados:

- Ridge com `residual_momentum_12_1` como única feature de ranking;
- árvore com liquidez e volatilidade cross-sectional como variáveis de região;
- profundidade máxima 2 e mínimo de 15% das observações de treino por folha;
- 24 meses mínimos para cada Ridge interno;
- IC/ICIR das folhas calculado somente nos 24 meses de validação externa;
- teste mensal seguinte congelado;
- comparação contra momentum global sob os mesmos custos.

Para impedir que a árvore aprenda a qualidade de um score in-sample, o treino externo
contém um segundo walk-forward. Cada score usado como alvo da árvore é produzido por um
Ridge que não treinou naquele mês, com embargo para realização do label. A qualidade é
o produto, limitado e robusto, dos ranks centralizados do score e do retorno residual.

## Resultado agregado fora da amostra

| Portfólio líquido | Retorno a.a. | Volatilidade | Sharpe | Max drawdown | Turnover mensal | IC médio |
|---|---:|---:|---:|---:|---:|---:|
| Momentum global | 15,23% | 34,35% | 0,586 | −41,79% | 1,21 | 0,0887 |
| Folhas elegíveis, pesos iguais | **17,38%** | 32,98% | **0,651** | **−34,11%** | 1,67 | **0,0907** |
| Score × confiança ICIR | 14,70% | **32,14%** | 0,590 | −37,80% | 1,88 | 0,0862 |

O filtro binário de folhas melhorou retorno, Sharpe e drawdown. A ponderação contínua
pela confiança não agregou retorno ou IC e produziu o maior turnover. Assim, o resultado
favorece selecionar regiões previsíveis, mas não dimensionar agressivamente pelo valor
do ICIR.

## Transferência da validação para o teste

| Estado da folha na validação | Folha-folds | IC na validação | IC no teste | Hit rate no teste |
|---|---:|---:|---:|---:|
| Elegível | 187 | 0,0901 | **0,0956** | 58,3% |
| Rejeitada | 41 | −0,0120 | **−0,0282** | 42,9% |

Esta é a principal evidência a favor da tese condicional: a classificação feita sem usar
o mês de teste separou regiões com ranking futuro positivo de regiões negativas. Porém,
a correlação de Spearman entre a magnitude da confiança e o IC do teste foi apenas 0,089.
Isso explica por que o filtro funcionou melhor que multiplicar o score pela confiança.

## Estabilidade temporal

| Período | Momentum: retorno / Sharpe | Filtro: retorno / Sharpe | Confiança: retorno / Sharpe |
|---|---:|---:|---:|
| 2020–2021 | 28,45% / 0,923 | 11,92% / 0,530 | −3,20% / 0,025 |
| 2022–2023 | 14,27% / 0,546 | 14,62% / 0,555 | 23,96% / 0,781 |
| 2024–2025 | 4,85% / 0,298 | 26,07% / 0,851 | 23,93% / 0,836 |

A melhoria de carteira não é uniforme: o filtro piorou 2020–2021, empatou em 2022–2023
e concentrou seu ganho em 2024–2025. Em 29 dos 67 meses todas as folhas eram elegíveis e
o filtro era idêntico ao baseline. Nos 38 meses em que houve diferença, o filtro venceu
44,7% das vezes, mas seu ganho médio foi suficiente para elevar o resultado agregado.

## Interpretação da árvore

Liquidez respondeu por 58,4% dos splits e foi o primeiro corte em 50 dos 67 folds;
volatilidade foi a raiz nos outros 17. A árvore produziu no máximo quatro folhas por
rodada, como congelado. Os thresholds variaram entre folds, portanto a variável econômica
é mais estável que o corte numérico exato.

## Decisão

- **E300, segmentação rasa:** evidência promissora, ainda não confirmação final.
- **E310, filtro de folhas elegíveis:** avança para `E320_random_leaves` e testes de
  robustez, sempre comparado ao momentum global.
- **E310, ponderação contínua pelo ICIR:** não avança como construção principal; fica
  registrada como ablação negativa.
- A especificação continua contaminada no nível de seleção de pesquisa porque momentum
  foi escolhido após `E120`. Dados de 2026 ou ajuste formal por múltiplos testes serão
  necessários para uma alegação final.

## Artefatos

`python -m mosaico.cli run-shallow-tree` gera estruturas e scores out-of-fold em
`reports/artifacts/E300_shallow_tree/`, e confiança, previsões, pesos e comparação em
`reports/artifacts/E310_leaf_icir/`.
