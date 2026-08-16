# Mosaico de Predizibilidade Condicional — rascunho orientado a evidências

> **Status:** `E000` a `E420` foram concluídos. A árvore superou o placebo na separação
> de IC, mas não no incremento de Sharpe; a otimização reduziu risco, porém não superou
> pesos iguais. A validação final permanece pendente.

## Evidência inicial — benchmark Ridge global

O primeiro teste walk-forward usa 60 meses de treino, embargo mensal, 24 meses de
validação, novo embargo e teste mensal. As ordens são formadas após o fechamento mensal
e executadas na abertura seguinte. Entre abril de 2020 e outubro de 2025, o Ridge global
obteve IC de Spearman médio de **0,0245**.

| Portfólio | Retorno anualizado | Volatilidade | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| D10–D1 bruto | 1,56% | 27,84% | 0,196 | −56,28% |
| D10–D1 líquido | 0,23% | 27,82% | 0,148 | −57,78% |

**Leitura:** existe evidência inicial de capacidade de ranking positiva, mas a carteira
global ainda tem baixa eficiência de risco. Este resultado não prova a tese do Mosaico;
ele estabelece o controle que regiões, confiança e otimização deverão superar sob os
mesmos custos.

**Limitação material:** 51 de 63 símbolos candidatos foram obtidos pelo Yahoo Finance.
A lista foi congelada ex post e, portanto, contém survivorship/selection bias. Nenhuma
conclusão institucional será feita antes da robustez final e do review adversarial.

## Teste da hipótese condicional — resultado negativo

Quatro regiões fixas de liquidez × volatilidade foram congeladas antes do teste. Seus
ICs externos médios ficaram entre **−0,0124 e 0,0063**; nenhuma região mostrou ranking
positivo e estável. A confiança calculada exclusivamente na validação não persistiu.

| Portfólio líquido | Retorno anualizado | Volatilidade | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| Ridge global D10–D1 | 0,23% | 27,82% | 0,148 | −57,78% |
| Regiões fixas + confiança | −28,31% | 39,89% | −0,601 | −89,88% |

**Decisão:** os grupos fixos não agregaram previsibilidade e não justificam, por si só,
a árvore. O resultado negativo será preservado; o próximo passo é decompor o sinal global
antes de acrescentar flexibilidade ao modelo.

## De onde vem o sinal

A ablação congelada mostrou que momentum sozinho obteve IC médio de **0,0887**, retorno
líquido anualizado de **15,23%** e Sharpe de **0,586**. Volatilidade sozinha apresentou
IC de **−0,0830** e retorno de **−47,60%**. O IC de momentum permaneceu positivo nos três
blocos temporais, mas seu retorno caiu de 28,45% em 2020–2021 para 4,85% em 2024–2025.

O efeito não veio de ordenação dentro das regiões: a média ponderada dos ICs internos foi
**−0,0024**. Assim, a árvore foi suspensa e momentum foi materializado como candidato
simples. A escolha ocorreu após observar seis variantes no mesmo teste e não será
apresentada como confirmação fora da amostra.

Preços Yahoo também exigem ressalva: PCAR3 atravessou a segregação do Grupo Éxito sem
retorno total auditável, e HAPV3 caiu 42,2% no dia do resultado 3T25 enquanto a candidata
estava vendida. A sensibilidade sem esse mês ainda produziu 11,29% a.a. e Sharpe 0,488.
Dados de setor point-in-time e aluguel histórico continuam indisponíveis no MVP.

## Primeira prova da segmentação aprendida

A árvore rasa foi ajustada em scores Ridge produzidos por um walk-forward interno, sem
reutilizar os retornos que treinaram o score. Folhas aprovadas na validação apresentaram
IC médio de **0,0956** no teste, enquanto folhas rejeitadas tiveram **−0,0282**. O filtro
binário elevou o retorno líquido de 15,23% para **17,38%**, o Sharpe de 0,586 para
**0,651** e reduziu o drawdown de −41,79% para **−34,11%**.

A magnitude da confiança não transferiu com a mesma força: score × ICIR produziu Sharpe
0,590 e turnover maior. A melhora do filtro também se concentrou em 2024–2025. Portanto,
a evidência favorece a existência de regiões de previsibilidade, mas ainda requer o teste
contra folhas aleatórias, robustez estatística e amostra intocada antes da conclusão.

O placebo com 1.000 árvores confirmou a separação das folhas: o spread de IC observado
foi **0,1238**, percentil **96,2%** do nulo e p-valor **0,039**. O incremento de Sharpe,
porém, ficou no percentil 73,1% (`p=0,270`). A evidência sustenta a árvore como mecanismo
de localização da previsibilidade, não a superioridade estatística da carteira atual.

## Construção da carteira — simplicidade venceu

Mantendo Ridge, árvore e confiança congelados, comparamos o alpha D10–D1 em pesos iguais,
controle de risco Ledoit–Wolf e otimização alpha-risco-turnover. O cenário-base desconta
10 bps por turnover e 300 bps a.a. de borrow. E410/E420 zeram beta por overlay de mercado
e caixa; neutralidade setorial não foi aplicada por falta de classificação PIT.

| Carteira líquida | Retorno anualizado | Volatilidade | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| E400 pesos iguais | 12,55% | 29,05% | 0,556 | −35,83% |
| E410 risco | 8,67% | 24,00% | 0,468 | −37,95% |
| E420 otimizada | 7,65% | 24,33% | 0,426 | −33,19% |

O risco caiu, mas o retorno caiu ainda mais. Pelo portão definido, E410/E420 foram
rejeitados e E400 permanece como carteira principal. Essa ablação negativa impede que a
sofisticação do otimizador esconda a qualidade real do sinal. Borrow e custos são
cenários, o hedge de índice é uma proxy e ainda faltam setor PIT e instrumento negociável.
