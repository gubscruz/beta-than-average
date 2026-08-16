# Mosaico: um ranking simples para o Ibovespa

> Rascunho de conteúdo. A diagramação final será feita depois. O documento final deve ser anônimo, horizontal, legível sem zoom e ter no máximo cinco páginas.

## Página 1 — A ideia

O **Mosaico** combina quatro peças de informação: liquidez, volatilidade, momentum e momentum residual. O nome vem dessas peças formando um único ranking mensal.

A hipótese é que algumas tendências continuam porque a informação não chega a todos os papéis ao mesmo tempo. O experimento mede associação preditiva. Ele não prova esse mecanismo econômico.

Um Ridge ordena as ações. A carteira compra o decil superior e vende o inferior, com pesos iguais. O robô segue uma regra: **provar o ranking simples antes de adicionar complexidade**.

![Identidade do robô Mosaico — ilustração conceitual](assets/mosaico-identidade.svg)

## Página 2 — Como o teste foi feito

A B3 forneceu a carteira atual do Ibovespa e os setores. O snapshot tem 78 papéis e referência em agosto de 2026. Portanto, o teste mede os sobreviventes atuais que têm histórico no Yahoo, não o Ibovespa histórico.

O `yfinance` forneceu preços e volume de 2010 a julho de 2026. O calendário do `^BVSP` alinhou todas as séries antes das janelas móveis. O painel final tem 185 meses consecutivos e entre 35 e 77 ativos elegíveis por mês.

O modelo observa o fechamento mensal e negocia na abertura seguinte. O walk-forward usa 60 meses de treino, 24 de validação, um mês de embargo e 12 de teste. O teste não escolhe features ou variantes. Oito janelas produziram 96 meses fora da amostra, de março de 2018 a fevereiro de 2026.

## Página 3 — O que encontramos

O IC médio foi **0,056**, calculado como a média de 96 correlações mensais de Spearman. Cada mês de teste teve entre 55 e 77 papéis. O intervalo de 95%, ajustado para dependência no tempo, foi de **0,027 a 0,084**.

| Métrica líquida | Resultado |
|---|---:|
| Retorno médio anualizado | 13,6% |
| Volatilidade anualizada | 12,2% |
| Sharpe com taxa zero | 1,12 |
| Drawdown máximo | −15,1% |
| Turnover unilateral mensal | 67,4% |

O custo central é 10 bps unilaterais sobre o valor negociado. Com 25 bps, o Sharpe caiu para 1,02. A penalidade hipotética de aluguel de 500 bps ao ano reduziu o Sharpe para 0,91.

![Desempenho líquido e drawdown — evidência empírica](assets/b3-performance.svg)

## Página 4 — O risco por trás do agregado

O IC continuou positivo quando o erro-padrão considerou a dependência no tempo (`p<0,001`). Ele também superou rankings embaralhados dentro de cada mês (`p=0,0002`). Esses diagnósticos usam a mesma amostra e não mostram o que aconteceria em outro período.

Um placebo que desloca cada série no tempo usou os 53 papéis presentes em todos os 96 meses. Ele produziu `p=0,135`. Esse número é descritivo, não um teste formal. Uma reamostragem em blocos de seis meses estimou Sharpe entre 0,42 e 1,87, mas também reutiliza os retornos observados.

A estabilidade varia. O Sharpe foi 0,36 em 2022–2023 e 2,05 em 2024–2025. A carteira teve só cinco a sete nomes por lado. O peso máximo foi 10%, o beta-alvo variou de −0,76 a 0,48 e a exposição setorial líquida chegou a 50%.

![Diagnósticos estatísticos — evidência empírica](assets/b3-inference.svg)

## Página 5 — Conclusão e uso de IA

Encontramos uma **associação transversal exploratória** entre o ranking e os retornos dos constituintes atuais. O resultado justifica continuar a pesquisa, mas não usar capital real.

O estudo ainda não mede capacidade. Custos, aluguel, spread e impacto são penalidades uniformes, sem AUM ou participação no volume. Também faltam composição histórica, delistados, setores point-in-time e atribuição a fatores.

O próximo passo é melhorar os dados e registrar uma janela futura. Um modelo mais complexo não resolve essas lacunas.

A IA estruturou o protocolo, implementou o pipeline e auxiliou a redação. Três revisores de contexto limpo tentaram refutar o resultado. Um deles encontrou datas de ações ausentes no calendário do benchmark. A correção criou 185 meses consecutivos e reduziu o IC de 0,068 para 0,056. Esse caso mostra o valor da IA como crítica, mas também por que toda saída precisa de testes, hashes e revisão humana.
