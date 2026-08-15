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
