# Mosaico de Predizibilidade Condicional — rascunho orientado a evidências

> **Status:** apenas `E000_contract` e `E100_ridge_global` foram concluídos. Este texto
> ainda não é o relatório final e não contém resultados de árvore ou otimização.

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
