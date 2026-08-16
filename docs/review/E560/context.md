# E560 — contexto da revisão adversarial B3

> Snapshot histórico entregue aos revisores antes das correções. Os valores aceitos após a revisão estão em `sintese-e-respostas.md` e `reproduction-log.md`.

## Escopo

Esta revisão cobre apenas a rodada B3. O piloto anterior dos Estados Unidos está arquivado em `docs/review/E550/`.

## Afirmação principal sob revisão

O Mosaico apresentou IC médio positivo e retorno líquido no teste walk-forward, mas ainda não está confirmado. O teste temporal não rejeitou o acaso, e o universo atual tem viés de sobrevivência.

## Protocolo

- Universo: 78 papéis da carteira atual do Ibovespa.
- Fonte do universo e setores: B3.
- Preços e volume: `yfinance` 1.6.0.
- Período bruto: janeiro de 2010 a julho de 2026.
- Teste walk-forward: 60 meses, de setembro de 2020 a agosto de 2025.
- Modelo: Ridge global com quatro sinais.
- Carteira: decil superior contra decil inferior, com pesos iguais.
- Caso central: 10 bps sobre o valor negociado.

## Resultados apresentados

- IC médio: 0,0684.
- Newey-West do IC: `p=0,00025`.
- Permutação transversal: `p=0,00020`.
- Deslocamento circular no tempo: `p=0,20`.
- Sharpe líquido central: 1,26.
- Drawdown máximo: −12,1%.
- Deflated Sharpe: 89,2% com nove tentativas assumidas.

## Fontes mínimas

- `AGENTS.md`
- `PLAN.md`
- `docs/Diretrizes Relatório FInal.md`
- `docs/Relatório Final.md`
- `configs/E000_contract.toml`
- `configs/E000_data_snapshot.toml`
- `configs/E100_ridge_global.toml`
- `configs/E110_ridge_ablation.toml`
- `configs/E500_final_validation.toml`
- `configs/*_result_snapshot.toml`
- `reports/experiments/E100_ridge_global/`
- `reports/experiments/E110_ridge_ablation/`
- `reports/experiments/E500_final_validation/`

Os revisores receberam contexto limpo e acesso somente leitura. Eles não editaram o repositório.
