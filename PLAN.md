# Plano de implementação e relatório

## 1. Objetivo

Implementar e avaliar o **Mosaico de Predizibilidade Condicional**, produzindo evidência reproduzível para responder a três perguntas:

1. Um Ridge simples gera sinal cross-sectional fora da amostra?
2. A qualidade desse sinal varia de forma persistente entre regiões interpretáveis do mercado?
3. Usar essa previsibilidade condicional melhora uma carteira long-short com relação ao benchmark de pesos iguais, após custos?

O desenvolvimento será orientado ao relatório: cada etapa deve produzir uma decisão verificável, uma tabela ou um gráfico potencialmente útil em `docs/Relatório Final.md`. Complexidade sem contribuição demonstrável não será incorporada ao modelo principal.

## 2. Estado inicial

- [x] Tese e arquitetura conceitual documentadas em `docs/Estudo.md`.
- [x] Regras da entrega transcritas em `docs/Diretrizes Relatório FInal.md`.
- [x] README e invariantes do projeto atualizados.
- [x] Mercado, dados, universo, horizonte e custos definidos para o MVP em `E000_contract`.
- [x] Infraestrutura mínima de pesquisa implementada.
- [x] Primeiro benchmark executado (`E100_ridge_global`).
- [x] Primeira hipótese de previsibilidade condicional testada; regiões fixas não foram suportadas.
- [x] Ridge diagnosticado por feature, efeito entre/dentro, perdas e subperíodos (`E120`).
- [x] Momentum materializado como candidato pós-diagnóstico, sem alegação de validação (`E130`).
- [x] Árvore rasa causal e confiança por folha executadas (`E300/E310`).
- [x] Árvore econômica comparada com 1.000 árvores placebo (`E320`).
- [x] Construção de carteira e validação estatística executadas (`E400–E500`).
- [x] Review adversarial concluído e achados resolvidos ou explicitamente limitados (`E550`).
- [x] Relatório final redigido com 688 palavras, cinco páginas e três figuras selecionadas.

## 3. Princípios de execução

- Começar pelo menor experimento capaz de rejeitar a tese.
- Preservar causalidade point-in-time em todas as etapas.
- Separar sinal, regiões, confiança, risco, custos e construção da carteira.
- Usar o long-short com pesos iguais como benchmark principal.
- Adicionar árvore e otimização somente após validar as camadas anteriores.
- Registrar resultados negativos e configurações descartadas.
- Não inserir no relatório números que não possam ser reproduzidos por um experimento versionado.

## 4. Decisões necessárias antes do primeiro backtest

Estas decisões devem ser documentadas em uma configuração inicial, sem escolha retrospectiva a partir dos resultados:

| Decisão | Proposta inicial | Estado |
|---|---|---|
| Mercado | A definir conforme dados disponíveis | Pendente |
| Fonte dos dados | A definir | Pendente |
| Universo | Ações com histórico e liquidez mínimos | Pendente |
| Frequência | Mensal | Proposta |
| Horizonte do alvo | Retorno residual no mês seguinte | Proposta |
| Execução | Após a observação das features, com defasagem explícita | Pendente |
| Features v0 | Tamanho, liquidez, volatilidade e momentum residual | Proposta |
| Features posteriores | SUE, valuation e atenção, apenas se point-in-time | Pendente |
| Modelo | Ridge único | Definido |
| Benchmark | Long D10, short D1, pesos iguais | Definido |
| Custos v0 | Modelo simples por turnover, parametrizado | Pendente |
| Walk-forward | Treino, validação e teste separados | Definido |

## 5. Fases de implementação

### Fase 0 — Contrato experimental

Objetivo: remover ambiguidades antes de observar performance.

- [ ] Escolher mercado e fonte de dados.
- [ ] Definir calendário, universo histórico e regra de liquidez.
- [ ] Definir timestamps de observação, decisão, execução e realização do alvo.
- [ ] Definir retorno bruto ou residual e o método de residualização.
- [ ] Definir janelas iniciais de treino, validação e teste.
- [ ] Definir política para dados ausentes, outliers e defasagens.
- [ ] Definir custos, borrow e restrições disponíveis nos dados.
- [ ] Criar a configuração `E000_contract` com todas as decisões.

Entregáveis:

- contrato experimental legível;
- esquema das tabelas de entrada;
- dicionário de features com unidade, frequência e disponibilidade temporal.

Critério de aceite: para qualquer linha ativo-data, deve ser possível explicar exatamente quais informações estavam disponíveis e quando a posição seria executada.

### Fase 1 — Estrutura e dados

Objetivo: construir uma base point-in-time testável.

- [ ] Criar estrutura mínima de `src/`, `tests/`, `configs/`, `data/` e `reports/`.
- [ ] Configurar ambiente e dependências reproduzíveis.
- [ ] Implementar ingestão sem versionar dados brutos.
- [ ] Ajustar preços e retornos para eventos corporativos conforme a fonte.
- [ ] Construir universo histórico sem survivorship bias.
- [ ] Implementar calendário de rebalanceamento mensal.
- [ ] Implementar features v0 apenas com dados observáveis.
- [ ] Implementar alvo futuro sem incluí-lo na matriz de features.
- [ ] Validar chaves ativo-data, duplicatas, cobertura e monotonicidade temporal.

Testes mínimos:

- alinhamento entre feature, execução e retorno futuro;
- ausência de observações posteriores ao cutoff;
- entrada e saída histórica de ativos do universo;
- estabilidade dos resultados sob truncamento do fim da amostra;
- detecção de uma feature sintética deliberadamente vazada.

Critério de aceite: o dataset de modelagem pode ser reconstruído a partir da configuração, passa nos testes temporais e gera um relatório de qualidade dos dados.

### Fase 2 — Benchmark Ridge

Objetivo: verificar se existe sinal antes de procurar regiões de previsibilidade.

- [ ] Implementar preprocessamento ajustado somente dentro de cada janela.
- [ ] Treinar Ridge em walk-forward.
- [ ] Padronizar scores transversalmente em cada data.
- [ ] Calcular IC de Spearman por período no universo inteiro.
- [ ] Formar long D10 e short D1 com pesos iguais.
- [ ] Calcular retorno bruto, retorno líquido e turnover.
- [x] Comparar com sinais individuais simples, quando aplicável.
- [x] Executar ablação das features v0.

Experimento principal: `E100_ridge_global`.

Artefatos para o relatório:

- série temporal e distribuição do IC;
- retorno acumulado bruto e líquido;
- tabela de IC médio, ICIR, hit rate, Sharpe, drawdown e turnover;
- contribuição e estabilidade das features.

Portão de decisão:

- **Avançar:** há sinal fora da amostra economicamente utilizável ou evidência suficiente para estudar sua heterogeneidade.
- **Revisar:** o resultado depende de um único período, apresenta custos proibitivos ou desaparece em testes básicos.
- **Interromper:** não há sinal reproduzível após um conjunto pequeno e previamente definido de especificações.

### Fase 3 — Mosaico v0 com regiões fixas

Objetivo: testar a hipótese central sem permitir que uma árvore escolha cortes oportunistas.

- [x] Definir uma grade econômica antes de medir seus resultados.
- [x] Testar liquidez × volatilidade com quatro regiões e cortes na mediana.
- [ ] Adicionar SUE × liquidez somente com datas de publicação confiáveis.
- [x] Calcular IC por região e período usando scores fora da amostra.
- [x] Impor número mínimo de ativos e períodos por região.
- [x] Estimar IC médio, dispersão, hit rate e ICIR.
- [x] Aplicar shrinkage simples à confiança das regiões.
- [ ] Comparar Ridge global, regiões elegíveis e confiança contínua, todos com pesos iguais. Global e confiança contínua concluídos; filtro puro permanece pendente e não será ajustado pelo teste.
- [ ] Medir transição dos ativos entre regiões.

Experimentos principais:

- `E200_fixed_regions`;
- `E210_fixed_regions_shrinkage`.

Artefatos para o relatório:

- heatmap de IC por região e período;
- IC e intervalo de confiança por região;
- cobertura, estabilidade e transição entre regiões;
- curva acumulada e tabela de ablação contra o Ridge global.

Portão de decisão:

- **Avançar para árvore:** a heterogeneidade é persistente, interpretável e melhora o benchmark após custos.
- **Manter regiões fixas:** os grupos econômicos funcionam, mas uma árvore não é necessária.
- **Retornar ao sinal:** as diferenças entre regiões são instáveis ou explicadas por amostra pequena.

### Fase 4 — Árvore rasa e confiança por folha

Objetivo: aprender regiões interpretáveis sem contaminar sua avaliação.

- [x] Definir formalmente o objetivo usado para construir a árvore.
- [x] Restringir profundidade, variáveis candidatas e tamanho mínimo das folhas.
- [x] Ajustar a árvore apenas no treino e congelá-la durante validação/teste de cada rodada.
- [x] Calcular IC das folhas usando previsões fora da amostra.
- [x] Implementar ICIR com shrinkage, piso no denominador e confiança entre 0 e 1.
- [x] Comparar IC médio, ICIR bruto e ICIR com shrinkage.
- [x] Comparar árvores econômicas com folhas aleatórias de tamanhos semelhantes.
- [x] Avaliar estabilidade dos splits e das folhas entre janelas.

Experimentos principais:

- `E300_shallow_tree`;
- `E310_leaf_icir`;
- `E320_random_leaves`.

Critério de aceite: a árvore deve produzir regiões compreensíveis e melhorar o momentum
global ou oferecer síntese semelhante com estabilidade comparável. O filtro passou de
forma preliminar; a ponderação contínua falhou. A separação de IC superou 96,2% das
árvores placebo, mas o incremento de Sharpe não foi significativo.

### Fase 5 — Custos, risco e construção da carteira

Objetivo: testar se a monetização sofisticada acrescenta valor ao sinal validado.

- [x] Implementar cenários explícitos de negociação e borrow; calibração histórica segue pendente.
- [x] Implementar covariância com shrinkage.
- [x] Implementar limites de exposição bruta, ativo, folha, liquidez, short e turnover.
- [ ] Implementar limite e neutralidade setorial quando houver classificação PIT.
- [x] Implementar neutralidade financeira e de mercado; beta usa overlay de índice + caixa.
- [x] Registrar infeasibilidade e relaxamentos de restrições.
- [x] Implementar o otimizador com penalizações de risco e turnover.
- [x] Comparar pesos iguais, risco simples e otimização completa sob os mesmos custos.
- [ ] Avaliar sensibilidade a lambda, gamma e limites sem escolher parâmetros pelo teste final.

Experimentos principais:

- `E400_equal_weight_costed`;
- `E410_risk_controlled`;
- `E420_optimized`.

Artefatos para o relatório:

- comparação incremental das carteiras;
- retorno líquido, drawdown e turnover;
- exposições e concentração;
- fronteira entre retorno líquido, risco e giro.

Critério de aceite: o otimizador só integra o modelo principal se melhorar o perfil líquido de risco sem depender de posições extremas ou parâmetros frágeis.

Resultado: **não passou**. E400 teve Sharpe 0,556; E410, 0,468; E420, 0,426 no cenário
primário. E410/E420 reduziram volatilidade e E420 reduziu drawdown/turnover, mas não
melhoraram a eficiência líquida. Pesos iguais permanecem como especificação principal.

### Fase 6 — Validação final e robustez

Objetivo: estimar a força e os limites da evidência.

- [x] Executar Newey-West sobre a série temporal de ICs.
- [x] Executar bootstrap em blocos para métricas do portfólio.
- [x] Executar permutação de scores/folhas preservando a estrutura temporal adequada.
- [x] Calcular Deflated Sharpe Ratio considerando as variantes testadas.
- [x] Avaliar subperíodos, liquidez e regimes de estresse; setor e tamanho seguem sem dados PIT.
- [x] Avaliar sensibilidade a custos; frequência alternativa segue bloqueada pelos labels mensais.
- [x] Consolidar 12 variantes distintas, inclusive resultados negativos.
- [x] Reexecutar todas as camadas a partir das configurações e do painel processado auditado.
- [x] Reexecutar também a aquisição bruta Yahoo com `--rebuild-data` antes da entrega; 12 tickers indisponíveis foram registrados.

Experimento principal: `E500_final_validation`.

Critério de aceite: resultados reproduzidos de ponta a ponta, limitações conhecidas e conclusão proporcional à evidência.

Resultado pós-E550: o ranking exploratório manteve `IC=0,0890` e momentum teve Holm
`p=0,000115` dentro das seis ablações. A árvore teve `p̂=0,039`, mas o limite Monte Carlo
95% alcançou `0,0518` e o portão conservador falhou. A monetização também não passou:
retorno `p=0,0807`, Sharpe bootstrap `[-0,188; 1,394]` e DSR `14,9%`.

### Fase 7 — Review adversarial

Objetivo: tentar invalidar a estratégia e a narrativa do relatório antes de considerá-las concluídas.

O review deve usar subagentes iniciados com contexto limpo, sem o histórico da conversa ou a narrativa construída durante o desenvolvimento. Cada subagente receberá somente um pacote padronizado contendo o protocolo congelado, o registro completo de experimentos, o código, as configurações, os resultados e o rascunho do relatório. Os prompts devem pedir tentativas de refutação, sem orientar os revisores a confirmar a tese.

O round terá, no mínimo, três revisões independentes e somente leitura:

| Subagente | Foco adversarial |
|---|---|
| Metodologia | Causalidade, vazamento, amostras, universo e reprodutibilidade |
| Estatística | Dependência, poder, múltiplos testes, inferência e robustez |
| Portfólio e narrativa | Custos, exposições, capacidade e aderência das conclusões às evidências |

O agente principal não deve antecipar suas próprias conclusões nos prompts. Depois das revisões independentes, ele consolida achados duplicados, preserva discordâncias relevantes e coordena correções. Os subagentes não alteram código, resultados ou documentação durante o review.

- [x] Auditar causalidade, alinhamento temporal, universo, defasagens e possíveis canais de vazamento.
- [x] Verificar independência entre treino, calibração da confiança e teste.
- [x] Auditar múltiplos testes, graus de liberdade, seleção de variantes e uso correto do Deflated Sharpe Ratio.
- [x] Questionar tamanho amostral, dependência temporal/cross-sectional, erros-padrão e poder estatístico.
- [x] Tentar explicar o resultado por fatores, setores, tamanho, liquidez, concentração ou períodos isolados.
- [x] Estressar custos, slippage, borrow, turnover, capacidade e disponibilidade de shorts.
- [x] Procurar sensibilidade excessiva a janelas, hiperparâmetros, filtros, seeds e exclusão de observações.
- [x] Reproduzir uma amostra dos resultados e adicionar hashes contra estado local oculto.
- [x] Confrontar cada afirmação do relatório com o artefato empírico que a sustenta.
- [x] Arquivar os prompts, pacotes de contexto e respostas dos subagentes para tornar o review auditável.
- [x] Registrar achados como bloqueantes, materiais ou menores, com evidência e ação recomendada.
- [x] Responder a todos os achados: corrigir, testar novamente ou limitar a conclusão.

Experimento/revisão principal: `E550_adversarial_review`.

Entregáveis:

- relatório adversarial com hipótese de falha, teste realizado, evidência e severidade;
- parecer individual de cada subagente e síntese produzida pelo agente principal;
- tabela de respostas e resolução dos achados;
- lista explícita de mudanças no modelo, nos resultados ou na narrativa;
- nova execução de `E500_final_validation` quando uma correção material afetar o pipeline.

Critério de aceite: nenhum achado bloqueante aberto; achados materiais corrigidos ou refletidos como limitações explícitas; resultados centrais reproduzidos após qualquer mudança. Pelo menos um round completo é obrigatório. Um novo round deve ser realizado se a revisão provocar alteração substancial no sinal, no backtest ou na conclusão.

## 6. Ordem dos experimentos

| Ordem | ID | Pergunta |
|---:|---|---|
| 1 | `E000_contract` | Qual é o protocolo congelado? |
| 2 | `E100_ridge_global` | Existe sinal cross-sectional? |
| 3 | `E200_fixed_regions` | O sinal varia entre regiões econômicas? |
| 4 | `E210_fixed_regions_shrinkage` | A confiança ajustada melhora pesos iguais? |
| 5 | `E300_shallow_tree` | Uma árvore encontra regiões melhores ou mais compactas? |
| 6 | `E310_leaf_icir` | Estabilidade por folha agrega valor? |
| 7 | `E320_random_leaves` | A estrutura econômica supera o acaso? |
| 8 | `E400_equal_weight_costed` | O benchmark sobrevive a custos realistas? |
| 9 | `E410_risk_controlled` | Controle simples de risco melhora a carteira? |
| 10 | `E420_optimized` | A otimização agrega valor incremental? |
| 11 | `E500_final_validation` | O resultado é robusto e reproduzível? |
| 12 | `E550_adversarial_review` | Revisores independentes conseguem invalidar o método, o resultado ou a narrativa? |

## 7. Registro de cada experimento

Cada execução deve preservar:

- ID e objetivo;
- hipótese e critério de decisão definidos antes da execução;
- revisão do código e versão dos dados;
- configuração completa;
- períodos de treino, validação e teste;
- métricas brutas e líquidas;
- exposições e violações de restrições;
- gráficos e tabelas gerados;
- conclusão: avançar, revisar ou rejeitar;
- relação com experimentos anteriores.

Uma tabela-resumo deve permitir rastrear todas as variantes consideradas para evitar seleção retrospectiva dos melhores resultados.

## 8. Plano do relatório

O conteúdo será escrito progressivamente em `docs/Relatório Final.md`. A diagramação e a conversão para o formato final serão tratadas posteriormente pelo responsável pelo projeto.

As cinco seções abaixo organizam o conteúdo e não impõem uma seção por página nem uma ordem visual obrigatória. A estrutura final poderá ser condensada, desde que cubra os critérios oficiais dentro do limite total.

### Seção 1 — Tese e identidade

Objetivo: explicar em poucos segundos o problema e o diferencial.

Conteúdo esperado:

- nome **Mosaico de Predizibilidade Condicional**;
- hipótese de previsibilidade heterogênea;
- explicação do nome e identidade do robô;
- diagrama curto: região → score → confiança → carteira.

Fonte de evidência: estudo conceitual e decisões de `E000_contract`.

### Seção 2 — Dados e modelagem

Objetivo: mostrar como a hipótese se transforma em um sinal sem vazamento.

Conteúdo esperado:

- universo, período, frequência e features;
- separação entre árvore e Ridge;
- definição de IC, ICIR, shrinkage e alpha ajustado;
- protocolo walk-forward.

Fonte de evidência: `E000`, `E100`, `E200` e `E300`.

### Seção 3 — Backtest e construção da carteira

Objetivo: tornar o teste auditável e economicamente plausível.

Conteúdo esperado:

- calendário e janelas temporais;
- benchmark long-short de pesos iguais;
- custos, turnover, risco e restrições;
- variantes comparadas.

Fonte de evidência: `E400`, `E410` e `E420`.

### Seção 4 — Resultados e ablações

Objetivo: concentrar a evidência principal e mostrar de onde vem o resultado.

Conteúdo esperado:

- heatmap de previsibilidade;
- curva acumulada e drawdown líquidos;
- tabela de métricas essenciais;
- ablação Ridge → regiões → confiança → risco → otimização;
- estabilidade e significância.

Fonte de evidência: `E100` a `E500`, revisada em `E550`.

### Seção 5 — Conclusão, limitações e IA generativa

Objetivo: apresentar uma conclusão proporcional aos testes e registrar o processo.

Conteúdo esperado:

- resposta às três perguntas centrais;
- limitações de dados, modelo e execução;
- próximos passos com maior benefício esperado;
- usos concretos de IA, valor agregado, validação humana e limitações.

Fonte de evidência: registro consolidado, testes negativos, `E550_adversarial_review` e diário de uso de IA.

## 9. Fluxo de redação do relatório

- [x] Criar primeiro o esqueleto conceitual, sem números ilustrativos apresentados como resultados.
- [x] Inserir cada resultado somente após o experimento ser reproduzido.
- [x] Manter proveniência pelos IDs E000–E550 e relatórios de experimento.
- [x] Selecionar gráficos pela capacidade de responder às perguntas centrais, não pela aparência.
- [x] Priorizar resultados líquidos e comparações incrementais.
- [x] Dedicar espaço explícito a limitações e resultados negativos relevantes.
- [x] Confirmar anonimato, português, cobertura dos sete critérios e ausência de dependência de links externos.
- [x] Condensar o relatório para 688 palavras em cinco blocos/páginas.
- [x] Revisar consistência entre texto, tabelas, configurações e artefatos finais.
- [x] Fazer a síntese final após `E500_final_validation` e `E550_adversarial_review`.

## 10. Registro do uso de IA generativa

O registro deve começar durante a implementação, não no fim. Para cada contribuição relevante, anotar:

| Campo | Conteúdo |
|---|---|
| Data e etapa | Quando e em qual experimento a IA foi usada |
| Tarefa | Ideação, código, teste, diagnóstico, análise ou redação |
| Contribuição | O que foi proposto ou produzido |
| Validação humana | Como a saída foi verificada |
| Decisão | Aceita, modificada ou rejeitada, com justificativa |
| Valor agregado | Tempo poupado ou melhoria obtida |
| Limitação | Erro, incerteza ou risco identificado |

O relatório deve usar poucos exemplos concretos e verificáveis, incluindo pelo menos um caso em que uma sugestão da IA foi corrigida ou rejeitada.

## 11. Definição de concluído

O projeto estará pronto para o relatório quando:

- [x] o pipeline completo for reconstruído por configuração;
- [x] os canais causais corrigíveis estiverem cobertos por contrato e teste;
- [x] o benchmark de pesos iguais estiver documentado;
- [x] cada camada tiver uma ablação comparável;
- [x] custos e exposições forem reportados com seu escopo e limitações;
- [x] a robustez estatística e econômica tiver sido avaliada;
- [x] pelo menos um review adversarial tiver sido concluído e bloqueios de pesquisa forem resolvidos ou limitarem a conclusão;
- [x] resultados negativos e limitações estiverem registrados;
- [x] cada afirmação empírica do relatório apontar para um experimento;
- [x] o uso de IA estiver documentado com exemplos e validação humana;
- [x] a conclusão responder diretamente às três perguntas do objetivo.

## 12. Próxima ação

Diagramar o conteúdo congelado de `docs/Relatório Final.md` em PDF anônimo, horizontal
16:9 e com no máximo cinco páginas. Não promover a estratégia sem holdout intocado,
universo/sector/borrow PIT, preços B3/CVM auditáveis, capacidade e hedge negociável.
