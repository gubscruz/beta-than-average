# Mosaico de Predizibilidade Condicional

> Roteiro textual sincronizado com `docs/latex/main.tex`. O PDF é anônimo, horizontal, legível sem zoom e tem cinco páginas.

## Página 1 — A tese

O mercado não é igualmente previsível em todos os lugares. Diferenças de liquidez, atenção e velocidade de incorporação da informação podem tornar alguns grupos de ações mais previsíveis que outros.

O **Mosaico** foi concebido para responder a duas perguntas: **onde vale a pena prever?** e, nesses grupos, **quais ações parecem melhores ou piores?** O nome representa as regiões do mercado como peças distintas. Juntas, elas formam uma decisão de investimento.

![Identidade do robô Mosaico — ilustração conceitual](assets/mosaico-identidade.svg)

## Página 2 — A estratégia e o que já foi testado

A arquitetura completa separa quatro funções:

| Camada | Pergunta | Situação na rodada B3 |
|---|---|---|
| Árvore rasa | Onde a previsão funciona? | Próxima etapa |
| Ridge | Como ordenar as ações? | Implementado |
| IC/ICIR com ajuste conservador | Quanto confiar em cada região? | Próxima etapa |
| Risco e otimização | Como converter confiança em pesos? | Próxima etapa |

O desenvolvimento começou por uma referência simples e transparente. Nesta rodada, um Ridge global combina quatro sinais. A carteira compra o decil superior e vende o inferior com pesos iguais.

Uma relação condicional pode existir mesmo quando o agregado é fraco. Ainda assim, a referência global permite medir se cada nova camada realmente acrescenta valor. Os resultados atuais avaliam esse primeiro componente, não a hipótese completa de predizibilidade condicional.

## Página 3 — O que foi implementado

A B3 forneceu um snapshot com 78 constituintes atuais do Ibovespa e seus setores. O `yfinance` forneceu preços e volume entre 2010 e julho de 2026. O calendário do `^BVSP` alinhou as séries antes das janelas móveis.

| Sinal | Intuição |
|---|---|
| Liquidez | Mediana negociada nas últimas 20 sessões |
| Volatilidade | Dispersão dos retornos em 63 sessões |
| Momentum | Retorno entre 252 e 21 sessões atrás |
| Momentum residual | Momentum descontado da parcela ligada ao Ibovespa |

O modelo aprende o retorno do mês seguinte descontado da média entre as ações. A primeira janela usa 60 meses de treino, que cresce 12 meses a cada rodada. Depois há um mês de embargo, 24 meses de validação, outro embargo e 12 meses de teste. A validação escolhe a penalização do Ridge. O modelo observa o último fechamento do mês e negocia na abertura seguinte.

Oito janelas geraram 96 meses fora da amostra, de março de 2018 a fevereiro de 2026.

O caso central cobra 10 bps unilaterais sobre o valor negociado. A principal limitação é o universo: aplicar os constituintes e setores atuais ao passado cria viés de sobrevivência e de classificação.

## Página 4 — O que os resultados permitem concluir

O IC médio foi **0,056**. Isso significa que, em média, scores maiores estiveram associados a retornos posteriores maiores. O intervalo de 95%, ajustado para dependência temporal, foi de **0,027 a 0,084**.

| Métrica líquida | Resultado |
|---|---:|
| Retorno médio anualizado | 13,6% |
| Volatilidade anualizada | 12,2% |
| Sharpe com taxa zero | 1,12 |
| Drawdown máximo | −15,1% |
| Turnover unilateral mensal | 67,4% |

![Desempenho líquido e drawdown — evidência empírica](assets/b3-performance.svg)

Os testes transversais apoiaram o ranking: `p<0,001` com erro-padrão temporal e `p=0,0002` após embaralhar os nomes dentro de cada mês. Um placebo descritivo, que desloca séries balanceadas no tempo, produziu `p=0,135`; ele não é um teste formal calibrado. O Sharpe caiu para 1,02 com custo de 25 bps e para 0,91 com penalidade anual de aluguel de 500 bps.

A carteira teve cinco a sete nomes por lado, beta-alvo entre −0,76 e 0,48 e exposição setorial líquida de até 50%. O estudo não mediu capacidade nem neutralidade fatorial.

O modelo de referência é promissor, mas variou no tempo: o Sharpe foi 0,36 em 2022–2023 e 2,05 em 2024–2025. Ele ainda não demonstra que regiões condicionais, ICIR ou otimização agregam valor.

## Página 5 — Decisão, próximos passos e uso de IA

A rodada encontrou uma **associação transversal exploratória** entre os quatro sinais e o retorno seguinte dos constituintes atuais. Isso justifica avançar para a próxima etapa do Mosaico, mas não usar capital real.

O próximo ciclo deve reconstruir o universo histórico, testar regiões fixas e uma árvore rasa, estimar a estabilidade do IC com um ajuste conservador e comparar pesos iguais com uma carteira controlada por risco, custos e capacidade. Cada camada só permanece se melhorar o modelo de referência. Uma janela futura deve ser registrada antes de seus resultados serem observados.

A IA ajudou a transformar a tese em protocolo, código, testes e comunicação. Três subagentes com contexto limpo fizeram uma revisão adversarial. Eles encontraram datas de ações fora do calendário do benchmark e um filtro ligado à disponibilidade do retorno futuro. As correções reconstruíram o painel e reduziram o IC de 0,068 para 0,056.

O episódio resume o papel da IA no projeto: ela acelera implementação e crítica, mas não substitui dados adequados, testes reproduzíveis nem revisão humana.
