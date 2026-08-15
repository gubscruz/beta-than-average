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
- [x] Scaffold inicial, contrato em rascunho e validações temporais implementados.
- [x] Registro do uso de IA iniciado.
- [x] Mercado, fonte, universo, horizonte e custos definidos para o piloto exploratório.
- [x] Infraestrutura inicial e painel mensal de modelagem implementados.
- [x] Primeiro benchmark executado.
- [ ] Hipótese de previsibilidade condicional testada.
- [ ] Relatório final redigido com resultados reproduzíveis.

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
| Mercado | Ações listadas nos EUA | Piloto definido |
| Fonte dos dados | `yfinance` 1.6.0 | Piloto definido |
| Universo | Snapshot estático do S&P 500 atual, com viés de sobrevivência declarado | Piloto definido |
| Frequência | Mensal | Piloto definido |
| Horizonte do alvo | Retorno total futuro de um mês menos média cross-sectional | Piloto definido |
| Execução | Próxima abertura após a observação no fechamento mensal | Piloto definido |
| Features v0 | Liquidez, volatilidade, momentum e momentum residual | Piloto definido |
| Features posteriores | SUE, valuation e atenção, apenas se point-in-time | Pendente |
| Modelo | Ridge único | Definido |
| Benchmark | Long D10, short D1, pesos iguais | Definido |
| Custos v0 | Sensibilidade de 5, 10 e 25 bps por dólar negociado | Piloto definido |
| Walk-forward | Treino, validação e teste separados | Definido |

## 5. Fases de implementação

### Fase 0 — Contrato experimental

Objetivo: remover ambiguidades antes de observar performance.

- [x] Escolher mercado e fonte de dados.
- [x] Definir calendário, universo estático do piloto e regra de liquidez.
- [x] Definir timestamps de observação, decisão, execução e realização do alvo.
- [x] Definir o alvo e sua neutralização cross-sectional.
- [x] Definir janelas iniciais de treino, validação e teste.
- [x] Definir política para dados ausentes, anomalias e defasagens.
- [x] Definir custos, tratamento inicial de borrow e restrições disponíveis.
- [x] Criar o rascunho da configuração `E000_contract` com pendências explícitas.
- [x] Resolver as pendências e congelar `E000_contract` antes de interpretar resultados.

Entregáveis:

- contrato experimental legível;
- esquema das tabelas de entrada;
- dicionário de features com unidade, frequência e disponibilidade temporal.

Critério de aceite: para qualquer linha ativo-data, deve ser possível explicar exatamente quais informações estavam disponíveis e quando a posição seria executada.

### Fase 1 — Estrutura e dados

Objetivo: construir uma base point-in-time testável.

- [x] Criar estrutura mínima de `src/`, `tests/`, `configs/`, `data/` e `reports/`.
- [x] Configurar ambiente e dependências reproduzíveis.
- [x] Implementar ingestão sem versionar dados brutos.
- [x] Ajustar preços e retornos por fator auditável, preservando os valores brutos.
- [ ] Substituir o universo estático por histórico sem survivorship bias antes de alegações finais.
- [x] Implementar calendário de rebalanceamento mensal baseado no SPY.
- [x] Implementar features v0 apenas com dados observáveis.
- [x] Implementar alvo futuro sem incluí-lo na matriz de features.
- [x] Validar chaves ativo-data, duplicatas, cobertura e monotonicidade temporal.

Testes mínimos:

- [x] alinhamento entre feature, execução e retorno futuro;
- [x] rejeição de features disponíveis após o cutoff;
- [ ] entrada e saída histórica de ativos do universo;
- [x] estabilidade das features sob truncamento do fim da amostra;
- [x] detecção de uma feature sintética deliberadamente vazada.
- [x] continuidade do preço ajustado em evento corporativo sintético.

Critério de aceite: o dataset de modelagem pode ser reconstruído a partir da configuração, passa nos testes temporais e gera um relatório de qualidade dos dados.

### Fase 2 — Benchmark Ridge

Objetivo: verificar se existe sinal antes de procurar regiões de previsibilidade.

- [x] Implementar preprocessamento ajustado somente dentro de cada janela.
- [x] Treinar Ridge em walk-forward.
- [x] Padronizar scores transversalmente em cada data.
- [x] Calcular IC de Spearman por período no universo inteiro.
- [x] Formar long D10 e short D1 com pesos iguais.
- [x] Calcular retorno bruto, retorno líquido e turnover.
- [ ] Comparar com sinais individuais simples, quando aplicável.
- [ ] Executar ablação das features v0.

Experimento principal: `E100_ridge_global`.

Estado do portão: **avançar com cautela**. O teste intocado apresentou sinal descritivo positivo, mas duas das oito janelas anuais tiveram IC médio negativo. As ablações e a inferência temporal continuam obrigatórias antes de atribuir estabilidade ao sinal ou iniciar seleção flexível de regiões.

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

- [ ] Definir poucas grades econômicas antes de medir seus resultados.
- [ ] Começar por tamanho × liquidez e volatilidade × momentum residual.
- [ ] Adicionar SUE × liquidez somente com datas de publicação confiáveis.
- [ ] Calcular IC por região e período usando scores fora da amostra.
- [ ] Impor número mínimo de ativos e períodos por região.
- [ ] Estimar IC médio, dispersão, hit rate e ICIR.
- [ ] Aplicar shrinkage simples à confiança das regiões.
- [ ] Comparar Ridge global, regiões elegíveis e confiança contínua, todos com pesos iguais.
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

- [ ] Definir formalmente o objetivo usado para construir a árvore.
- [ ] Restringir profundidade, variáveis candidatas e tamanho mínimo das folhas.
- [ ] Ajustar a árvore apenas no treino e congelá-la durante validação/teste de cada rodada.
- [ ] Calcular IC das folhas usando previsões fora da amostra.
- [ ] Implementar ICIR com shrinkage, piso no denominador e confiança entre 0 e 1.
- [ ] Comparar IC médio, ICIR bruto e ICIR com shrinkage.
- [ ] Comparar árvores econômicas com folhas aleatórias de tamanhos semelhantes.
- [ ] Avaliar estabilidade dos splits e das folhas entre janelas.

Experimentos principais:

- `E300_shallow_tree`;
- `E310_leaf_icir`;
- `E320_random_leaves`.

Critério de aceite: a árvore deve produzir regiões compreensíveis e melhorar as regiões fixas ou oferecer síntese semelhante com estabilidade comparável. Caso contrário, regiões fixas permanecem como modelo principal.

### Fase 5 — Custos, risco e construção da carteira

Objetivo: testar se a monetização sofisticada acrescenta valor ao sinal validado.

- [ ] Refinar custos por liquidez, spread, impacto e borrow conforme os dados.
- [ ] Implementar covariância com shrinkage.
- [ ] Implementar limites de exposição bruta, ativo, setor, liquidez, short e turnover.
- [ ] Implementar neutralidade financeira, de mercado e setorial.
- [ ] Registrar infeasibilidade e relaxamentos de restrições.
- [ ] Implementar o otimizador com penalizações de risco e turnover.
- [ ] Comparar pesos iguais, risco simples e otimização completa sob os mesmos custos.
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

### Fase 6 — Validação final e robustez

Objetivo: estimar a força e os limites da evidência.

- [ ] Executar Newey-West sobre a série temporal de ICs.
- [ ] Executar bootstrap em blocos para métricas do portfólio.
- [ ] Executar permutação de scores/folhas preservando a estrutura temporal adequada.
- [ ] Calcular Deflated Sharpe Ratio considerando as variantes testadas.
- [ ] Avaliar subperíodos, setores, tamanho, liquidez e regimes de volatilidade.
- [ ] Avaliar sensibilidade a custos e frequência de rebalanceamento.
- [ ] Consolidar todos os experimentos tentados, inclusive resultados negativos.
- [ ] Executar novamente o pipeline completo a partir de uma configuração limpa.

Experimento principal: `E500_final_validation`.

Critério de aceite: resultados reproduzidos de ponta a ponta, limitações conhecidas e conclusão proporcional à evidência.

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

- [ ] Auditar causalidade, alinhamento temporal, universo, defasagens e possíveis canais de vazamento.
- [ ] Verificar independência entre treino, calibração da confiança e teste.
- [ ] Auditar múltiplos testes, graus de liberdade, seleção de variantes e uso correto do Deflated Sharpe Ratio.
- [ ] Questionar tamanho amostral, dependência temporal/cross-sectional, erros-padrão e poder estatístico.
- [ ] Tentar explicar o resultado por fatores, setores, tamanho, liquidez, concentração ou períodos isolados.
- [ ] Estressar custos, slippage, borrow, turnover, capacidade e disponibilidade de shorts.
- [ ] Procurar sensibilidade excessiva a janelas, hiperparâmetros, filtros, seeds e exclusão de observações.
- [ ] Reproduzir uma amostra dos resultados a partir das configurações, sem depender de estado local oculto.
- [ ] Confrontar cada afirmação do relatório com o artefato empírico que a sustenta.
- [ ] Arquivar os prompts, pacotes de contexto e respostas dos subagentes para tornar o review auditável.
- [ ] Registrar achados como bloqueantes, materiais ou menores, com evidência e ação recomendada.
- [ ] Responder a todos os achados: corrigir, testar novamente, limitar a conclusão ou justificar a não adoção.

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
- [x] Manter uma tabela de proveniência ligando cada afirmação ao experimento correspondente.
- [ ] Selecionar gráficos pela capacidade de responder às perguntas centrais, não pela aparência.
- [ ] Priorizar resultados líquidos e comparações incrementais.
- [ ] Dedicar espaço explícito a limitações e resultados negativos relevantes.
- [ ] Confirmar anonimato, português, cobertura dos sete critérios e ausência de dependência de links ou materiais externos.
- [ ] Tratar um texto muito acima de 750 palavras como sinal de que a síntese precisa ser revista, não como limite formal.
- [ ] Revisar consistência entre texto, tabelas, configurações e artefatos finais.
- [ ] Fazer a síntese final apenas quando `E500_final_validation` e `E550_adversarial_review` estiverem concluídos.

## 10. Registro do uso de IA generativa

O registro em `docs/Registro de IA.md` deve ser mantido durante a implementação, não reconstruído no fim. Para cada contribuição relevante, anotar:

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

- [ ] o pipeline completo for reconstruído por configuração;
- [ ] todos os dados e transformações respeitarem o tempo da decisão;
- [ ] o benchmark de pesos iguais estiver documentado;
- [ ] cada camada tiver uma ablação comparável;
- [ ] custos e exposições forem reportados de forma consistente;
- [ ] a robustez estatística e econômica tiver sido avaliada;
- [ ] pelo menos um review adversarial tiver sido concluído e não houver achados bloqueantes abertos;
- [ ] resultados negativos e limitações estiverem registrados;
- [ ] cada afirmação empírica do relatório apontar para um experimento;
- [ ] o uso de IA estiver documentado com exemplos e validação humana;
- [ ] a conclusão responder diretamente às três perguntas do objetivo.

## 12. Próxima ação

Concluir a **Fase 2** com um protocolo congelado de ablação (`E110_ridge_ablation`): quatro modelos leave-one-feature-out e quatro sinais individuais, todos nas mesmas janelas e sob os mesmos custos do E100. Em seguida, executar os diagnósticos temporais já previstos, sem usar o teste para escolher variantes, antes de iniciar `E200_fixed_regions`.
