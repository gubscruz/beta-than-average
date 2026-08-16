# Mosaico de Predizibilidade Condicional

> Rascunho de conteúdo; a diagramação final será feita posteriormente. Visuais conceituais e empíricos têm proveniência reproduzível.

![Identidade do robô Mosaico — ilustração conceitual](assets/mosaico-identidade.svg)

## 1. Conceito, ineficiência e identidade

O **Mosaico** testa se um ranking de retornos funciona melhor em regiões simples do mercado. O nome representa células econômicas que, juntas, mostrariam onde confiar na previsão. A hipótese ex ante é que menor liquidez e atenção tornam a incorporação de informação mais lenta; momentum e momentum residual capturam continuidade, enquanto volatilidade pode distinguir ambientes em que esse mecanismo muda. Isso é uma explicação proposta, não uma atribuição comprovada pelos resultados.

Um Ridge ordena as ações; IC de Spearman mede o ranking; ICIR com shrinkage gera confiança entre zero e um; e a carteira compra o decil superior e vende o inferior. A frase do robô — “predizer onde há evidência e saber quando não há” — impõe o portão: complexidade só permanece se superar pesos iguais.

## 2. Dados e modelagem causal

O piloto usa 503 constituintes do S&P 500 observados em 2026, preços/volume do `yfinance` entre 2010 e julho de 2026 e 84.469 linhas mensais elegíveis. As features são liquidez, volatilidade 63d, momentum 12–1 e momentum residual. A decisão ocorre no fechamento mensal, a execução na abertura seguinte e o alvo termina na abertura posterior.

O walk-forward separa 60 meses de treino, 11 de seleção de alpha, embargo, 12 de calibração da confiança, novo embargo e 12 de teste. O score nunca usa labels futuros; oito folds geram 96 meses de previsões algoritmicamente fora da amostra (mar/2018–fev/2026). Contudo, esse período foi reutilizado nas decisões de pesquisa posteriores e não é uma confirmação científica intocada. A composição e os setores atuais aplicados retrospectivamente também impedem chamar a base inteira de point-in-time.

## 3. Backtest e resultados

O Ridge global indicou sinal. Oito ablações, além do modelo completo, não identificaram contribuição individual superior após Holm. Duas das oito regiões fixas tiveram IC positivo ajustado, ambas com alta volatilidade, mas nenhuma diferiu do IC global. Calibradas causalmente, as quatro carteiras regionais não elevaram o retorno médio (`p_Holm=1`); os intervalos ainda permitem efeitos pequenos. Assim, a camada condicional **não foi validada nas grades e no shrinkage testados**; o Ridge global com pesos iguais foi retido pelo portão operacional.

![IC das regiões fixas — evidência empírica E200](assets/e200-regional-ic.svg)

| Métrica final, líquido a 10 bps | Ridge global aninhado |
|---|---:|
| IC mensal médio; p-HAC; IC 95% | 0,037; 0,007; [0,010; 0,064] |
| Retorno / volatilidade anualizados | 10,9% / 9,6% |
| Sharpe; drawdown máximo | 1,14; −8,5% |
| Turnover mensal; ES mensal 5% | 50,6%; −4,1% |

![Comparação das carteiras — evidência empírica E210](assets/e210-performance.svg)

Custos usam deriva pós-retorno e são cobrados sobre as ordens efetivas. A neutralidade estrita de setor e beta com limite de 2% foi inviável em 25 de 96 meses. Caixa nesses meses reduziu o Sharpe a 0,78 e o retorno médio em 0,56% ao mês (`p_HAC=0,003`); o otimizador seguinte foi descartado pelo portão congelado.

## 4. Robustez e limites

O bootstrap em blocos de seis meses (10.000 amostras) deu IC 95% de `[0,62; 1,73]` para Sharpe e `[5,7%; 16,8%]` para retorno anualizado. A permutação transversal simplificada produziu `p=0,0002`, mas destrói dependência temporal; um teste mais conservador com todos os 95 deslocamentos circulares deu `p=0,0521`. Quatro blocos de calendário até 2025 foram positivos: o primeiro tem 22 meses e três têm 24.

![Sensibilidade a tarifas uniformes — evidência empírica E500](assets/e500-robustness.svg)

O Sharpe fica em 1,05 a 25 bps, 0,88 com borrow uniforme de 500 bps/ano e 1,16 no rebalanceamento trimestral com deriva. São tarifas hipotéticas: capacidade, impacto, spread por ativo, locate e hard-to-borrow não foram estimados. Com 16 trilhas correlacionadas inventariadas, o Deflated Sharpe é 94,0%, abaixo de 95% e sensível à contagem (97,1% para 8; 79,6% para 100).

A origem do retorno permanece não identificada. Apenas Industrials tem IC setorial positivo após Holm; o IC é significativo somente na metade menos líquida. O beta de rebalanceamento varia de −0,39 a 0,60 (média 0,20), e a exposição setorial absoluta chega a 22,4%. Universo estático, setores atuais retrospectivos, ausência de delistados e limitações do Yahoo criam survivorship/look-ahead que resampling não corrige.

## 5. Conclusão e uso de IA generativa

Há evidência exploratória de ranking global por um Ridge construído com quatro variáveis; não há confirmação independente nem atribuição fatorial. As regiões, o shrinkage e o controle estrito testados não melhoraram o retorno médio. O resultado central do Mosaico é, portanto, negativo e útil: a previsibilidade condicional proposta não foi validada, enquanto o baseline permanece referência de pesquisa — não estratégia pronta para capital real. Evidência final exigiria universo e setores históricos, delistings, fatores, borrow observável e dados futuros pré-registrados.

A IA estruturou hipóteses, implementou testes, gerou visuais e auxiliou a redação. O processo passou por 56 testes, lint, recomputações e três revisores de contexto limpo. O review encontrou `adjusted close` implementado incorretamente na elegibilidade e turnover sem deriva; ambos foram corrigidos, E100–E500 reexecutados e o painel mais sete artefatos E210 reconstruídos byte a byte. A IA acelerou o trabalho, mas não substituiu dados point-in-time, julgamento estatístico ou revisão adversarial.

### Proveniência

| Evidência | Fonte |
|---|---|
| Dados e protocolo | `configs/E000_data_snapshot.toml`, `configs/E000_contract.toml` |
| Experimentos e tentativas | `configs/experiment_registry.toml`, `configs/*_result_snapshot.toml` |
| Review e respostas | `docs/review/E550/` |
| Visuais | `docs/assets/report-figures.manifest.json` |
