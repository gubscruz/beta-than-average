# Mosaico de Predizibilidade Condicional — rascunho de conteúdo

> Documento em desenvolvimento. Apenas E000 e E100 foram concluídos; árvore, confiança por região, otimização, validação final e review adversarial ainda não possuem resultado.

## Conceito e identidade

O Mosaico parte da hipótese de que a previsibilidade cross-sectional varia entre regiões do mercado. Uma árvore rasa deverá formar regiões interpretáveis; um Ridge ordenará os ativos; o IC/ICIR histórico fora da amostra limitará a confiança; e uma carteira long-short transformará apenas sinais sustentados em posições. O nome “Mosaico” representa regiões simples que, combinadas, descrevem onde a previsão funciona. A identidade visual do robô ainda será definida.

## Dados e modelagem

O piloto usa 503 constituintes atuais do S&P 500 e preços/volume do `yfinance` entre 2010 e julho de 2026. Após histórico mínimo, preço e liquidez, o painel contém 84.638 linhas utilizáveis. Features observadas no fechamento mensal: liquidez, volatilidade 63d, momentum 12–1 e momentum residual. A decisão ocorre após esse fechamento; a execução, na abertura seguinte; o alvo é o retorno total até a abertura do rebalanceamento posterior, neutralizado pela média transversal.

No E100, um Ridge global usa 60 meses de treino, 24 de validação, embargo de um mês entre papéis e 12 meses de teste. O alpha é escolhido pelo IC médio de Spearman na validação e o modelo é reajustado sem acessar o teste. Scores são padronizados por data. A carteira compra o decil superior e vende o inferior, com 50% bruto em cada lado e pesos iguais.

## Backtest e primeira evidência

O teste intocado cobre 96 meses, de março de 2018 a fevereiro de 2026, em oito folds anuais e 46.479 previsões.

| Métrica descritiva | E100 |
|---|---:|
| IC médio mensal | 0,035 |
| ICIR anualizado | 0,72 |
| Meses com IC positivo | 59,4% |
| Retorno bruto anualizado (aritmético) | 11,7% |
| Retorno líquido anualizado, 10 bps | 11,1% |
| Sharpe líquido, taxa zero | 1,11 |
| Drawdown líquido máximo | −12,5% |
| Turnover mensal médio | 47,3% |
| Sharpe líquido a 25 bps | 1,02 |

O sinal é promissor, mas não está estabelecido: duas das oito janelas têm IC médio negativo e o desempenho recente é mais forte. O E100 justifica ablações previamente definidas; não justifica ainda alegar robustez ou superioridade do Mosaico, pois suas regiões nem foram implementadas.

## Limitações e próximos testes

Usar constituintes atuais retroativamente cria survivorship bias; o Yahoo não garante histórico point-in-time; não há delistados, borrow ou disponibilidade histórica de shorts. As métricas acima são descritivas, sem Newey-West, bootstrap em blocos, permutação ou correção por múltiplos testes. O próximo experimento removerá uma feature por vez e testará sinais individuais nas mesmas janelas. Depois virão regiões fixas, árvore rasa, custos/risco, validação final e review adversarial obrigatório.

## Uso de IA generativa

A IA ajudou a transformar a tese em protocolo, implementar barreiras temporais, testes e rastreabilidade por hashes. As saídas foram aceitas apenas após lint, testes sintéticos e recomputação independente. Um erro concreto — módulo de carteira referenciando um arquivo ausente — foi detectado e corrigido antes do backtest. A IA acelera implementação e crítica, mas não torna a fonte point-in-time nem substitui validação estatística e revisão humana.

## Proveniência

| Afirmação | Fonte reproduzível |
|---|---|
| Dados e qualidade | `configs/E000_data_snapshot.toml` |
| Protocolo temporal | `configs/E000_contract.toml` |
| Especificação E100 | `configs/E100_ridge_global.toml` |
| Métricas e auditoria E100 | `configs/E100_result_snapshot.toml` |
