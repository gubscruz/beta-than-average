# Mosaico de Predizibilidade Condicional

> Roteiro textual da versão final em `docs/latex/main.tex`. O PDF é anônimo, horizontal, legível sem zoom e tem cinco páginas.

## Página 1 — Tese, identidade e veredito

O mercado não é igualmente previsível em todas as regiões. O **Mosaico** divide as ações em grupos e mede se o ranking funciona de forma estável. O nome representa essas regiões como peças de uma decisão.

O teste encontrou associação preditiva fora da amostra, mas a camada condicional **não superou um Ridge global comparável**. Esse resultado misto é a conclusão central do estudo.

![Identidade do robô Mosaico — ilustração conceitual](assets/mosaico-identidade.svg)

## Página 2 — Como a estratégia decide

Uma árvore fixa separa as ações pela mediana mensal de liquidez e, dentro de cada ramo, pela mediana de volatilidade. As quatro folhas balanceadas ajustam Ridges próprios com liquidez, volatilidade, momentum e momentum residual.

O **IC** é a correlação de Spearman entre score e retorno posterior na folha: mede a ordenação mensal. O **ICIR** compara o IC médio com sua variabilidade. A média é reduzida em direção a zero para conter histórias curtas.

Somente ICs observáveis entram no cálculo. O ICIR ajustado vira um multiplicador entre zero e um, não uma probabilidade. O alpha é:

$$\alpha_{i,t}=z(Score^{Ridge}_{i,t}\mid folha)\times confiança_{folha,t}$$

Confiança zero exclui o ativo. A carteira compra e vende os decis extremos restantes com pesos iguais e exposição líquida zero.

## Página 3 — Dados e teste temporal

O universo contém 78 constituintes atuais do Ibovespa. A B3 forneceu composição e setores; o `yfinance`, preços e volume desde 2010; o `^BVSP`, o benchmark. Os filtros exigem 252 sessões, preço de R$ 2 e mediana negociada de R$ 5 milhões.

Cada janela usa 60 meses de treino, 11 de seleção, 12 de calibração do ICIR e 12 de teste, separados por embargos mensais. O modelo observa o último fechamento e negocia na abertura seguinte. Oito janelas produziram 96 retornos de março de 2018 a fevereiro de 2026.

As estratégias usam o mesmo calendário, carteira e custos de 10 bps por valor negociado. Constituintes e setores atuais aplicados ao passado tornam a evidência exploratória e enviesada por sobrevivência e classificação.

## Página 4 — Resultado incremental

| Estratégia | IC médio | Retorno anual | Volatilidade | Sharpe | Drawdown | Valor negociado/mês |
|---|---:|---:|---:|---:|---:|---:|
| Ridge global | 0,058 | 14,3% | 12,5% | 1,14 | −17,1% | 64,5% |
| Ridge por folha | 0,035 | 2,7% | 11,1% | 0,25 | −25,7% | 99,2% |
| Folha × confiança | 0,056 | 12,7% | 15,6% | 0,82 | −19,1% | 101,7% |

![Comparação das três estratégias — evidência empírica](assets/b3-conditional-comparison.svg)

Separar os modelos por folha reduziu o retorno em 11,5 pontos percentuais ao ano frente ao global (`p_Holm<0,001`). A confiança recuperou boa parte da perda, mas terminou 1,6 ponto abaixo do global; a diferença não foi detectável (`p=0,750`) e não demonstra equivalência.

O alpha condicional teve IC de 0,056 em 81 meses estimáveis, com intervalo HAC de 0,025 a 0,087. Somente a folha de baixa liquidez e alta volatilidade teve IC positivo após Holm. Isso indica heterogeneidade, mas não prova que quatro modelos monetizam melhor o sinal.

## Página 5 — Robustez, limites e uso de IA

A 25 bps, o Sharpe caiu para 0,70; com aluguel uniforme de 500 bps ao ano, aplicado separadamente, para 0,66. O bootstrap em blocos deu Sharpe de 0,16 a 1,56 sem repetir treino ou seleção. O Deflated Sharpe foi 0,78 com 11 tentativas assumidas e 0,55 com 50. A permutação deu `p=0,0006`; o placebo temporal não foi estimável.

A estratégia ficou em caixa em quatro meses e teve um nome por lado em onze. O peso máximo chegou a 50%; beta, de −0,69 a 0,29; setor líquido, a 50%. Capacidade, impacto, aluguel por ativo, fatores e composição histórica não foram medidos.

**Conclusão:** o Mosaico encontrou um ranking condicional exploratório, mas não demonstrou valor incremental contra o controle global nem robustez suficiente para capital real.

A IA transformou a tese em protocolo, código, testes e comunicação. Revisores com contexto limpo encontraram erros de calendário, um filtro ligado ao retorno futuro e inconsistências de amostra. As correções mudaram resultados e reforçaram o papel correto da IA: acelerar implementação e crítica, sem substituir dados adequados, estatística ou revisão humana.
