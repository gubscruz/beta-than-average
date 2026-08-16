# Mosaico de Predizibilidade Condicional

> Rascunho de conteúdo; a diagramação final será feita posteriormente. Visuais conceituais e empíricos estão identificados e possuem proveniência reproduzível.

![Identidade do robô Mosaico — ilustração conceitual](assets/mosaico-identidade.svg)

## 1. Conceito e identidade

O **Mosaico** testa a hipótese de que um ranking de retornos funciona melhor em regiões específicas do mercado. O nome representa células econômicas simples que, juntas, mostrariam onde confiar na previsão. Um Ridge ordena as ações; o IC de Spearman mede a qualidade desse ranking; ICIR com shrinkage gera confiança entre zero e um; e uma carteira long-short compra o decil superior e vende o inferior. A frase do robô — “predizer onde há evidência e saber quando não há” — também impõe uma regra: complexidade só permanece se superar o baseline.

## 2. Dados e modelagem point-in-time

O piloto usa 503 constituintes atuais do S&P 500, preços/volume do `yfinance` entre 2010 e julho de 2026 e 84.638 observações mensais elegíveis. As features são liquidez, volatilidade 63d, momentum 12–1 e momentum residual. A decisão ocorre após o fechamento mensal, a execução na abertura seguinte e o alvo termina na abertura do rebalanceamento posterior.

O protocolo final separa 60 meses de treino, 11 de seleção do alpha, embargo, 12 de calibração da confiança, novo embargo e 12 de teste. O score nunca usa labels de calibração ou teste. Oito folds produzem 96 meses de teste (mar/2018–fev/2026). Custos são cobrados sobre alterações de pesos; 10 bps por dólar negociado é o caso central.

## 3. Backtest e resultados

O primeiro Ridge global indicou sinal; nove ablações não identificaram uma feature ou remoção superior após correção de Holm. Duas das oito regiões fixas tiveram IC positivo ajustado, ambas ligadas a alta volatilidade, mas nenhuma diferiu do IC global. Quando calibrada causalmente, nenhuma estratégia regional aumentou o retorno médio: todos os deltas foram negativos e `p_Holm=1`. A hipótese condicional testada foi, portanto, **rejeitada**; o modelo retido é o Ridge global com pesos iguais.

![IC das regiões fixas — evidência empírica E200](assets/e200-regional-ic.svg)

| Métrica final, líquido a 10 bps | Ridge global aninhado |
|---|---:|
| IC mensal médio | 0,037 |
| IC HAC, p-valor / IC 95% | 0,007 / [0,010; 0,065] |
| Retorno anualizado aritmético | 10,7% |
| Volatilidade anualizada | 9,8% |
| Sharpe, taxa zero | 1,09 |
| Drawdown máximo | −9,2% |
| Turnover mensal | 44,7% |
| Expected shortfall mensal 5% | −4,5% |

![Comparação das carteiras — evidência empírica E210](assets/e210-performance.svg)

Neutralizar setor e beta com limite de 2% foi inviável em 28 de 96 meses. Manter caixa nesses meses reduziu o Sharpe para 0,67 e o retorno médio em 0,58% ao mês (`p_HAC=0,002`). O otimizador mais complexo foi descartado pelo portão pré-definido.

## 4. Robustez e limites da evidência

O bootstrap em blocos de seis meses (10.000 amostras) estimou IC 95% do Sharpe em `[0,57; 1,70]` e do retorno anualizado em `[5,3%; 16,6%]`. Em 5.000 permutações transversais, nenhum resultado alcançou o IC observado (`p=0,0002`, com correção finita). O sinal foi positivo nos quatro subperíodos completos de dois anos e permaneceu com Sharpe 1,01 a 25 bps, 0,84 com borrow de 500 bps/ano e 1,13 com rebalanceamento trimestral.

![Sensibilidade a custos e borrow — evidência empírica E500](assets/e500-robustness.svg)

A evidência não é conclusiva. Após 16 tentativas assumidas, a probabilidade do Deflated Sharpe é 91,3%, abaixo de 95%. Apenas Industrials apresenta IC setorial positivo após Holm. O baseline é neutro financeiramente, mas tem beta médio 0,19 e exposição setorial absoluta média máxima de 10,0%. Sobretudo, aplicar constituintes atuais ao passado cria **survivorship bias**; resampling não corrige esse problema. O Yahoo também não garante histórico point-in-time, e borrow/short availability são apenas sensibilidades paramétricas.

## 5. Conclusão e uso de IA generativa

Há evidência exploratória de que quatro sinais simples de preço/volume produzem ranking global fora da amostra. Não há evidência de que as grades, o shrinkage ou o controle de risco testados melhorem esse baseline. Assim, o principal resultado do Mosaico é negativo e útil: a previsibilidade condicional proposta não foi validada, e o Ridge global simples permanece como referência de pesquisa — não como estratégia pronta para capital real. Uma conclusão final exigiria universo histórico sem sobrevivência, delistados e borrow observável.

A IA ajudou a estruturar hipóteses falsificáveis, implementar testes temporais, gerar código e visuais e registrar hashes. Todas as saídas foram verificadas por 49 testes, lint, recomputações e reconstrução byte a byte. Erros concretos foram corrigidos antes de aceitar resultados: arquivo de carteira ausente, pareamento incorreto de datas, merge setorial duplicado e solver lento em problemas inviáveis. IA acelerou o trabalho, mas não substituiu dados point-in-time, inferência ou review adversarial.

### Proveniência

| Evidência | Fonte |
|---|---|
| Dados e protocolo | `configs/E000_data_snapshot.toml`, `configs/E000_contract.toml` |
| Ridge e ablações | `configs/E100_result_snapshot.toml`, `configs/E110_result_snapshot.toml` |
| Regiões e confiança | `configs/E200_result_snapshot.toml`, `configs/E210_result_snapshot.toml` |
| Risco e validação | `configs/E410_result_snapshot.toml`, `configs/E500_result_snapshot.toml` |
| Visuais | `docs/assets/report-figures.manifest.json` |
