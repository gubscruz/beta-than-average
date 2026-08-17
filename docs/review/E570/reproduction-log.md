# Log de reprodução E570

## Verificações executadas

```bash
uv run pytest
uv run ruff check .

uv run python -m beta_than_average run-e220 \
  --panel data/processed/monthly_model_panel_v0.csv.gz \
  --config configs/E220_leaf_ridge_confidence.toml \
  --output-dir reports/experiments/E220_leaf_ridge_confidence --overwrite

uv run python -m beta_than_average run-e520 \
  --config configs/E520_conditional_validation.toml \
  --output-dir reports/experiments/E520_conditional_validation --overwrite
```

Após os achados, a suíte completa passou com 69 testes. A correção de contagens separou 81 meses de IC e 96 meses de retorno. A correção de aluguel passou a cobrar somente o short efetivo; ela não alterou o resultado central.

O PDF foi compilado com Tectonic 0.15.0 e validado com cinco páginas de 959,98 × 540 pontos.
