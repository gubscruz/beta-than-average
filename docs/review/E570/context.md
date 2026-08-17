# Contexto congelado da revisão E570

Data: 2026-08-16

Objetivo: revisar a estratégia B3 condicional antes da redação final.

## Protocolo e resultados

- `configs/E220_leaf_ridge_confidence.toml`
- `configs/E220_result_snapshot.toml`
- `configs/E520_conditional_validation.toml`
- `configs/E520_result_snapshot.toml`
- `reports/experiments/E220_leaf_ridge_confidence/`
- `reports/experiments/E520_conditional_validation/`

## Implementação

- `src/beta_than_average/models/leaf_ridge_walk_forward.py`
- `src/beta_than_average/regions/tree.py`
- `src/beta_than_average/regions/leaf_confidence.py`
- `src/beta_than_average/experiments/e220.py`
- `src/beta_than_average/experiments/e500.py`

## Afirmações candidatas

1. O protocolo ajusta um Ridge independente em cada folha.
2. IC mede ordenação mensal; ICIR encolhido gera um multiplicador causal entre zero e um.
3. O modelo condicional teve IC 0,056 e Sharpe líquido 0,82.
4. A confiança recuperou a perda do Ridge por folha, mas não superou o Ridge global.
5. O resultado é exploratório devido ao universo retrospectivo e às limitações de implementação.

Os revisores receberam acesso somente leitura e nenhum histórico da conversa de desenvolvimento.
