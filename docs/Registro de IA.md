# Registro de uso de IA generativa

| Data e etapa | Tarefa | Contribuição | Validação humana/técnica | Decisão | Limitação |
|---|---|---|---|---|---|
| 15/08/2026 — E000/E100 | Arquitetura, implementação e testes | Propôs e implementou contrato temporal, pipeline Yahoo, Ridge global e benchmark D10–D1 | Configuração revisável, 6 testes automatizados, Ruff, mypy e execução integral | Aceita com ajustes | Yahoo omitiu 12 símbolos; cobertura e viés foram registrados |
| 15/08/2026 — E000 | Revisão de causalidade | Identificou que o mês imediatamente anterior à próxima janela ainda possui label não realizado | Teste automatizado exige `label_end_date` anterior ao início da janela | Aceita; foram inseridos embargos mensais | Reduz amostra, mas evita contaminação temporal |
| 15/08/2026 — dados | Feature fundamental | Rejeitou E/P histórico obtido de campos atuais do Yahoo | Contrato bloqueia `earnings_to_price_enabled=true` sem fonte PIT | Aceita | E/P fica fora do MVP até ingestão CVM |
