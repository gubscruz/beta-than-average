# E000 — Contrato experimental e de causalidade

## Status

Implementado e validado em 15 de agosto de 2026. Este contrato congela o primeiro
MVP antes da avaliação da árvore ou da otimização. A configuração executável é
`configs/E000_contract.yaml`.

## Escopo e limitações conhecidas

- Mercado: ações brasileiras negociadas na B3.
- Fonte de pesquisa: Yahoo Finance via `yfinance`, com preços ajustados.
- Período solicitado: 01/01/2012 a 31/12/2025.
- Frequência: mensal.
- Universo candidato: 63 símbolos congelados antes do primeiro backtest.
- Universo efetivamente baixado: 51 símbolos; 12 indisponibilidades estão registradas
  em `data/processed/data_quality.json`.
- A lista candidata foi formada ex post e não reproduz a composição histórica do
  IBRX. O MVP, portanto, contém survivorship/selection bias e não deve ser apresentado
  como simulação institucional livre de viés.
- Yahoo Finance não é uma base point-in-time auditável. O pipeline garante causalidade
  das transformações sobre os dados recebidos, mas não consegue impedir revisões feitas
  pela própria fonte.
- Earnings-to-Price permanece desabilitado até existir uma base CVM com datas de
  publicação confiáveis.

## Relógio de cada observação

Para cada par `(decision_date, asset)`:

1. `information_cutoff`: fechamento da última sessão do mês;
2. `source_max_timestamp`: maior timestamp admitido nas features, sempre menor ou
   igual ao cutoff;
3. `execution_date`: abertura da primeira sessão posterior ao cutoff;
4. `label_end_date`: abertura da primeira sessão posterior ao fechamento do mês
   seguinte.

O label é o retorno da abertura de execução à abertura final, residualizado pelo beta
estimado apenas com retornos conhecidos no cutoff:

$$
y_{i,t+1}=r_{i,t+1}-\widehat\beta_{i,t}r_{m,t+1}.
$$

## Dicionário de features v0

| Feature | Definição | Informação máxima |
|---|---|---|
| `volatility_63d` | Desvio-padrão de 63 retornos diários, anualizado | Cutoff |
| `beta_252d` | Covariância com Ibovespa dividida pela variância do índice em 252 pregões | Cutoff |
| `residual_momentum_12_1` | Retorno residual composto em 252 pregões, excluindo os 21 mais recentes | Cutoff − 21 pregões no termo de momentum |
| `log_median_traded_value_63d` | Log de `1 + mediana(preço × volume)` em 63 pregões | Cutoff |

Após a seleção contemporânea por histórico, preço e liquidez, as três features do
Ridge são winsorizadas nos percentis 1% e 99% e padronizadas dentro de cada data. A
transformação de uma data nunca é ajustada com outra data.

## Walk-forward

- Treino móvel: 60 meses.
- Embargo de realização do label: 1 mês.
- Validação: 24 meses.
- Novo embargo: 1 mês.
- Teste: 1 mês, avançando mensalmente.
- Ridge global: `alpha=10`, congelado antes do teste.

Os embargos garantem que o último retorno usado em treino ou validação já esteja
completamente realizado antes do início da janela seguinte.

## Benchmark E100

- Ranking: score previsto pelo Ridge, padronizado transversalmente.
- Long: 10% superiores, pesos iguais e soma dos pesos igual a `+1`.
- Short: 10% inferiores, pesos iguais e soma dos pesos igual a `−1`.
- Exposição bruta: 2; exposição financeira líquida: 0.
- Custo linear: 10 bps por unidade de turnover.
- Nesta etapa não são impostas neutralidades exatas de beta ou setor.

## Testes de aceite

O contrato automatizado verifica:

1. rejeição de uma feature sintética com timestamp posterior ao cutoff;
2. invariância das features históricas quando dados futuros são anexados;
3. isolamento temporal da winsorização e do Z-score transversal;
4. separação e embargo entre treino, validação e teste;
5. bloqueio de E/P sem fonte fundamental point-in-time;
6. neutralidade financeira e exposição bruta do D10–D1.

Resultado da execução: **6 testes aprovados**, Ruff sem violações e mypy sem erros.
