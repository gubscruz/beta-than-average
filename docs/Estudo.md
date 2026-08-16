# Mosaico de Predizibilidade Condicional

> **Status:** este documento preserva a especificação conceitual original, não descreve o modelo empiricamente retido nem é o relatório final. Tabelas numéricas são ilustrativas; resultados estão em `*_result_snapshot.toml` e `docs/Relatório Final.md`. Após E550, o Ridge global mantém sinal exploratório, mas regiões fixas e confiança não melhoraram seu retorno; árvore e otimização foram descartadas pelos portões. Universo e setores de 2026 aplicados ao passado não são point-in-time.

## 1. Tese central

A previsibilidade dos retornos não é homogênea em todo o mercado. Certos grupos de ações podem ser mais previsíveis devido a menor liquidez, menor atenção, surpresa de lucro, dificuldade de processamento de informação ou condições específicas de mercado.

A estratégia não tenta prever todas as ações. Ela procura responder a duas perguntas diferentes:

1. Em quais regiões do mercado vale a pena fazer previsões?
2. Dentro dessas regiões, quais ativos apresentam maior ou menor retorno esperado?

A árvore responde à primeira pergunta. O modelo preditivo responde à segunda.

A ideia pode ser resumida assim:

> Identificar onde a previsão historicamente funciona, estimar a direção dos retornos nesses grupos e alocar mais risco às previsões que demonstraram maior estabilidade fora da amostra.

Essa separação entre localização da previsibilidade, geração do sinal e monetização é um dos principais diferenciais metodológicos da estratégia.

## 2. Estrutura geral

```text
Dados
→ Árvore de regiões
→ Modelo preditivo
→ IC por folha
→ ICIR com shrinkage
→ Alpha ajustado
→ Otimização
→ Portfólio long short
```

Cada camada possui uma função específica.

| Camada | Função |
|---|---|
| Árvore | Dividir o mercado em regiões interpretáveis |
| Modelo Ridge | Produzir um ranking de retorno esperado |
| IC por folha | Medir se o ranking funciona naquela região |
| ICIR com shrinkage | Medir a confiança e estabilidade da previsão |
| Modelo de risco | Estimar volatilidades e correlações |
| Otimizador | Transformar alpha e risco em pesos |
| Portfólio long short | Monetizar a diferença entre os melhores e piores ativos |

## 3. Universo e dados

A estratégia seria aplicada a um universo de ações com liquidez mínima e histórico suficiente.

### 3.1 Características usadas pela árvore

A árvore pode utilizar um conjunto pequeno de variáveis economicamente justificadas, como:

- tamanho da empresa;
- volume e turnover;
- spread ou proxy de liquidez;
- surpresa de lucro, como SUE;
- earnings to price;
- volatilidade;
- retorno residual passado;
- cobertura de analistas, caso disponível;
- variáveis de regime, como volatilidade agregada ou liquidez do mercado.

A árvore deve ser rasa, com profundidade máxima de 2 ou 3, para manter as folhas interpretáveis.

Exemplo de folha:

> Empresas abaixo da mediana de tamanho, com surpresa de lucro positiva e baixo turnover.

Outro exemplo:

> Empresas grandes, líquidas e com surpresa de lucro próxima de zero.

## 4. Árvore de regiões de previsibilidade

A árvore não serve necessariamente para prever diretamente o retorno. Sua principal função é dividir o mercado em grupos nos quais o comportamento do modelo de previsão pode ser diferente.

A árvore produz folhas como:

| Folha | Características |
|---|---|
| A | Surpresa positiva, baixo volume e empresas pequenas |
| B | Surpresa positiva, alto volume e empresas grandes |
| C | Valuation baixo e retorno residual positivo |
| D | Alta volatilidade e baixa liquidez |

Para evitar overfitting:

- profundidade máxima baixa;
- número mínimo de ativos por folha;
- número mínimo de períodos por folha;
- poucas variáveis candidatas;
- regras congeladas durante o período de teste;
- splits escolhidos apenas com dados passados.

A árvore precisa produzir grupos economicamente compreensíveis. Ela não deve criar divisões arbitrárias apenas porque elas melhoraram o backtest.

## 5. Modelo de previsão

Depois de identificar as folhas, um modelo produz um score para cada ativo.

A escolha principal seria uma regressão Ridge, porque ela é simples, interpretável e reduz a instabilidade causada por variáveis correlacionadas.

Uma especificação possível seria:

$$
r_{i,t+1}
=
\beta_0
+
\beta_1 SUE_{i,t}
+
\beta_2 MomentumResidual_{i,t}
+
\beta_3 Valuation_{i,t}
+
\beta_4 Liquidity_{i,t}
+
\beta_5 Volatility_{i,t}
+
\varepsilon_{i,t+1}
$$

O retorno previsto seria:

$$
\widehat{r}_{i,t+1}=X_{i,t}^{\top}\widehat{\beta}
$$

Esse valor pode ser padronizado cross sectionally:

$$
Score_{i,t}
=
z\left(\widehat{r}_{i,t+1}\right)
$$

O score determina a posição relativa do ativo.

- Score alto indica candidato a long.
- Score baixo indica candidato a short.
- Score próximo de zero indica baixa convicção.

A primeira versão usaria um único modelo Ridge aplicado às folhas elegíveis. Modelos separados por folha podem ser testados posteriormente, mas aumentam o risco de overfitting.

## 6. Medição da previsibilidade de cada folha

Para cada data, calcula se o IC da folha, usando a correlação de Spearman entre o score e o retorno futuro:

$$
IC_{f,t}
=
\operatorname{Corr}_{Spearman}
\left(
Score_{i,t},
r_{i,t+1}
\right),
\qquad i\in f
$$

O IC mede se o ranking produzido pelo modelo foi correto naquela folha.

| Folha | IC médio | Interpretação |
|---|---:|---|
| A | 0,050 | Boa capacidade de ranking |
| B | 0,018 | Capacidade moderada |
| C | 0,002 | Praticamente imprevisível |
| D | -0,015 | Sinal possivelmente incorreto |

Porém, o IC médio sozinho não mede estabilidade. Por isso, será utilizado o ICIR.

## 7. ICIR com shrinkage

O ICIR compara o IC médio com sua variabilidade:

$$
ICIR_f
=
\frac{\overline{IC}_f}
{\sigma(IC_f)}
$$

Uma folha com IC médio positivo e estável terá ICIR alto. Uma folha cujo IC oscila muito terá ICIR baixo, mesmo que o IC médio pareça interessante.

### 7.1 Por que usar shrinkage

Uma folha com poucas observações pode apresentar ICIR alto por acaso. Para evitar isso, a estimativa será reduzida em direção a zero.

Uma versão simples seria:

$$
\widetilde{IC}_f
=
\frac{T_f}{T_f+k}
\overline{IC}_f
$$

onde:

- \(T_f\) é o número de períodos observados na folha;
- \(k\) controla a força do shrinkage;
- \(\widetilde{IC}_f\) é o IC médio ajustado.

O ICIR ajustado seria:

$$
ICIR^{shrunk}_f
=
\frac{\widetilde{IC}_f}
{\max\left(\sigma(IC_f),\sigma_{\min}\right)}
$$

O termo \(\sigma_{\min}\) impede que uma volatilidade de IC artificialmente pequena produza um ICIR extremo.

### 7.2 Confiança da folha

O ICIR ajustado será transformado em uma confiança limitada entre zero e um:

$$
c_f
=
\operatorname{clip}
\left(
\frac{\max(ICIR^{shrunk}_f,0)}
{ICIR_{ref}},
0,
1
\right)
$$

Exemplo conceitual (não corresponde à amostra confirmatória do piloto, que foi reutilizada durante a pesquisa):

| Folha | ICIR ajustado | Confiança |
|---|---:|---:|
| A | 1,40 | 0,93 |
| B | 0,75 | 0,50 |
| C | 0,10 | 0,07 |
| D | -0,30 | 0,00 |

As folhas com confiança muito baixa podem ser totalmente excluídas.

## 8. Alpha ajustado pela confiança

O score individual indica a direção da previsão. A confiança da folha indica quanto confiar nessa previsão.

O alpha usado pelo otimizador seria:

$$
\alpha_{i,t}
=
c_{f(i),t}
\cdot
z\left(Score_{i,t}\right)
$$

Assim, dois ativos com o mesmo score podem receber expectativas diferentes.

| Ativo | Score | Confiança da folha | Alpha ajustado |
|---|---:|---:|---:|
| A | 1,20 | 0,90 | 1,08 |
| B | 1,20 | 0,30 | 0,36 |
| C | 0,80 | 0,90 | 0,72 |

O ativo A e o ativo B possuem a mesma previsão individual, mas a evidência histórica é muito mais confiável na folha de A.

Essa é a principal função do ICIR na construção do portfólio.

## 9. Seleção dos ativos

A versão benchmark usará decis.

- Long no decil superior do alpha ajustado.
- Short no decil inferior.
- Peso igual dentro de cada lado.
- Demais ativos recebem peso zero.

O retorno benchmark seria:

$$
R^{LS}_{t+1}
=
R^{D10}_{t+1}
-
R^{D1}_{t+1}
$$

Esse portfólio é importante como referência porque é simples e transparente.

A versão principal mantém o mesmo universo long e short, mas substitui pesos iguais por pesos otimizados.

## 10. Modelo de risco

O otimizador precisa considerar que ativos próximos no ranking podem representar a mesma exposição.

Por exemplo, os dois melhores ativos podem ser dois bancos altamente correlacionados. Colocar pesos iguais nos dois seria, na prática, aumentar a mesma aposta.

A matriz de covariância não deve ser estimada de forma bruta. A escolha recomendada seria:

- covariância com shrinkage, como Ledoit Wolf;
- ou modelo fatorial com mercado, setores e estilos.

A matriz de risco será representada por:

$$
\Sigma_t
$$

Ela incorpora:

- volatilidade individual;
- correlação entre ativos;
- risco setorial;
- concentração em fatores comuns.

## 11. Otimização dos pesos

O otimizador combina alpha, confiança, risco e custos.

$$
\max_w
\left[
\alpha_t^\top w
-
\lambda w^\top\Sigma_t w
-
\gamma\lVert w-w_{t-1}\rVert_1
\right]
$$

Os termos representam:

| Termo | Significado |
|---|---|
| \(\alpha^\top w\) | Alpha esperado do portfólio |
| \(w^\top\Sigma w\) | Risco conjunto |
| \(\lVert w-w_{t-1}\rVert_1\) | Turnover |
| \(\lambda\) | Aversão ao risco |
| \(\gamma\) | Penalização de custos e giro |

### 11.1 Restrições principais

Neutralidade financeira:

$$
\sum_i w_i=0
$$

Limite de exposição bruta:

$$
\sum_i |w_i|\leq L
$$

Neutralidade de mercado:

$$
\beta^\top w=0
$$

Neutralidade setorial:

$$
B^\top w=0
$$

Também devem existir:

- peso máximo por ativo;
- limite de exposição por folha;
- limite por setor;
- limite por cluster de correlação;
- restrição de liquidez;
- limite de turnover;
- limite de short;
- volatilidade alvo.

O otimizador não deve transformar um pequeno ganho previsto em posições extremas.

## 12. Papel do ICIR e da correlação

O ICIR e a covariância resolvem problemas diferentes.

| Informação | Pergunta respondida |
|---|---|
| Score individual | Qual ativo parece melhor? |
| ICIR da folha | Quanto confiar nessa previsão? |
| Volatilidade | Quanto risco individual o ativo possui? |
| Correlação | Quanto risco ele adiciona ao portfólio existente? |
| Custos | Quanto custa alterar a posição? |

Um ativo pode ter alpha alto e vir de uma folha confiável, mas receber peso reduzido por ser extremamente correlacionado com posições existentes.

Outro ativo pode ter alpha ligeiramente menor, mas receber peso maior por acrescentar diversificação.

## 13. Frequência e execução

Uma configuração inicial razoável seria:

| Elemento | Escolha inicial |
|---|---|
| Frequência de previsão | Semanal ou mensal |
| Reestimação da árvore | Anual |
| Reestimação do Ridge | Trimestral ou anual |
| Atualização do ICIR | Mensal, usando janela móvel |
| Holding period | Até o próximo rebalanceamento |
| Universo | Ações com liquidez mínima |
| Portfólio | Market neutral e sector neutral |
| Covariância | Shrinkage |
| Pesos | Otimizados |
| Benchmark | Decis com pesos iguais |

Uma frequência mensal provavelmente seria a opção inicial mais segura, principalmente se forem usadas variáveis fundamentalistas como surpresa de lucro e valuation.

## 14. Desenho temporal correto

Para evitar vazamento, a estratégia precisa de três etapas separadas.

### 14.1 Treinamento

Usado para:

- construir a árvore;
- estimar o modelo Ridge;
- escolher variáveis;
- estimar parâmetros iniciais.

### 14.2 Validação

Usada para:

- calcular IC e ICIR das folhas;
- estimar o shrinkage;
- escolher limites de confiança;
- calibrar risco e custos.

### 14.3 Teste

Usado apenas para:

- aplicar árvore e modelo congelados;
- calcular posições;
- executar o portfólio;
- medir performance.

Exemplo:

| Período | Função |
|---|---|
| 2012 a 2018 | Treinamento |
| 2019 a 2021 | Validação |
| 2022 a 2025 | Teste intocado |

A versão final deve usar walk forward. Em cada rodada, treinamento e validação avançam no tempo, e o período seguinte funciona como teste.

## 15. Benchmarks obrigatórios

A estratégia precisa ser comparada com versões progressivamente mais sofisticadas.

| Modelo | O que testa |
|---|---|
| Universo inteiro com Ridge | Se a árvore realmente ajuda |
| Folhas previsíveis com pesos iguais | Se o filtro das folhas agrega valor |
| Otimizador sem ICIR | Se risco e correlação ajudam |
| Otimizador com IC médio | Se a força média da folha ajuda |
| Otimizador com ICIR bruto | Se a estabilidade ajuda |
| Otimizador com ICIR e shrinkage | Modelo completo |
| Grupos aleatórios | Se as folhas econômicas são melhores que divisões arbitrárias |

A principal comparação será:

```text
Modelo completo versus pesos iguais nas folhas previsíveis
```

## 16. Validação estatística

### 16.1 Capacidade preditiva

- IC de Spearman por período;
- IC médio por folha;
- ICIR;
- percentual de IC positivo;
- teste Newey West sobre a série de ICs;
- OOS R², quando aplicável.

### 16.2 Performance do portfólio

- retorno long short;
- alpha contra fatores tradicionais;
- Sharpe bruto e líquido;
- drawdown;
- volatilidade;
- turnover;
- expected shortfall;
- hit rate.

### 16.3 Robustez

- bootstrap em blocos;
- teste de permutação;
- folhas aleatórias;
- variáveis placebo;
- subperíodos;
- setores;
- tamanho;
- liquidez;
- regimes de volatilidade.

### 16.4 Controle de data mining

- Deflated Sharpe Ratio;
- PBO;
- SPA ou Reality Check;
- documentação de todas as configurações testadas.

Não será necessário usar todos como teste principal. Uma combinação equilibrada seria:

1. walk forward;
2. Newey West;
3. bootstrap em blocos;
4. permutação;
5. Deflated Sharpe Ratio.

## 17. Principais gráficos

O catálogo abaixo reúne gráficos candidatos. O relatório final deve usar gráficos, imagens, diagramas ou ilustrações sempre que forem úteis para explicar conceitos, representar hipóteses, demonstrar ideias que se pretende comprovar ou apresentar resultados. Deve selecionar os visuais que melhor cumpram essas funções e caibam com legibilidade no limite de cinco páginas; não se recomenda incluir todos. Visuais conceituais devem ser identificados como ilustrações, enquanto visuais empíricos devem apontar para sua configuração ou artefato reproduzível.

1. Diagrama da árvore com as folhas.
2. IC médio e ICIR ajustado por folha.
3. Intervalos de confiança do IC.
4. Heatmap de previsibilidade por folha e período.
5. Matriz de transição dos ativos entre folhas.
6. Retorno acumulado do portfólio.
7. Drawdown.
8. Performance por subperíodo.
9. Comparação entre pesos iguais e otimização.
10. Concentração e número efetivo de apostas.
11. Exposição por setor.
12. Fronteira entre retorno líquido, risco e turnover.
13. Contribuição de cada folha para o resultado.
14. Distribuição dos pesos antes e depois da otimização.

## 18. Principais riscos da estratégia

### 18.1 Instabilidade da árvore

Se os splits mudarem completamente a cada janela, as regiões podem ser apenas artefatos estatísticos.

### 18.2 ICIR inflado por amostra pequena

O shrinkage e os requisitos mínimos de observações são fundamentais.

### 18.3 Double counting

O score e o ICIR não podem ser estimados e avaliados na mesma amostra.

### 18.4 Covariância instável

Uma matriz de risco ruim pode produzir pesos extremos. Por isso, será usado shrinkage e limites de concentração.

### 18.5 Folhas pouco líquidas

As regiões mais previsíveis podem conter ativos mais caros de negociar.

### 18.6 Otimização excessiva

O otimizador pode melhorar artificialmente o backtest se houver muitos parâmetros. A versão principal deve ser simples e comparada com pesos iguais.

### 18.7 Degradação temporal

Uma folha que foi previsível no passado pode perder eficiência. O ICIR precisa ser atualizado apenas com dados anteriores à decisão.

## 19. Especificação conceitual original — não retida

| Componente | Decisão |
|---|---|
| Nome | Mosaico de Predizibilidade Condicional |
| Tipo | Estratégia cross sectional long short |
| Árvore | Rasa, profundidade máxima 2 ou 3 |
| Função da árvore | Encontrar regiões de previsibilidade |
| Modelo preditivo | Ridge |
| Métrica de ranking | Retorno previsto padronizado |
| Métrica por folha | IC de Spearman |
| Confiança | ICIR com shrinkage |
| Alpha final | Score multiplicado pela confiança da folha |
| Benchmark | Long D10, short D1 com pesos iguais |
| Portfólio principal | Long short otimizado |
| Modelo de risco | Covariância com shrinkage |
| Neutralizações | Mercado, setor e possivelmente tamanho |
| Custos | Spread, slippage, borrow e turnover |
| Validação | Walk forward com treino, validação e teste separados |
| Testes principais | Newey West, bootstrap, permutação e DSR |

No estudo executado, o modelo retido é apenas o Ridge global com long/short de pesos iguais. Árvore, confiança por folha, covariância e otimizador permanecem propostas rejeitadas ou não executadas, não características da estratégia validada.

## 20. Formulação da hipótese original — não resultado final

> A hipótese original propunha uma árvore rasa, ICIR com shrinkage e um otimizador. Os testes não validaram ganho de retorno pela camada condicional, e o controle estrito de risco foi inferior. O resultado disponível é um Ridge global de pesos iguais, algoritmicamente fora da amostra nos folds, porém sem confirmação de pesquisa independente e com universo/setores retrospectivos.

## 21. Versão resumida coerente com a evidência

O Mosaico testou se o mercado é previsível de modo diferente entre regiões. Um Ridge global mostrou ranking exploratório; duas regiões tiveram IC positivo, mas nenhuma diferiu do global e usar confiança regional não aumentou o retorno médio. A neutralidade estrita também piorou a carteira. Assim, a contribuição é tanto o baseline simples quanto o resultado negativo: a arquitetura condicional proposta não foi validada. Survivorship bias, teste temporal limítrofe, capacidade não estimada e ausência de confirmação futura impedem uso como estratégia final.
