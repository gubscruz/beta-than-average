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
- [x] Hipótese de previsibilidade condicional testada e não validada para as grades especificadas.
- [x] Relatório consolidado com resultados reproduzíveis e revisão adversarial concluída.

## 3. Princípios de execução

- Começar pelo menor experimento capaz de rejeitar a tese.
- Preservar causalidade dos timestamps em todas as etapas e declarar componentes retrospectivos.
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
| Features posteriores | SUE, valuation e atenção, apenas se point-in-time | Omitidas: sem fonte pública point-in-time aceita |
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

Objetivo: construir uma base causalmente alinhada e tornar explícitas as limitações point-in-time.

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
- [x] Comparar com sinais individuais simples, quando aplicável.
- [x] Executar ablação das features v0.

Experimento principal: `E100_ridge_global`.

Estado do portão: **concluído com evidência exploratória**. E110 preservou o Ridge completo: nenhuma das oito variantes diferiu dele após Holm, enquanto o IC global foi positivo com erro HAC.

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

- [x] Definir poucas grades econômicas antes de medir seus resultados.
- [x] Usar liquidez × volatilidade e volatilidade × momentum residual; tamanho foi omitido sem market cap point-in-time.
- [x] Omitir SUE × liquidez por ausência de datas de publicação confiáveis na fonte aceita.
- [x] Calcular IC por região e período usando scores fora da amostra.
- [x] Impor número mínimo de ativos e períodos por região.
- [x] Estimar IC médio, dispersão, hit rate e ICIR.
- [x] Aplicar shrinkage simples à confiança das regiões.
- [x] Comparar Ridge global, regiões elegíveis e confiança contínua, todos com pesos iguais.
- [x] Medir transição dos ativos entre regiões.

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

Estado do portão: **retornar ao sinal**. Nenhuma região diferiu do IC global após Holm e todas as carteiras condicionais tiveram delta médio de retorno negativo no E210.

### Fase 4 — Árvore rasa e confiança por folha

Objetivo: aprender regiões interpretáveis sem contaminar sua avaliação.

- [x] Encerrar a fase sem implementar árvore: o portão de E210 não foi satisfeito.
- [x] Registrar `E300`, `E310` e `E320` como não executados para evitar seleção flexível após resultado negativo das grades fixas.

Experimentos principais:

- `E300_shallow_tree`;
- `E310_leaf_icir`;
- `E320_random_leaves`.

Critério de aceite: a árvore deve produzir regiões compreensíveis e melhorar as regiões fixas ou oferecer síntese semelhante com estabilidade comparável. Caso contrário, regiões fixas permanecem como modelo principal.

### Fase 5 — Custos, risco e construção da carteira

Objetivo: testar se a monetização sofisticada acrescenta valor ao sinal validado.

- [x] Avaliar custos e borrow por sensibilidades explícitas; dados históricos de spread/borrow permanecem indisponíveis.
- [x] Não implementar covariância com shrinkage após rejeição da camada condicional e do controle estrito.
- [x] Implementar limites de exposição bruta, ativo e setor no E410.
- [x] Implementar neutralidade financeira, de mercado e setorial no E410.
- [x] Registrar 25 meses inviáveis após a correção E550, sem relaxar restrições silenciosamente.
- [x] Não implementar E420: E410 reduziu significativamente o retorno e falhou seu portão.
- [x] Comparar pesos iguais e risco simples sob os mesmos custos.
- [x] Não explorar lambda/gamma ou limites após observar a inviabilidade da especificação congelada.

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

- [x] Executar Newey-West sobre a série temporal de ICs.
- [x] Executar bootstrap em blocos para métricas do portfólio.
- [x] Executar permutação transversal simplificada e teste conservador com deslocamentos circulares que preservam dependência temporal.
- [x] Calcular Deflated Sharpe Ratio com inventário e sensibilidade ao número assumido de tentativas.
- [x] Avaliar subperíodos, setores, liquidez e regimes de volatilidade; tamanho foi omitido sem market cap point-in-time.
- [x] Avaliar sensibilidade a custos, borrow e frequência de rebalanceamento.
- [x] Consolidar todos os experimentos tentados, inclusive resultados negativos.
- [x] Reconstruir painel e modelo retido byte a byte em diretório temporário limpo.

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

- [x] Auditar causalidade, alinhamento temporal, universo, defasagens e possíveis canais de vazamento.
- [x] Verificar independência entre treino, calibração da confiança e teste.
- [x] Auditar múltiplos testes, graus de liberdade, seleção de variantes e uso correto do Deflated Sharpe Ratio.
- [x] Questionar tamanho amostral, dependência temporal/cross-sectional, erros-padrão e poder estatístico.
- [x] Tentar explicar o resultado por fatores, setores, tamanho, liquidez, concentração ou períodos isolados.
- [x] Estressar custos, slippage, borrow, turnover, capacidade e disponibilidade de shorts.
- [x] Procurar sensibilidade excessiva a janelas, hiperparâmetros, filtros, seeds e exclusão de observações.
- [x] Reproduzir uma amostra dos resultados a partir das configurações, sem depender de estado local oculto.
- [x] Confrontar cada afirmação do relatório com o artefato empírico que a sustenta.
- [x] Arquivar os prompts, pacotes de contexto e respostas dos subagentes para tornar o review auditável.
- [x] Registrar achados como bloqueantes, materiais ou menores, com evidência e ação recomendada.
- [x] Responder a todos os achados: corrigir, testar novamente, limitar a conclusão ou justificar a não adoção.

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
| 8 | `E400_equal_weight_costed` | O benchmark mantém desempenho sob tarifas uniformes hipotéticas? |
| 9 | `E410_risk_controlled` | Controle simples de risco melhora a carteira? |
| 10 | `E420_optimized` | A otimização agrega valor incremental? |
| 11 | `E500_final_validation` | O resultado é robusto e reproduzível? |
| 12 | `E550_adversarial_review` | Revisores independentes conseguem invalidar o método, o resultado ou a narrativa? |

Status: E000, E100, E110, E200, E210, E410, E500 e E550 foram concluídos. E300–E320 e E420 foram encerrados sem execução pelos portões negativos anteriores; E400 está coberto pelos benchmarks de pesos iguais e custos de E100/E210. O resultado permanece exploratório pelas pendências de dados listadas na Fase 1.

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

Gráficos, imagens, diagramas e ilustrações devem ser incluídos sempre que ajudarem a explicar um conceito, tornar explícita uma hipótese, demonstrar visualmente uma ideia que se pretende comprovar ou apresentar evidência experimental. Cada visual deve ser identificado como conceitual ou empírico e, quando empírico, ligado à configuração ou ao artefato que o reproduz.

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
- [x] Selecionar visuais pela capacidade de responder às perguntas centrais, explicar conceitos ou tornar hipóteses testáveis mais concretas, não apenas pela aparência.
- [x] Identificar explicitamente cada visual como ilustração conceitual ou evidência empírica e registrar a proveniência dos visuais empíricos.
- [x] Priorizar resultados líquidos e comparações incrementais.
- [x] Dedicar espaço explícito a limitações e resultados negativos relevantes.
- [x] Confirmar anonimato, português, cobertura dos sete critérios e ausência de dependência de links ou materiais externos.
- [x] Revisar a extensão do texto; o rascunho consolidado tem cerca de 900 palavras antes da diagramação, sem limite formal de palavras.
- [x] Revisar consistência entre texto, tabelas, configurações e artefatos antes do review adversarial.
- [x] Fazer a síntese final apenas quando `E500_final_validation` e `E550_adversarial_review` estiverem concluídos.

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

- [x] o pipeline retido for reconstruído por configuração;
- [x] features, labels e folds respeitarem o tempo da decisão; universo e setores retrospectivos estão declarados como limitação material;
- [x] o benchmark de pesos iguais estiver documentado;
- [x] cada camada executada tiver uma ablação comparável e ramificações rejeitadas estiverem registradas;
- [x] custos e exposições forem reportados de forma consistente;
- [x] a robustez estatística e econômica tiver sido avaliada;
- [x] pelo menos um review adversarial tiver sido concluído e não houver achados bloqueantes abertos;
- [x] resultados negativos e limitações estiverem registrados;
- [x] cada afirmação empírica do relatório apontar para um experimento;
- [x] o uso de IA estiver documentado com exemplos e validação humana;
- [x] a conclusão responder diretamente às três perguntas do objetivo.

## 12. Próxima ação

O plano de implementação e relatório está concluído para uma entrega **exploratória**. O próximo ciclo empírico deve começar por universo/setores históricos e pré-registro de uma janela futura; a diagramação final de `docs/Relatório Final.md` fica com o responsável pelo projeto, conforme combinado.
