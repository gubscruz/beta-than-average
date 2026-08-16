# E550 — Log de reprodução pós-correção

- Data: 2026-08-16
- Revisão executada: `e3363165bec32dcd3cf22de427e15e5ff69c38b0`
- Lockfile SHA-256: `520af3c9b812fce5901dea514b311b3983e9c46165e0c364330f12cea188a2cf`
- Diretório temporário: criado por `mktemp -d`; nenhum artefato anterior foi copiado.

## Comandos

```bash
uv run python -m beta_than_average build-monthly-panel \
  --prices data/raw/yfinance/sp500_2010_2026-07.csv.gz \
  --benchmark data/raw/yfinance/spy_2010_2026-07.csv.gz \
  --universe data/raw/universes/sp500_2026-08-15.csv \
  --config configs/features_v0.toml \
  --output "$REPRO_DIR/monthly.csv.gz"

uv run python -m beta_than_average run-e210 \
  --panel "$REPRO_DIR/monthly.csv.gz" \
  --config configs/E210_fixed_regions_shrinkage.toml \
  --output-dir "$REPRO_DIR/E210"
```

## Comparação byte a byte

| Artefato | SHA-256 esperado e obtido | Resultado |
|---|---|---|
| Painel mensal | `0baccdb1a9d26226aa701795a916b9d0cf414cd4d8b7420b5918ffa206af9f39` | igual |
| Scores E210 | `4a7e5b14e9b8314dc4397e83a774187a358552baea89b23fe007a2ddb3057165` | igual |
| Histórico de confiança | `99da4b04f7d0714b72716a1440ad69e81c64e89e553a1e70dcbd181d7e7a9950` | igual |
| Carteiras E210 | `ccbaeb00f1535c2dfd640588bdb10005e588a374e078005c4f28c473b48be3f5` | igual |
| Resumo de estratégias | `1da9db6341ef009d91b2b729f39e43172b36b55223a48772ca9a3e5c330027e5` | igual |
| Comparações pareadas | `91402d2644cf8b65d89073997a15a21cbd6731d83a8f96d125e8f67a26971054` | igual |
| Folds | `6e127ae51437c3de858f3333ee5568a27c08bcef9efa415838c75fa44369bc9f` | igual |
| IC global aninhado | `3fc61d1e1c7fd5ab5f8c65c08ad8c0a5de3537f296f9d3f8d7e06c3f60e92e19` | igual |

Resultado: painel e os sete artefatos retidos do E210 foram reconstruídos byte a byte após as correções materiais do review.
