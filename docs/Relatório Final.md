# Mosaico de Predizibilidade Condicional

## Página 1 — Onde o mercado é previsível?

![Mosaico, o robô da estratégia](assets/mosaico_robot.svg)

**Mosaico** é um robô formado por peças diferentes: cada peça representa uma região do
mercado, e as cores azul e laranja distinguem onde o sinal histórico foi mais ou menos
confiável. O nome traduz a hipótese central: **a previsibilidade não é uniforme entre as
ações nem ao longo do tempo**.

```text
dados no cutoff → Ridge ordena → árvore localiza regiões → confiança filtra → D10−D1
```

Resultado em uma frase: encontramos **um padrão exploratório de ranking associado a
momentum**, mas não validamos uma carteira pronta para capital institucional.

---

## Página 2 — Modelo causal e interpretável

Usamos dados Yahoo Finance de 2012–2025 para uma lista retrospectiva de 63 tickers; 51
foram obtidos. Features mensais: momentum residual 12–1, volatilidade de 63 dias e
liquidez de 63 dias. Cada cross-section é winsorizada em 1%/99% e padronizada. E/P foi
excluído porque o Yahoo não fornece fundamentos históricos point-in-time confiáveis.

O walk-forward usa 60 meses de treino, embargo, 24 de validação, novo embargo e um mês
de teste. A ordem é formada no fechamento e executada na abertura seguinte. Após o E550,
o universo passou a ser congelado **antes** de consultar execução ou retorno futuro; o
teste causal correspondente e hashes de inputs/painel/outputs foram adicionados.

O diagnóstico de seis features localizou o ranking em momentum: IC médio `0,0887` e
Holm-HAC `p=0,000115`. Uma árvore de profundidade 2 segmenta volatilidade × liquidez. O
Ridge produz o score; IC/ICIR da validação, com shrinkage, define confiança limitada a
`[0,1]`; `alpha = z(score) × confiança`. A escolha de momentum utilizou a mesma janela de
pesquisa: os p-valores são condicionais, não uma confirmação independente.

---

## Página 3 — Backtest e construção da carteira

O benchmark compra o decil superior e vende o inferior, com 100% long e 100% short.
Custos-base: 10 bps por turnover e borrow uniforme de 300 bps a.a. E410 adiciona risco
Ledoit–Wolf e E420 combina alpha, risco e turnover; ambas recebem overlay de beta.

| Variante | Retorno a.a. | Vol. | Sharpe | Drawdown | Giro/mês |
|---|---:|---:|---:|---:|---:|
| E400 pesos iguais | 12,55% | 29,05% | 0,556 | −35,83% | 177% |
| E410 risco + hedge | 8,67% | 24,00% | 0,468 | −37,95% | 192% |
| E420 otimização + hedge | 7,65% | 24,33% | 0,426 | −33,19% | 157% |

O pacote de risco e neutralização reduziu volatilidade, mas também o Sharpe. E400 é
somente **benchmark de pesquisa financeiramente neutro**: não zera beta ou setor. No
cenário severo — 50 bps e borrow de 1.200 bps a.a. — retorna `−5,53% a.a.`. Borrow,
disponibilidade de short, capacidade e hedge negociável não foram observados.

---

## Página 4 — O ranking aparece; a monetização não

![Curva acumulada e drawdown](assets/cumulative_vs_internal_and_cdi.png)

![Intervalos de inferência](assets/inference_intervals.png)

Em 67 decisões (abr/2020–out/2025; retornos mai/2020–nov/2025), o IC E400 foi `0,0890`,
com Newey–West `[0,0437; 0,1343]`. A árvore obteve spread de IC `0,1238`; porém, em 1.000
placebos, `p̂=0,039` e o limite Monte Carlo 95% chegou a `0,0518`: evidência sugestiva,
mas o portão conservador falhou. O ganho de Sharpe do filtro também falhou (`p=0,270`).

O retorno E400 teve `p=0,0807`; o bootstrap do Sharpe foi `[−0,188; 1,394]`; o DSR foi
`14,9%`. E400 não superou o filtro interno. CDI (`9,80% a.a.`) é apenas referência
monetária, não benchmark comparável em risco.

---

## Página 5 — Conclusão, limites e IA generativa

![Sharpe por subperíodo](assets/subperiod_stability.png)

**Conclusão:** o painel retrospectivo contém ranking exploratório; a heterogeneidade da
árvore é sugestiva; **monetização, neutralidade completa e viabilidade institucional não
foram comprovadas**. Promoção exige holdout novo, universo histórico B3, eventos/preços
CVM/B3, setor e borrow PIT, custos por ativo, capacidade e instrumento real de hedge.

IA generativa apoiou arquitetura, implementação, testes, diagnóstico e redação. Toda
saída foi confrontada com testes automatizados, configs congeladas e três revisores
adversariais independentes. Exemplos de correção humana/técnica: E/P do Yahoo foi
rejeitado; um overlay de beta defeituoso foi substituído; o E550 encontrou leakage de
composição, corrigido e reexecutado; e rebaixou “previsão confirmada” para evidência
exploratória. O valor da IA foi acelerar hipóteses e auditorias — não substituir dados
auditáveis, julgamento financeiro ou validação independente.
