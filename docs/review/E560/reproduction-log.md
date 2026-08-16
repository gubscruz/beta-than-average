# E560 — Log de reprodução

## Estado aceito

- Revisão do código da execução: `5fcc0b79ec273b740351892f9e914eed56d6005b`.
- Painel: SHA-256 `54150fa0a6c28a66b6605fb04ab9173ae06fed24ef25ddc2d3d6a4ffa0d91b55`.
- Configuração E100: SHA-256 `4e7738a8a8ef156bee1beda3a565f5ac707c71fa92fc53b84c220b7b046be793`.
- Configuração E110: SHA-256 `09684291f84e9ff5bde27c40a2f7d7f43c1b0d77b128ac4c49d327731496dfe2`.
- Configuração E500: SHA-256 `bd0cd095cd336554be76b50fd6e5e653e0b682b39f419200357dc5ec5ecbc2c8`.

## Sequência

```text
uv run beta-than-average build-features
uv run beta-than-average run-e100
uv run beta-than-average run-e110
uv run beta-than-average run-e500
uv run beta-than-average build-report-figures
uv run pytest
uv run ruff check .
```

## Resultado reproduzido

- 15.366 linhas no painel; 11.010 utilizáveis para treino.
- 185 meses consecutivos entre janeiro de 2011 e maio de 2026.
- Oito folds e 96 meses de teste, de março de 2018 a fevereiro de 2026.
- IC médio de 0,0555 e Sharpe líquido de 1,116 com custo de 10 bps.
- Placebo temporal balanceado com 53 símbolos e `p=0,1354`.

Os snapshots versionados em `configs/` contêm os números completos. Arquivos anteriores à emenda E001 foram substituídos e não são evidência aceita.
