# E400–E420 — custos, risco e construção da carteira

## Pergunta e protocolo

Este bloco testa se uma construção de carteira mais sofisticada monetiza melhor o mesmo
alpha do `E300/E310`. Ridge, árvore, folhas elegíveis e confiança permanecem congelados.
O alpha é `score Ridge × confiança da folha`; somente ativos em folhas com confiança
positiva e liquidez padronizada acima de −2 entram nas caudas.

As três variantes usam o mesmo teste walk-forward de 67 meses:

- `E400`: D10–D1 aproximado, pesos iguais e neutralidade financeira;
- `E410`: mesmos lados, covariância Ledoit–Wolf causal e minimização de risco;
- `E420`: mesmos lados e objetivo alpha − risco − turnover.

A covariância usa até 36 retornos mensais passados. Uma observação entra somente quando
`label_end_date <= decision_date`; ativos com menos de 12 observações recebem variância
conservadora e correlação zero. O teste automatizado substitui todos os retornos ainda
desconhecidos por extremos e exige matriz e pesos idênticos.

## Custos e restrições

O cenário primário cobra 10 bps por unidade de turnover e borrow genérico de 300 bps ao
ano sobre shorts em ações. Há cenários congelados otimista, estressado e severo. Esses
valores são hipóteses, não séries históricas observadas.

E410/E420 limitam peso por ação, exposição por folha e turnover. Como as caudas pequenas
frequentemente têm betas sem sobreposição, beta zero não pode ser obtido apenas
redistribuindo seus pesos. A implementação final aplica um overlay do índice de mercado e
uma posição compensatória de caixa: beta e exposição financeira finais ficam zerados,
enquanto o gross de instrumentos de risco permanece limitado. O índice é proxy de
backtest; uma implantação exigiria futuro/ETF negociável, custos de rolagem e margem.

A primeira execução, que tentou zerar beta somente nas ações, gerou 30 fallbacks em 67
meses. Isso revelou inviabilidade estrutural e motivou o overlay — não houve escolha de
parâmetros por retorno. Na versão final, E410 teve quatro fallbacks e E420 seis; todos
estão preservados nos artefatos. Limites por folha precisaram ser relaxados em parte da
amostra e essa frequência também é reportada.

## Resultado fora da amostra

Resultados líquidos no cenário primário:

| Carteira | Retorno anualizado | Volatilidade | Sharpe | Max drawdown | Turnover mensal |
|---|---:|---:|---:|---:|---:|
| E400 — pesos iguais | 12,55% | 29,05% | 0,556 | −35,83% | 1,77 |
| E410 — controle de risco | 8,67% | 24,00% | 0,468 | −37,95% | 1,92 |
| E420 — otimizada | 7,65% | 24,33% | 0,426 | −33,19% | 1,57 |

O controle de risco reduziu a volatilidade em aproximadamente cinco pontos percentuais,
e E420 reduziu turnover e drawdown. Contudo, ambos sacrificaram retorno demais e tiveram
Sharpe inferior ao baseline. No cenário estressado, os retornos anualizados foram 5,83%,
2,37% e 2,08%; no cenário severo, as três versões ficaram negativas.

## Decisão

`E410` e `E420` **não passam o portão de promoção**: a otimização não melhorou o perfil
líquido de risco medido por Sharpe e não será apresentada como carteira principal. O
`E400` permanece como especificação principal por parcimônia; E410/E420 são ablações que
mostram redução de volatilidade, mas não criação de valor incremental.

Esta conclusão ainda é de pesquisa. O universo é ex post, Yahoo não oferece histórico
auditável de aluguel ou setor point-in-time, o hedge é uma proxy de índice e momentum foi
selecionado depois de diagnósticos no mesmo período. `E500` deve aplicar inferência,
robustez e correção pelo histórico de variantes antes de qualquer alegação final.

## Artefatos reproduzíveis

```powershell
python -m mosaico.cli run-portfolios --portfolio-config configs/E400_420_portfolio_construction.yaml
```

O comando grava retornos, pesos, custos, exposições, diagnósticos da covariância,
relaxamentos, tabela de performance e três figuras em `reports/artifacts/E400_*`,
`E410_*` e `E420_*`.
