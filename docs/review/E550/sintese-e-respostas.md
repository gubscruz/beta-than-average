# E550 — Síntese, respostas e resolução

Três subagentes foram iniciados com contexto limpo e mandato somente leitura: metodologia, estatística e portfólio/narrativa. Não houve achado bloqueante. Os pareceres individuais estão arquivados nesta pasta.

## Respostas aos achados

| ID | Severidade | Resposta | Estado |
|---|---|---|---|
| STAT-01 | Material | Adicionado teste exato com 95 deslocamentos circulares (`p=0,0521`); permutação `p=0,0002` rebaixada a diagnóstico simplificado. | Corrigido |
| STAT-02 | Material | Criado `multiple_testing_registry.toml`; DSR recalculado para 1, 8, 9, 16, 32 e 100 tentativas e descrito como sensível, não calibrado. | Corrigido |
| STAT-03 / MET-04 | Material | Relatório distingue previsão algoritmicamente OOS de confirmação de pesquisa intocada. | Limitação explícita |
| STAT-04 | Material | “Rejeitada” virou “não validada nas grades e shrinkage testados”; intervalos não são tratados como equivalência. | Corrigido |
| STAT-05 / PN-05 | Menor | Corrigida a contagem: um bloco inicial de 22 meses e três completos de 24 até 2025. | Corrigido |
| MET-01 | Material | Universo estático e setores atuais retrospectivos são declarados; IC setorial e E410 permanecem exploratórios. | Limitação explícita; correção exige nova fonte |
| MET-02 | Material | Elegibilidade passou de `close` para `adj_close`; 169 linhas deixaram de ser falsamente elegíveis; E100–E500 foram reexecutados. | Corrigido |
| MET-03 / PN-01 | Material | Carteira agora carrega pesos pós-retorno e pós-custo, cobra ordens contra pesos pré-negociação e simula meses sem rebalanceamento; testes de regressão adicionados; E100–E500 reexecutados. | Corrigido |
| MET-05 | Menor | Canal não afeta o painel atual (zero casos); registrado como requisito antes de universo histórico/delistings. | Aceito com justificativa |
| MET-06 | Menor | Persistido `reproduction-log.md` com comandos, ambiente e oito comparações byte a byte. | Corrigido |
| PN-02 | Material | Visual e texto agora dizem “tarifas uniformes hipotéticas”; capacidade, impacto, spread e locate são limitações explícitas. | Limitação explícita |
| PN-03 | Material | Relatório publica extremos de beta/setor e não chama o retorno de alpha diversificado; atribuição fatorial é pendência. | Limitação explícita |
| PN-04 | Material | Incluída a lógica econômica ex ante, separada dos resultados observados. | Corrigido |
| PN-06 | Menor | Corrigido para oito ablações além do modelo completo; retirada atribuição causal às quatro features. | Corrigido |
| PN-07 | Menor | Auditoria especifica 56 testes e reconstrução do painel mais sete artefatos E210, sem dizer “todas as saídas”. | Corrigido |

## Efeito das correções

- Linhas elegíveis: 84.638 → 84.469.
- IC final: 0,03739 → 0,03730.
- Sharpe líquido central: 1,092 → 1,141.
- Turnover mensal central: 44,7% → 50,6%.
- Rebalanceamento trimestral: Sharpe 1,127 / turnover 26,6% → 1,158 / 29,2%.
- Controle estrito: 68 → 71 meses viáveis; continua inferior (`p_HAC=0,0028`).
- A decisão qualitativa não mudou: reter pesos iguais como baseline exploratório e não validar a camada condicional.

As mudanças afetam a implementação econômica e números, mas não alteram substancialmente o sinal, o portão ou a conclusão. Por isso, o critério do plano não exige um segundo round adversarial completo. A reexecução integral e a reprodução limpa pós-correção foram concluídas.

## Pendências que impedem evidência final

1. Universo, delistings e setores históricos point-in-time.
2. Confirmação em dados futuros pré-registrados.
3. Custos por ativo, capacidade, impacto e borrow/locate observáveis.
4. Atribuição contra mercado, setores e fatores de momentum, low-volatility, liquidez e tamanho.
5. Separação entre universo previsível e disponibilidade do label antes de incluir delistados.

## Parecer consolidado

E550 está encerrado sem achados bloqueantes abertos. A evidência é adequada apenas para um relatório exploratório. O sinal global não foi refutado, mas não constitui confirmação independente nem estratégia executável; a hipótese específica de previsibilidade condicional não foi validada.
