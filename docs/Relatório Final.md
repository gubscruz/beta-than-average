# Mosaico de Predizibilidade Condicional

> Roteiro textual da versão final em `docs/latex/main.tex`. O PDF é anônimo, horizontal, legível sem zoom e tem cinco páginas.

## Página 1: Tese e identidade

O mercado pode conter regiões nas quais os mesmos sinais se relacionam de forma diferente com o retorno futuro. O **Mosaico** identifica a região antes de ordenar as ações dentro dela. O nome representa essas regiões como peças de uma única decisão.

Nesta execução, as fontes disponíveis permitiram formar regiões reproduzíveis com liquidez e volatilidade. Essas dimensões são a implementação testada, não a definição geral de “região”.

A estratégia transforma essa tese em três decisões: uma árvore separa as ações em quatro regiões; cada região ajusta sua própria regressão Ridge; e o histórico do ranking determina quanto confiar em cada região.

O teste encontrou diferenças de previsibilidade entre as quatro regiões criadas com liquidez e volatilidade, mas a estratégia completa não superou um Ridge global. Esse resultado vale para a árvore testada.

![Identidade conceitual do robô Mosaico](latex/assets/mosaico-robo-quant.png)

## Página 2: Da árvore à carteira

No rebalanceamento mensal, as ações elegíveis entram em uma árvore fixa. O primeiro corte usa a mediana de liquidez. Dentro de cada ramo, o segundo usa a mediana de volatilidade. Surgem quatro folhas: liquidez baixa ou alta combinada com volatilidade baixa ou alta.

Cada folha ajusta um Ridge independente. Ridge é uma regressão regularizada que combina liquidez, volatilidade, momentum e momentum residual. O modelo produz um score para ordenar as ações da própria folha.

O **IC** é a correlação mensal entre o score e o retorno posterior: responde se a ordem prevista funcionou. O **ICIR** compara o IC médio com sua oscilação histórica. Uma versão ajustada do ICIR vira uma confiança entre zero e um, não uma probabilidade de acerto.

O score final é o score do Ridge multiplicado pela confiança da folha. Confiança zero exclui a folha. Entre os ativos restantes, o decil com maior score fica long e o menor fica short. O long recebe `+50%` e o short `−50%`, divididos igualmente entre os ativos de cada lado. Os demais recebem peso zero. A carteira tem exposição bruta alvo de 100% e exposição financeira líquida alvo zero; com menos de dois elegíveis, fica em caixa.

## Página 3: O que acontece em cada mês

O universo contém 78 constituintes atuais do Ibovespa. A B3 fornece composição e setores; o `yfinance`, preços e volume; o Ibovespa, o retorno de mercado. Os filtros exigem 252 pregões, preço de R$ 2 e R$ 5 milhões negociados.

No fechamento mensal, o sistema calcula os quatro sinais e atribui cada ação a uma folha. O Ridge produz o score e a confiança ajusta o ranking. A carteira é executada na abertura seguinte. Somente depois de encerrado o horizonte o retorno vira IC e pode atualizar a confiança futura.

Cada bloco separa 60 meses iniciais de treino expansivo, 11 meses para escolher a regularização, 12 para calibrar IC/ICIR e 12 para teste, com embargos. Oito blocos produziram 96 retornos de março de 2018 a fevereiro de 2026.

As estratégias usam os mesmos meses, carteira e custo de 10 bps. Como constituintes e setores atuais foram aplicados ao passado, existe viés de sobrevivência e classificação. A evidência é exploratória.

## Página 4: O que foi comparado

Três versões isolam o efeito de cada camada:

1. **Ridge global:** um modelo para todas as ações, sem árvore ou confiança. É o controle.
2. **Ridge por folha:** quatro modelos independentes, sem confiança. Testa somente a segmentação.
3. **Mosaico completo:** quatro Ridges e confiança por ICIR.

| Estratégia | IC médio | Retorno anual | Volatilidade | Sharpe | Drawdown | Negociado/mês |
|---|---:|---:|---:|---:|---:|---:|
| Ridge global | 0,058 | 14,3% | 12,5% | 1,14 | −17,1% | 64,5% |
| Ridge por folha | 0,035 | 2,7% | 11,1% | 0,25 | −25,7% | 99,2% |
| Mosaico completo | 0,056 | 12,7% | 15,6% | 0,82 | −19,1% | 101,7% |

![Comparação das três estratégias](assets/b3-conditional-comparison.svg)

A árvore sozinha perdeu 11,5 pontos percentuais ao ano para o controle (`p_Holm<0,001`). A confiança recuperou parte da perda, mas o Mosaico terminou 1,6 ponto abaixo do global (`p=0,750`).

## Página 5: Veredito e uso de IA

Existe sinal condicional exploratório: o IC foi 0,056 em 81 meses estimáveis, com intervalo HAC de 0,025 a 0,087. Apenas a região de baixa liquidez e alta volatilidade teve IC positivo após Holm. Isso sustenta heterogeneidade, mas não prova vantagem de investimento.

A segmentação não melhorou o resultado. A confiança ajudou, porém não levou a estratégia a superar o Ridge global. O universo retrospectivo, o placebo temporal não estimável, a concentração e a ausência de medidas de capacidade, impacto, aluguel individual e neutralidade fatorial impedem uma interpretação para capital real.

**Conclusão:** nas quatro regiões testadas de liquidez e volatilidade, o Mosaico não demonstrou retorno incremental suficiente frente ao controle global. Outras definições de região podem produzir resultados diferentes, mas não foram avaliadas e não são sustentadas por esta evidência.

A IA foi usada em três frentes. Na pesquisa, ajudou a ler papers e documentação, organizar fontes e gerar hipóteses, testes e ideias para a estratégia. Na implementação, criou o framework inicial, configurou o repositório com `uv` e dependências e apoiou arquitetura, design, código, testes e visuais. Na revisão, subagentes com contexto limpo revisaram todo o material e detectaram erros, inconsistências e melhorias.

Também usamos skills específicas para tarefas especializadas. Um `AGENTS.md` próprio do projeto levou regras metodológicas, documentais e de versionamento a todos os prompts. A IA acelerou pesquisa, execução e crítica; não substituiu dados adequados nem julgamento estatístico.
