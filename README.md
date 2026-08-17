# Mosaico

O Mosaico é uma estratégia mensal para ações do Ibovespa. Ela combina quatro sinais de preço e volume para ordenar os papéis. A carteira compra o decil com maior score e vende o decil com menor score, com pesos iguais nos dois lados.

O projeto responde a uma pergunta direta: esses sinais conseguem ordenar os retornos do mês seguinte fora da amostra?

## Estado atual

A rodada da B3 foi executada com 78 constituintes atuais do Ibovespa. O teste walk-forward contém 96 meses, entre março de 2018 e fevereiro de 2026.

O IC médio foi 0,056. A carteira líquida de 10 bps unilaterais sobre o valor negociado teve Sharpe de 1,12 e drawdown máximo de −15,1%. O placebo temporal balanceado produziu `p=0,135`, e o universo atual cria viés de sobrevivência.

Por isso, o resultado tem status **exploratório**. O próximo ganho de credibilidade virá de melhores dados, não de um modelo mais complexo.

## Método

| Etapa | Regra |
|---|---|
| Universo | Snapshot atual do Ibovespa fornecido pela B3 |
| Dados | Preços e volume do `yfinance`; benchmark `^BVSP` |
| Liquidez | Log da mediana de preço negociado × volume em 20 sessões |
| Volatilidade | Desvio-padrão dos retornos em 63 sessões |
| Momentum | Retorno entre 252 e 21 sessões anteriores |
| Momentum residual | Momentum menos beta passado × momentum do Ibovespa |
| Modelo | Ridge com score padronizado a cada mês |
| Carteira | Long no decil superior e short no inferior, com pesos iguais |
| Custos | 5, 10 e 25 bps unilaterais sobre o valor negociado; 10 bps é o caso central |

A observação ocorre no fechamento do último pregão do mês. A execução ocorre na abertura do pregão seguinte. O alvo termina na abertura do rebalanceamento posterior.

O walk-forward usa 60 meses de treino, 24 de validação, um mês de embargo e 12 de teste. O modelo escolhe o alpha do Ridge apenas na validação. Meses de teste não escolhem features ou variantes.

## Como ler os resultados

Os diagnósticos transversais apoiam o sinal. O IC tem `p_HAC<0,001`, e a permutação transversal tem `p=0,00020`. Esses testes são condicionais à amostra. Um placebo temporal balanceado não mostrou a mesma força (`p=0,135`) e não deve ser lido como teste formal.

O bootstrap em blocos estima um intervalo condicional de 5,2% a 21,4% para o retorno médio anualizado. O intervalo do Sharpe vai de 0,42 a 1,87. Ele reamostra os 96 retornos observados e não repete treino ou seleção.

As oito ablações servem apenas para explicar o modelo fixo. Nenhuma melhorou o retorno líquido de forma significativa após a correção de Holm. As camadas condicionais, árvores e otimização ficaram fora desta rodada.

## Limitações

- A composição atual do Ibovespa foi aplicada a todo o passado. Isso causa viés de sobrevivência.
- Os setores atuais da B3 também foram aplicados retrospectivamente.
- O `yfinance` pode revisar séries e não garante dados point-in-time.
- Custos, aluguel, spread e impacto de mercado são sensibilidades, não observações por ativo.
- O período de teste tem 96 meses e foi analisado durante a pesquisa.
- A carteira tem cinco a sete nomes por lado, peso-alvo de até 10% e exposição setorial líquida de até 50%.

## Documentação

| Arquivo | Conteúdo |
|---|---|
| [`PLAN.md`](PLAN.md) | Plano de pesquisa, implementação, relatório e revisão |
| [`docs/mosaico_predizibilidade_condicional.md`](docs/mosaico_predizibilidade_condicional.md) | Arquitetura conceitual completa do Mosaico |
| [`docs/Estudo.md`](docs/Estudo.md) | Hipótese e desenho metodológico |
| [`docs/Relatório Final.md`](docs/Relatório%20Final.md) | Roteiro textual sincronizado com a versão diagramada |
| [`docs/latex/main.tex`](docs/latex/main.tex) | Versão diagramada em cinco páginas, pronta para gerar o PDF |
| [`docs/Diretrizes Relatório FInal.md`](docs/Diretrizes%20Relatório%20FInal.md) | Regras oficiais da entrega |
| [`docs/Registro de IA.md`](docs/Registro%20de%20IA.md) | Uso, valor e limites da IA no projeto |
| [`configs/E000_contract.toml`](configs/E000_contract.toml) | Protocolo e emenda de calendário gerada pelo review E560 |
| [`configs/E000_data_snapshot.toml`](configs/E000_data_snapshot.toml) | Versões, cobertura e hashes dos dados |
| [`configs/E500_result_snapshot.toml`](configs/E500_result_snapshot.toml) | Resultado consolidado e testes de robustez |

`CLAUDE.md` é apenas um symlink para `AGENTS.md`. Edite `AGENTS.md`, nunca o link.

## Reprodução

Instale o ambiente e valide o repositório:

```bash
uv sync --all-groups
uv run pytest
uv run ruff check .
uv run python -m beta_than_average check-contract configs/E000_contract.toml
```

Crie o universo e baixe os dados:

```bash
uv run python -m beta_than_average snapshot-ibovespa \
  --output data/raw/universes/ibovespa_YYYY-MM-DD.csv \
  --as-of YYYY-MM-DD

uv run python -m beta_than_average download-prices \
  --universe data/raw/universes/ibovespa_YYYY-MM-DD.csv \
  --output data/raw/yfinance/ibovespa.csv.gz \
  --start 2010-01-01 --end YYYY-MM-DD

uv run python -m beta_than_average download-prices \
  --universe configs/benchmark_symbols.csv \
  --output data/raw/yfinance/ibov.csv.gz \
  --start 2010-01-01 --end YYYY-MM-DD --batch-size 1
```

Construa o painel e execute a rodada simples:

```bash
uv run python -m beta_than_average build-monthly-panel \
  --prices data/raw/yfinance/ibovespa.csv.gz \
  --benchmark data/raw/yfinance/ibov.csv.gz \
  --universe data/raw/universes/ibovespa_YYYY-MM-DD.csv \
  --config configs/features_v0.toml \
  --output data/processed/monthly_model_panel_v0.csv.gz

uv run python -m beta_than_average run-e100 \
  --panel data/processed/monthly_model_panel_v0.csv.gz \
  --config configs/E100_ridge_global.toml \
  --output-dir reports/experiments/E100_ridge_global

uv run python -m beta_than_average run-e110 \
  --panel data/processed/monthly_model_panel_v0.csv.gz \
  --config configs/E110_ridge_ablation.toml \
  --output-dir reports/experiments/E110_ridge_ablation

uv run python -m beta_than_average run-e500 \
  --config configs/E500_final_validation.toml \
  --output-dir reports/experiments/E500_final_validation
```

Os dados e relatórios de execução não são versionados. Os arquivos TOML registram os hashes e os resultados aceitos.

## Convenção de commits

Use apenas o formato abaixo, sem escopo:

```text
<type>: <short description>
```
