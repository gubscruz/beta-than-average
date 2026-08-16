# E320 — árvores placebo e teste contra o acaso

## Pergunta

A árvore econômica de liquidez e volatilidade separa regiões de previsibilidade melhor
do que árvores com a mesma complexidade treinadas sobre relações aleatórias?

## Protocolo nulo congelado

Foram executadas 1.000 simulações. Em cada fold, o alvo de concordância do momentum foi
embaralhado **dentro de cada mês** do treino interno. Isso preserva datas, distribuição
do alvo, features, profundidade máxima, mínimo por folha, validação, custos e mês de teste,
mas destrói a relação entre a qualidade do sinal e as variáveis econômicas. Cada árvore
placebo passou pelo mesmo IC/ICIR e filtro de folhas da árvore real.

O p-valor empírico unilateral usa correção de amostra finita:

$$
p=\frac{1+\#\{T_{nulo}\geq T_{observado}\}}{1+N}.
$$

As métricas foram congeladas antes da execução:

1. **Primária:** IC de teste das folhas elegíveis menos IC das rejeitadas.
2. **Secundária:** incremento de Sharpe do filtro sobre momentum global.

## Resultado

| Métrica | Observado | Média nula | Quantil 95% nulo | Percentil empírico | p-valor |
|---|---:|---:|---:|---:|---:|
| Separação de IC no teste | **0,1238** | 0,0189 | 0,1140 | **96,2%** | **0,0390** |
| Incremento de Sharpe | 0,0652 | −0,0455 | 0,2903 | 73,1% | 0,2697 |

## Interpretação

A métrica primária passou o nível de 5%: apenas 38 das 1.000 árvores placebo igualaram
ou superaram a separação de IC da árvore econômica, após a correção `+1`. Isso sustenta
a afirmação limitada de que liquidez e volatilidade identificaram heterogeneidade futura
do ranking de momentum melhor do que o acaso representado pelo protocolo nulo.

A métrica secundária falhou. A melhora de Sharpe de 0,065 não é distinguível das árvores
placebo nesta amostra. Portanto, `E320` valida a **segmentação do sinal**, mas não prova
que o filtro D10–D1 atual seja a melhor forma de monetizá-la.

> **Reclassificação E550:** o p-valor Monte Carlo `0,0390` tem intervalo exato 95%
> `[0,0270; 0,0518]`. Como o limite superior cruza 5%, a segmentação é tratada no
> relatório final como sugestiva, não aprovada pelo portão conservador. A decisão abaixo
> registra a decisão histórica tomada no E320, antes da revisão.

## Decisão

- A árvore rasa permanece na arquitetura como camada de regiões.
- O filtro binário continua como candidato e benchmark para a etapa de construção de
  carteira, sem alegação de ganho de Sharpe estatisticamente confirmado.
- A ponderação contínua pelo ICIR permanece rejeitada como modelo principal.
- O próximo passo é separar monetização, risco e custos (`E400/E410`), sem retunar a
  árvore pelo resultado do placebo.
- A seleção pós-diagnóstico do momentum, universo ex post e ausência de holdout 2026
  continuam impedindo uma conclusão institucional final.

## Reprodução

`python -m mosaico.cli run-random-leaves` grava as 1.000 estatísticas nulas e o resumo
empírico em `reports/artifacts/E320_random_leaves/`.
