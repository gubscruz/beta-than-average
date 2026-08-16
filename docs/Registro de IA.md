# Registro do uso de IA generativa

Este documento registra contribuições relevantes de IA ao projeto. Ele não substitui testes, revisão humana ou evidência empírica. Entradas devem ser concisas, verificáveis e não conter informações que comprometam o anonimato da entrega.

## Formato

| Campo | Descrição |
|---|---|
| Data e etapa | Quando e em qual fase ou experimento ocorreu |
| Tarefa | Problema delegado à IA |
| Contribuição | Proposta ou artefato produzido |
| Validação | Como a saída foi verificada |
| Decisão | Aceita, modificada ou rejeitada |
| Valor agregado | Benefício concreto para o projeto |
| Limitação | Erro, incerteza ou risco observado |

## Entradas

### 2026-08-15 — Especificação e planejamento

- **Tarefa:** estruturar a tese, o plano de implementação e sua ligação com o relatório.
- **Contribuição:** organização da estratégia em camadas separáveis, sequência fail-fast de experimentos e critérios de aceite.
- **Validação:** confronto com o estudo da estratégia e com as diretrizes oficiais da entrega.
- **Decisão:** modificada por orientação humana para priorizar desenvolvimento orientado ao relatório, documentação mínima para agentes e review adversarial obrigatório.
- **Valor agregado:** transformação de uma tese ampla em etapas rastreáveis e falsificáveis.
- **Limitação:** decisões materiais de mercado, dados, universo e custos continuam sem evidência e não foram inferidas pela IA.

### 2026-08-15 — Desenho do review adversarial

- **Tarefa:** tornar a revisão estatística independente da narrativa construída durante o desenvolvimento.
- **Contribuição:** protocolo com três subagentes em contexto limpo, focados em metodologia, estatística e portfólio/narrativa.
- **Validação:** exigência de pareceres somente leitura, prompts arquivados, resolução de achados e repetição da validação após mudanças materiais.
- **Decisão:** aceita com a exigência humana explícita de usar subagentes para contexto limpo.
- **Valor agregado:** redução do risco de confirmação e separação clara entre produção e crítica.
- **Limitação:** independência de contexto não elimina vieses compartilhados entre modelos; achados ainda precisarão de julgamento e reprodução.

### 2026-08-15 — Início da implementação

- **Tarefa:** iniciar o plano sem inventar decisões de dados ainda pendentes.
- **Contribuição:** scaffold Python, contrato `E000_contract`, validador point-in-time, janelas walk-forward com embargo e testes de vazamento.
- **Validação:** ambiente resolvido por lockfile, 10 testes automatizados aprovados, lint aprovado e auditoria do contrato listando campos `TBD`.
- **Decisão:** aceita após correção de um alerta do lint sobre argumento padrão.
- **Valor agregado:** criação de barreiras executáveis contra protocolo incompleto e erros básicos de alinhamento temporal.
- **Limitação:** a validação garante consistência dos timestamps fornecidos, mas não certifica a qualidade point-in-time do fornecedor; ainda não há dados ou backtest.

### 2026-08-15 — Ingestão exploratória dos EUA

- **Tarefa:** transformar a escolha de `yfinance` e mercado dos EUA em uma extração auditável.
- **Contribuição:** implementação de snapshot do S&P 500 atual, ingestão em lotes, normalização de símbolos, hashes determinísticos, manifestos e relatório de qualidade.
- **Validação:** 1.967.967 linhas para 503 símbolos; zero duplicatas, ausências centrais, preços não positivos ou volumes negativos; 19 testes automatizados e lint aprovados.
- **Decisão:** aceita com avisos. Três símbolos com menos de 252 sessões serão inelegíveis, uma anomalia OHLC isolada foi preservada e sessões finais incompletas não poderão formar datas de rebalanceamento.
- **Valor agregado:** uma falha inicial em `FDXF` e `HONA` revelou que os papéis nasceram apenas em 2026; a janela de extração foi corrigida sem fabricar continuidade com as antigas controladoras.
- **Limitação:** composição estática atual, survivorship bias, ausência de delistados e possibilidade de revisões posteriores pelo Yahoo impedem tratar a v0 como evidência final sem ressalvas.

### 2026-08-15 — Painel mensal causal v0

- **Tarefa:** transformar o snapshot diário em features e labels mensais prontos para o benchmark Ridge.
- **Contribuição:** ajuste de abertura por fator verificável, calendário SPY, liquidez, volatilidade, momentum, momentum residual, regras de elegibilidade e alvo executável na abertura seguinte.
- **Validação:** testes de truncamento, ação corporativa sintética, ordem observação–execução–label, média zero do alvo e independência entre elegibilidade e disponibilidade futura; 25 testes totais aprovados.
- **Decisão:** aceita e externalizada em `configs/features_v0.toml`. A execução inicial produziu 84.638 linhas; o review E550 encontrou uso incorreto de `close` na elegibilidade e a correção reduziu o total para 84.469.
- **Valor agregado:** separação explícita entre decisão tomada com dados passados e label conhecido apenas no futuro, reduzindo uma fonte comum de viés de seleção.
- **Limitação:** beta e momentum usam sessões observadas por ativo; ausências raras podem alterar levemente o horizonte efetivo. O universo estático continua sendo a principal limitação da v0.

### 2026-08-15 — Benchmark Ridge E100

- **Tarefa:** implementar e executar o primeiro teste fora da amostra sem alterar o protocolo após observar resultados.
- **Contribuição:** Ridge com seleção de alpha na validação, oito folds walk-forward, IC mensal separado do backtest, decis de pesos iguais, turnover, custos e manifestos com hashes.
- **Validação:** configuração congelada após a revisão de implementação `933ae21`; 31 testes e lint aprovados; 46.479 previsões sem duplicatas ou scores não finitos; IC e custos recomputados com erro máximo inferior a $10^{-16}$.
- **Decisão:** avançar com cautela para ablações. O IC médio intocado foi 0,035 e o Sharpe líquido descritivo a 10 bps foi 1,11, mas duas de oito janelas tiveram IC médio negativo.
- **Valor agregado:** automatização preservou os papéis temporais e gerou uma trilha reexecutável entre painel, configuração, previsões e métricas.
- **Limitação:** a IA inicialmente deixou ausente o arquivo concreto de carteira embora seu módulo o importasse; lint e inspeção detectaram a lacuna antes da execução. O resultado permanece sujeito a survivorship bias, ausência de borrow e inferência estatística ainda pendente.

### 2026-08-16 — Ablações, regiões e confiança causal

- **Tarefa:** tentar falsificar o Ridge e a hipótese de previsibilidade condicional sem selecionar variantes pelo teste.
- **Contribuição:** oito ablações mais o modelo completo, duas grades fixas, correção de Holm e protocolo com treino, seleção, calibração e teste independentes.
- **Validação:** configurações congeladas antes de cada execução; igualdade exata entre a reprodução do baseline E110 e E100; atualização da confiança somente após disponibilidade do label.
- **Decisão:** manter o Ridge global e rejeitar as grades/confiança testadas, pois nenhuma elevou o retorno médio.
- **Valor agregado:** impediu que Sharpe maior por meses em caixa fosse narrado como alpha condicional.
- **Limitação:** as grades reutilizam o período histórico já observado e não representam todas as possíveis regiões econômicas.

### 2026-08-16 — Risco, robustez e reprodução

- **Tarefa:** testar neutralidade estrita, inferência temporal, resampling, data mining e sensibilidades econômicas.
- **Contribuição:** carteira neutra a setor/beta, Newey-West, bootstrap em blocos, permutação, Deflated Sharpe, subperíodos, setores, liquidez, regimes, custos, borrow e frequência.
- **Validação:** 49 testes e lint aprovados; painel e sete artefatos E210 reconstruídos byte a byte em diretório temporário; visuais SVG determinísticos ligados a hashes.
- **Decisão:** rejeitar a carteira estrita e reter o Ridge global apenas como evidência exploratória. A execução original tinha DSR de 91,3%; após as correções E550, ficou em 94,0% sob 16 trilhas, ainda abaixo de 95% e sensível à contagem.
- **Valor agregado:** a análise preservou resultados negativos e transformou limitações em critérios explícitos de conclusão.
- **Limitação:** três falhas de implementação foram encontradas antes da aceitação — datas deslocadas com `zip(strict=True)`, setor duplicado em merge e solver excessivamente lento em meses inviáveis — e corrigidas com testes de regressão.

### 2026-08-16 — Review adversarial E550 e correções materiais

- **Tarefa:** tentar refutar metodologia, estatística, portfólio e narrativa com contexto limpo.
- **Contribuição:** três subagentes read-only identificaram permutação estreita, contagem discricionária do DSR, reutilização da amostra, turnover sem deriva, divergência `close`/`adjusted close`, capacidade não estimada e atribuição fatorial ausente.
- **Validação:** elegibilidade corrigida em 169 linhas; simulador passou a carregar pesos pós-retorno e pós-custo; E100–E500 foram reexecutados; 56 testes e lint passaram; painel e sete artefatos E210 foram reconstruídos byte a byte em diretório temporário, com log persistido.
- **Decisão:** aceitar o baseline somente como evidência exploratória; substituir “rejeitada” por “não validada nas grades testadas”; publicar `p=0,0521` do deslocamento circular e sensibilidade do DSR.
- **Valor agregado:** o review encontrou falhas que testes funcionais anteriores não cobriam e impediu que sensibilidades paramétricas fossem narradas como executabilidade.
- **Limitação:** subagentes trabalharam com os mesmos dados e código; não criam universo histórico, custos observáveis ou amostra confirmatória futura.
