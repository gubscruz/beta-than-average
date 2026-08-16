# Estudo da estratégia Mosaico

## Pergunta

Sinais simples de preço e volume conseguem ordenar o retorno do mês seguinte entre as ações do Ibovespa?

O estudo não tenta prever o nível do mercado. Ele compara ações no mesmo mês. Um score maior deve indicar retorno futuro maior que o de outros papéis elegíveis.

## Hipótese econômica

O mercado pode incorporar informação de forma gradual. Momentum procura essa continuidade. Liquidez e volatilidade descrevem como cada ação negocia. O momentum residual retira a parte do movimento que acompanha o Ibovespa.

Essa explicação é uma hipótese. O backtest mede associação preditiva, não prova o mecanismo econômico.

## Sinais

| Sinal | Cálculo | Intuição |
|---|---|---|
| Liquidez | Log da mediana de `close × volume` em 20 sessões | Separa papéis por atividade negociada |
| Volatilidade | Desvio-padrão dos retornos em 63 sessões | Mede instabilidade recente |
| Momentum | Retorno ajustado entre 252 e 21 sessões atrás | Evita o último mês e captura tendência |
| Momentum residual | Momentum menos beta passado × momentum do Ibovespa | Procura movimento próprio da ação |

Cada sinal é padronizado dentro do mês. Um Ridge combina os quatro sinais e reduz coeficientes instáveis.

## Universo e dados

O universo contém 78 papéis. O snapshot foi capturado em 16 de agosto de 2026, e a B3 informou 17 de agosto como data de referência da carteira. A B3 também fornece os setores. O `yfinance` fornece preços, volume e ações corporativas entre janeiro de 2010 e julho de 2026. O benchmark é `^BVSP`.

O filtro exige 252 sessões, preço de fechamento de pelo menos R$ 2 e mediana negociada de pelo menos R$ 5 milhões em 20 sessões.

Este desenho tem uma limitação central. Ele aplica os vencedores atuais do índice ao passado. Também aplica setores atuais a datas antigas. Assim, o estudo tem viés de sobrevivência e não é point-in-time.

## Ordem temporal

O modelo observa dados no fechamento do último pregão do mês. Ele toma a decisão depois desse fechamento. A carteira negocia na abertura seguinte e mantém as posições até a abertura do rebalanceamento posterior.

O walk-forward usa:

1. 60 meses de treino;
2. 24 meses de validação;
3. um mês de embargo;
4. 12 meses de teste.

A janela de treino cresce a cada rodada. A validação escolhe o alpha do Ridge. O teste mede o desempenho e não escolhe variantes.

## Métrica e carteira

O IC de Spearman mede a correlação entre o ranking previsto e o ranking realizado. Ele responde se o modelo ordenou as ações corretamente.

A carteira compra o decil superior e vende o inferior. Cada lado usa metade da exposição bruta. Os pesos são iguais. Essa regra separa a qualidade do sinal de decisões complexas de otimização.

O backtest cobra 5, 10 e 25 bps unilaterais sobre o valor negociado. A simulação calcula as ordens após a deriva dos pesos. O estudo também aplica uma penalidade uniforme de aluguel de até 500 bps ao ano.

## Testes de robustez

O estudo usa quatro lentes condicionais:

- Newey-West considera autocorrelação nas médias mensais.
- Permutação transversal quebra a relação entre score e retorno no mesmo mês.
- Um placebo circular balanceado quebra o alinhamento temporal. Ele é descritivo e não um teste formal calibrado.
- O bootstrap em blocos preserva dependência local dos retornos observados. Ele não repete treino ou seleção.

O Deflated Sharpe considera nove caminhos de pesquisa: o modelo completo e oito ablações. Uma sensibilidade mostra o efeito de supor mais tentativas.

## Regra de decisão

Um `p` pequeno em um teste não basta. O sinal precisa manter direção, valor econômico após custos e estabilidade temporal. Ele também precisa ser reproduzido em um universo histórico sem viés de sobrevivência.

Na rodada atual, os diagnósticos transversais foram positivos. O placebo temporal foi mais fraco. Portanto, o estudo registra uma associação exploratória, não uma confirmação.
