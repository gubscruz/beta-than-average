# Mosaico

O Mosaico é uma estratégia mensal para ações do Ibovespa. A ideia é dividir o mercado em regiões nas quais os mesmos sinais podem se comportar de forma diferente. Nesta implementação, os dados disponíveis permitiram definir quatro regiões por liquidez e volatilidade. Cada região ajusta seu próprio Ridge; IC e ICIR medem a qualidade e a estabilidade do ranking antes da carteira long-short.

O projeto pergunta se a previsibilidade muda entre regiões e se um filtro de confiança baseado no ICIR acrescenta valor a um Ridge global.

## Estado atual

A rodada da B3 usa 78 constituintes atuais do Ibovespa e 96 meses de teste, entre março de 2018 e fevereiro de 2026. As três estratégias foram comparadas no mesmo calendário, carteira e custos:

| Estratégia | Retorno anual | Sharpe líquido | Drawdown |
|---|---:|---:|---:|
| Ridge global comparável | 14,3% | 1,14 | −17,1% |
| Ridge por folha | 2,7% | 0,25 | −25,7% |
| Ridge por folha × confiança | 12,7% | 0,82 | −19,1% |

Nas quatro regiões testadas de liquidez e volatilidade, o Ridge por folha foi inferior ao controle. A confiança recuperou boa parte da perda, mas não superou o global: diferença de −1,6 ponto percentual ao ano, `p=0,750`. O IC condicional foi 0,056 em 81 meses estimáveis. Outras definições de região podem produzir resultados diferentes, mas não foram avaliadas. O placebo temporal não pôde ser calculado, e o universo atual cria viés de sobrevivência.

O resultado tem status **exploratório** e não sustenta uso de capital real.

## Método

| Etapa | Regra |
|---|---|
| Universo | Snapshot atual do Ibovespa fornecido pela B3 |
| Dados | Preços e volume do `yfinance`; benchmark `^BVSP` |
| Liquidez | Log da mediana de preço negociado × volume em 20 sessões |
| Volatilidade | Desvio-padrão dos retornos em 63 sessões |
| Momentum | Retorno entre 252 e 21 sessões anteriores |
| Momentum residual | Momentum menos beta passado × momentum do Ibovespa |
| Regiões | Árvore fixa: liquidez e depois volatilidade, ambas pela mediana mensal |
| Modelo | Um Ridge independente por folha; score padronizado dentro da folha |
| Confiança | IC mensal por folha; ICIR com shrinkage para zero e corte entre 0 e 1 |
| Carteira | Long no decil superior com +50% e short no inferior com −50%; pesos iguais dentro de cada lado |
| Custos | 5, 10 e 25 bps unilaterais sobre o valor negociado; 10 bps é o caso central |

A observação ocorre no fechamento do último pregão do mês. A execução ocorre na abertura do pregão seguinte. O alvo termina na abertura do rebalanceamento posterior.

O walk-forward usa 60 meses de treino, 11 de seleção do alpha, 12 de calibração do ICIR e 12 de teste. Um mês de embargo separa cada papel. Meses de teste não escolhem folhas, features, penalizações ou parâmetros de confiança.

## Como ler os resultados

Os diagnósticos transversais apoiam o alpha condicional: IC `p_HAC=0,00043` e permutação `p=0,00060`, ambos em 81 meses com ao menos 20 ativos confiáveis. Eles não testam persistência temporal. O placebo circular não foi estimável porque a elegibilidade variável não deixou três símbolos balanceados.

O bootstrap em blocos estima intervalo condicional de 2,7% a 22,4% para o retorno médio anualizado e de 0,16 a 1,56 para o Sharpe. Ele reamostra os 96 retornos observados e não repete treino ou seleção.

O Deflated Sharpe é 0,78 sob 11 tentativas independentes assumidas e 0,55 sob 50. É um diagnóstico de sensibilidade, não probabilidade de validade.

## Limitações

- A composição atual do Ibovespa foi aplicada a todo o passado. Isso causa viés de sobrevivência.
- Os setores atuais da B3 também foram aplicados retrospectivamente.
- O `yfinance` pode revisar séries e não garante dados point-in-time.
- Custos, aluguel, spread e impacto de mercado são sensibilidades, não observações por ativo.
- O período de teste tem 96 meses e foi analisado durante a pesquisa.
- A carteira condicional fica em caixa em quatro meses e chega a um nome por lado em onze meses.
- O peso máximo por ativo é 50%; não há neutralidade de beta, setor ou fatores.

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
| [`configs/E220_result_snapshot.toml`](configs/E220_result_snapshot.toml) | Comparação global, folha e folha × confiança |
| [`configs/E520_result_snapshot.toml`](configs/E520_result_snapshot.toml) | Inferência, robustez e limites da estratégia condicional |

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

Construa o painel e execute a rodada:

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

uv run python -m beta_than_average run-e220 \
  --panel data/processed/monthly_model_panel_v0.csv.gz \
  --config configs/E220_leaf_ridge_confidence.toml \
  --output-dir reports/experiments/E220_leaf_ridge_confidence

uv run python -m beta_than_average run-e520 \
  --config configs/E520_conditional_validation.toml \
  --output-dir reports/experiments/E520_conditional_validation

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
