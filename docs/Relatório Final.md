# Mosaico de Predizibilidade Condicional — rascunho orientado a evidências

> **Status:** `E000`, `E100`, `E200/E210` e `E120` foram concluídos. `E130` é um
> candidato pós-diagnóstico, não uma validação final. Este texto ainda não contém
> resultados de árvore ou otimização.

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
