# E550 — parecer independente de metodologia

Revisor iniciado em contexto limpo, somente leitura, com o prompt e o pacote arquivados
em `docs/E550_context_package.md`.

## Achados

| ID | Severidade | Hipótese, evidência e impacto | Ação recomendada |
|---|---|---|---|
| METH-01 | bloqueante | `PointInTimePanelBuilder._build_snapshot` consultava o open da execução e do fim do label antes de `UniverseBuilder.select` (`src/mosaico/data/panel.py`, versão revisada). A composição conhecia negociabilidade futura. | Congelar o universo apenas com dados no cutoff, anexar outcomes depois e reexecutar E100–E500. |
| METH-02 | bloqueante | Momentum foi escolhido entre seis variantes usando os mesmos 67 meses depois reutilizados por árvore, carteira e E500 (`docs/Registro de IA.md`, E120/E320). Holm e placebo não cobrem todo o caminho adaptativo. | Exigir holdout novo; até lá, toda evidência positiva é exploratória. |
| METH-03 | bloqueante | O manifesto processado tinha hash de configuração divergente; E500 não registrava hash do painel, inputs, outputs nem estado Git. Dados e artefatos dependiam do estado local. | Validar cache, registrar hashes, commit e worktree; reconstruir o painel. |
| METH-04 | material | A lista fixa contém ações líquidas conhecidas ex post; 51 de 63 símbolos Yahoo foram obtidos. Não há entradas, saídas e deslistadas PIT. | Limitar inferência ao painel retrospectivo; B3 exige universo histórico. |
| METH-05 | menor | O pacote dizia retornos até dezembro/2025, mas as 67 realizações terminam em novembro/2025. | Corrigir intervalo. |
| METH-U01 | material não resolvido | Yahoo `auto_adjust=true` não preserva vintage, eventos ou linhagem; PCAR3 já mostrou retorno total não auditável. | Conciliar B3/CVM e arquivar vintages; novo download Yahoo não basta. |

## Controles que resistiram

- features usam observações somente até o cutoff;
- decisão, execução e label têm ordem explícita;
- labels de treino/validação precisam estar realizados antes da janela seguinte;
- Ridge interno da árvore e confiança usam amostras separadas.

## Parecer

**Invalidado como validação causal confirmatória no estado revisado.** Os números podiam
permanecer apenas como descrição exploratória até a correção do leakage; generalização e
confirmação continuam dependendo de universo histórico, preços auditáveis e holdout novo.

