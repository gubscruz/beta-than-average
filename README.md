# Mosaico de Predizibilidade Condicional

Pesquisa de uma estratégia quantitativa *cross-sectional long-short* baseada na hipótese de que a previsibilidade dos retornos não é homogênea no mercado. Em vez de aplicar a mesma convicção a todo o universo, a proposta identifica regiões interpretáveis, mede onde o ranking de retornos funciona de forma estável e dimensiona as posições de acordo com essa evidência.

> **Estado atual:** `E000` a `E550` estão concluídos. O review adversarial encontrou e
> corrigiu leakage de composição, exigiu hashes de dados/resultados e reclassificou a
> árvore: `p̂=0,039`, mas limite Monte Carlo 95% `0,0518`, portanto evidência apenas
> sugestiva. O ranking de momentum é exploratório; monetização e viabilidade
> institucional não foram confirmadas.

## Primeiro baseline reproduzível

O teste walk-forward do `E100_ridge_global`, de abril de 2020 a outubro de 2025,
produziu IC médio de `0,0245`. O D10–D1 líquido de custos apresentou retorno anualizado
composto de `0,23%`, volatilidade de `27,82%`, Sharpe de `0,148` e drawdown máximo de
`−57,78%`.

Esse resultado é um **baseline preliminar, não uma validação da tese**. Ele usa 51 das
63 ações candidatas e mantém o survivorship/selection bias documentado da lista ex post.
Seu perfil de risco fraco estabelece uma referência exigente para medir se regiões,
confiança e controle de risco realmente acrescentam valor.

## Resultado das regiões fixas

Os quatro grupos de liquidez × volatilidade tiveram IC externo próximo de zero. A versão
que multiplicou o score pela confiança estimada na validação apresentou retorno líquido
anualizado de `−28,31%`, Sharpe de `−0,601` e drawdown de `−89,88%`, contra Sharpe de
`0,148` do Ridge global. O resultado bruto também foi negativo, portanto custos não são
a explicação principal.

O experimento é uma refutação útil da primeira segmentação proposta: a confiança da
validação não persistiu no teste. Nenhum novo corte será escolhido retrospectivamente a
partir desse resultado.

## Diagnóstico e correção candidata

A ablação `E120` localizou o sinal em momentum: IC médio de `0,0887`, retorno líquido
anualizado de `15,23%` e Sharpe de `0,586`. O coeficiente de momentum foi positivo nos
67 folds e seu IC permaneceu positivo em 2020–2021, 2022–2023 e 2024–2025. Volatilidade
isolada apresentou IC de `−0,0830` e retorno de `−47,60%` ao ano.

Não apareceu ranking estável dentro dos grupos: o IC residual interno foi `0,0130` e a
média ponderada dos ICs por grupo foi `−0,0024`. Portanto, a árvore está suspensa e a
correção é simplificar o Ridge para momentum sozinho. Como essa escolha utilizou o teste
de diagnóstico, o `E130` é candidato de pesquisa, não resultado final validado.

## Primeira evidência da árvore rasa

O `E300/E310` treinou uma árvore de profundidade 2 usando apenas scores Ridge
out-of-fold no treino. Folhas classificadas como elegíveis na validação mantiveram IC
médio de `0,0956` no teste, contra `−0,0282` nas folhas rejeitadas. O filtro elevou o
Sharpe líquido de `0,586` para `0,651` e reduziu o drawdown de `−41,79%` para `−34,11%`.

A ponderação contínua pela confiança teve Sharpe `0,590` e turnover maior; por isso não
foi promovida. A melhora do filtro concentrou-se em 2024–2025 e ainda precisa superar
folhas aleatórias, múltiplos testes e um período realmente intocado.

## Teste contra folhas aleatórias

No `E320`, a separação de IC entre folhas aprovadas e rejeitadas foi `0,1238`, acima de
96,2% das 1.000 árvores placebo (`p̂=0,039`). O E550 calculou o intervalo exato do erro
Monte Carlo: `[0,0270; 0,0518]`. Como o limite superior cruza 5%, a árvore é evidência
sugestiva, não confirmação. O incremento de Sharpe também falhou (`p=0,270`).

## Custos, risco e otimização

O `E400–E420` congelou o alpha do E300/E310 e comparou pesos iguais, risco Ledoit–Wolf e
otimização alpha-risco-turnover sob o mesmo cenário de 10 bps por turnover mais 300 bps
ao ano de borrow. O E400 obteve retorno anualizado de `12,55%`, volatilidade de `29,05%`
e Sharpe `0,556`. E410 reduziu a volatilidade para `24,00%`, mas o Sharpe caiu para
`0,468`; E420 reduziu turnover e drawdown, porém caiu para Sharpe `0,426`.

Beta foi zerado por overlay apenas em E410/E420. E400 não zera beta ou setor e permanece
somente como benchmark/candidato de pesquisa. Setor PIT e disponibilidade histórica de
short continuam ausentes.

## Validação final E500

O ranking apresentou IC médio `0,0890`, intervalo Newey–West de
`[0,0437; 0,1343]` e p unilateral `0,00006`. O momentum permaneceu significativo após
correção de Holm das seis ablações (`p=0,000115`), mas no período reutilizado para
desenvolvimento. A monetização não passou: o retorno teve p `0,0807`, o intervalo
bootstrap do Sharpe foi `[-0,188; 1,394]` e o Deflated Sharpe Ratio, após 12 variantes,
foi `14,9%`.

Assim, há um padrão exploratório de ranking, não validação independente de uma carteira.

## Review adversarial E550

Três revisores de contexto limpo auditaram metodologia, estatística e portfólio. O review
detectou seleção do universo condicionada à presença do preço futuro; o painel foi
corrigido, reconstruído e E100–E500 foram reexecutados sem mudança nas métricas pontuais.
O runner agora rejeita cache incompatível e registra hashes de inputs, painel e outputs.
A conclusão confirmatória foi removida: faltam holdout novo, universo/sector/borrow PIT,
preços auditáveis, capacidade e hedge negociável.

## Hipótese e arquitetura

A estratégia separa três problemas:

1. **Onde prever:** uma árvore rasa divide o universo em folhas economicamente interpretáveis.
2. **O que prever:** uma regressão Ridge produz um ranking de retorno esperado dentro do universo elegível.
3. **Como monetizar:** a qualidade histórica da validação de cada folha ajusta o alpha, que é convertido em carteiras comparáveis sob custos.

```text
Dados point-in-time
→ features conhecidas na decisão
→ árvore rasa de regiões
→ score Ridge
→ IC de Spearman por folha
→ ICIR com shrinkage
→ alpha ajustado por confiança
→ benchmark com pesos iguais
→ carteira otimizada
→ backtest walk-forward líquido de custos
→ validação estatística e robustez
```

O alpha proposto é:

$$
\alpha_{i,t}=c_{f(i),t}\,z(\widehat r_{i,t+1}),
$$

em que $c_{f(i),t}\in[0,1]$ é a confiança estimada para a folha do ativo usando apenas observações anteriores à decisão.

A versão otimizada resolve, em linhas gerais:

$$
\max_w\;\alpha_t^\top w-\lambda w^\top\Sigma_t w-\gamma\lVert w-w_{t-1}\rVert_1,
$$

sujeita a limites de exposição bruta, concentração, liquidez, turnover e neutralidade financeira, de mercado e setorial.

## Decisões de pesquisa atuais

| Componente | Especificação inicial |
|---|---|
| Tipo | *Cross-sectional long-short* |
| Árvore | Rasa, profundidade máxima 2 ou 3 |
| Função da árvore | Formar regiões de previsibilidade, não prever diretamente o retorno |
| Modelo preditivo | Uma regressão Ridge para as folhas elegíveis |
| Score | Retorno previsto padronizado transversalmente |
| Qualidade por folha | IC de Spearman por período |
| Confiança | ICIR com shrinkage, piso de volatilidade e limite entre 0 e 1 |
| Benchmark principal | Long no decil superior e short no inferior, com pesos iguais |
| Carteira principal | Mesma seleção, com pesos otimizados |
| Risco | Covariância com shrinkage; modelo fatorial é uma extensão possível |
| Rebalanceamento inicial | Mensal, sujeito a validação |
| Validação | Walk-forward com treino, validação e teste temporalmente separados |

Universo, fonte de dados, horizonte do alvo, defasagens de publicação, janela histórica, custos, limites de carteira e hiperparâmetros ainda precisam ser definidos antes da implementação. Essas escolhas devem ser registradas como configuração do experimento, nunca inferidas retrospectivamente a partir do teste.

## Comparações obrigatórias

O modelo completo só será considerado útil se superar alternativas mais simples após custos:

| Variante | Pergunta respondida |
|---|---|
| Ridge no universo inteiro | A árvore agrega valor? |
| Folhas elegíveis com pesos iguais | O filtro de previsibilidade agrega valor? |
| Otimizador sem confiança por folha | O controle de risco agrega valor? |
| Confiança por IC médio | Estabilidade acrescenta informação? |
| ICIR sem shrinkage | O shrinkage reduz falsas descobertas? |
| ICIR com shrinkage | O modelo completo melhora o benchmark? |
| Folhas aleatórias | As regiões econômicas são melhores que divisões arbitrárias? |

A comparação central é **modelo completo versus pesos iguais nas folhas previsíveis**. A otimização não deve esconder a qualidade — ou a ausência de qualidade — do sinal.

## Validação mínima

Toda avaliação deve preservar a ordem temporal. A árvore, o Ridge, as transformações, o ICIR, a matriz de risco, os custos e os parâmetros da carteira devem ser ajustados apenas com informação disponível na data da decisão.

A primeira evidência empírica deve incluir:

- IC de Spearman por período e por folha, IC médio, ICIR e *hit rate*;
- retorno e Sharpe brutos e líquidos, drawdown, expected shortfall e turnover;
- exposições líquida, bruta, setorial e ao mercado, além de concentração;
- comparação com todos os benchmarks relevantes;
- estabilidade por subperíodo, liquidez, tamanho, setor e regime de volatilidade;
- Newey-West para a série de ICs, bootstrap em blocos, permutação e Deflated Sharpe Ratio;
- ablação separada de árvore, confiança, risco, custos e otimização.

## Documentação

| Arquivo | Papel |
|---|---|
| [`PLAN.md`](PLAN.md) | Plano de implementação, experimentos e produção do relatório |
| [`docs/E000_contract.md`](docs/E000_contract.md) | Contrato executável, relógio causal, features e testes do MVP |
| [`docs/E200_fixed_regions.md`](docs/E200_fixed_regions.md) | Protocolo, IC por região, confiança e decisão do portão E200/E210 |
| [`docs/E120_ridge_diagnostics.md`](docs/E120_ridge_diagnostics.md) | Ablações, IC entre/dentro, perdas, estabilidade e decisão sobre a árvore |
| [`docs/E300_shallow_tree.md`](docs/E300_shallow_tree.md) | Protocolo nested walk-forward, transferência das folhas e decisão E300/E310 |
| [`docs/E320_random_leaves.md`](docs/E320_random_leaves.md) | Permutação contra árvores placebo, p-valores e decisão sobre a segmentação |
| [`docs/E400_E420_portfolio_construction.md`](docs/E400_E420_portfolio_construction.md) | Custos, covariância, restrições, overlay de beta, otimização e decisão E400–E420 |
| [`docs/E500_final_validation.md`](docs/E500_final_validation.md) | Newey–West, bootstrap em blocos, DSR, CDI, estabilidade e decisão final E500 |
| [`docs/Estudo.md`](docs/Estudo.md) | Especificação conceitual detalhada, fórmulas, riscos e plano de validação |
| [`docs/Diretrizes Relatório FInal.md`](docs/Diretrizes%20Relatório%20FInal.md) | Transcrição das regras oficiais do relatório final |
| [`docs/Relatório Final.md`](docs/Relatório%20Final.md) | Fonte do relatório final em Markdown; atualmente vazia |
| [`AGENTS.md`](AGENTS.md) | Regras de trabalho e qualidade para colaboradores e agentes |
| [`CLAUDE.md`](CLAUDE.md) | Symlink para `AGENTS.md`; edite sempre `AGENTS.md`, nunca o link |

## Restrições do relatório final

Segundo as diretrizes atuais, a entrega deve ser um PDF anônimo, em português, horizontal 16:9, legível sem zoom e com no máximo cinco páginas — incluindo capa, referências e apêndices. Não haverá apresentação oral nem consulta a código ou links externos.

O conteúdo será desenvolvido em `docs/Relatório Final.md`. A diagramação e a conversão para o formato final serão realizadas posteriormente pelo responsável pelo projeto.

O relatório também precisa:

- cobrir conceito (20%), modelagem (20%), backtest (15%), resultados (15%), conclusão (10%), uso de IA generativa (15%) e identidade do robô (5%);
- apresentar nome, identidade visual e explicação do robô/estratégia;
- priorizar gráficos, tabelas e síntese; muito mais de 750 palavras é um sinal de excesso;
- omitir nomes, equipe, universidade, logotipos e qualquer elemento identificável.

## Próximos passos

1. Congelar o candidato momentum e obter uma avaliação realmente intocada ou corrigida
   pelos seis testes de `E120`.
2. Substituir/conciliar retornos Yahoo com eventos B3/CVM e incorporar setor PIT e borrow.
3. Calibrar custos, borrow, hedge negociável e setor com fontes históricas PIT.
4. Preservar E410/E420 como resultado negativo, sem retunar no mesmo teste.
5. Substituir o universo ex post por cadastro/composições históricas quando disponível.
6. Diagramar `docs/Relatório Final.md` em PDF anônimo 16:9 com no máximo cinco páginas.

## Estrutura prevista

Os diretórios abaixo representam a arquitetura pretendida e devem ser criados conforme a implementação avançar:

```text
.
├── README.md
├── AGENTS.md
├── docs/
├── data/                 # não versionar dados brutos ou proprietários
├── configs/              # configurações reproduzíveis de experimentos
├── notebooks/            # exploração; lógica final deve migrar para src/
├── reports/              # artefatos pequenos e selecionados
├── src/
│   ├── data/
│   ├── features/
│   ├── models/
│   ├── portfolio/
│   ├── backtest/
│   ├── validation/
│   └── visualization/
└── tests/
```

## Reprodutibilidade

Cada experimento deverá registrar versões de dados, universo, calendário, horizonte do alvo, defasagens, períodos de treino/validação/teste, features, transformações, hiperparâmetros, custos, restrições, seed, variantes comparadas e métricas. Até que essa trilha exista e o backtest seja executado, qualquer afirmação de desempenho deve ser tratada como hipótese.

## Commits

O projeto usa Conventional Commits exclusivamente no formato:

```text
<type>: <short description>
```

Não utilizar escopo no cabeçalho do commit.
