# E550 — síntese e resolução da revisão adversarial

## Protocolo

Três revisores independentes, em contexto limpo e somente leitura, auditaram metodologia,
estatística e portfólio/narrativa. O pacote e prompt estão em
`docs/E550_context_package.md`; os pareceres individuais estão em `docs/E550_reviews/`.

## Resolução dos achados

| Achados | Resolução | Evidência após revisão |
|---|---|---|
| METH-01, P-10 | **Corrigidos e testados.** Universo agora é congelado antes de anexar outcomes; Ridge prevê sem exigir labels; seleção não consulta retorno realizado. | Novo teste remove o preço futuro sem alterar a cross-section. Painel reconstruído: 6.762 linhas, todas marcadas `universe_frozen_before_labels=true`; E500 reexecutado. |
| METH-03 | **Corrigido no runner.** Cache incompatível é rejeitado e manifestos registram SHA-256 de config, painel, raw inputs e outputs, além de commit e worktree. | Painel SHA-256 `a23e1f4…`; E500 referencia o mesmo hash. O snapshot raw continua local e limita reprodução externa. |
| STAT-01 | **Corrigido e reclassificado.** Adicionado intervalo exato Clopper–Pearson do erro Monte Carlo. | `p̂=0,03896`, IC 95% `[0,0270; 0,0518]`; como o limite superior excede 5%, a árvore **não passa** o gate conservador. |
| METH-05, STAT-08 | **Corrigidos na narrativa.** | 67 decisões abr/2020–out/2025; retornos mai/2020–nov/2025. |
| P-01, P-02, P-03, P-04, P-05, P-06, P-07 | **Conclusão limitada.** | E400 passa a “benchmark/candidato de pesquisa”, sem beta/setor neutro; custos/borrow são cenários; turnover é 177%/mês; cenário severo retorna −5,53% a.a.; E410/E420 são diagnósticos compostos. |
| METH-02, METH-04, METH-U01, STAT-02–07, STAT-U01–02 | **Não corrigíveis sem dados novos; incorporados como limitações materiais.** | O relatório não usa “confirmada”, “prova”, “investível” ou “institucionalmente validada”. Holdout, universo/sector/borrow PIT e preços auditáveis são condições de promoção. |
| P-08, P-09 | **Corrigidos.** | Relatório reescrito em cinco blocos/páginas, com conclusão proporcional, IA, identidade do robô e figuras selecionadas. |

## Resultado reproduzido após as correções

| Evidência | Resultado | Leitura E550 |
|---|---:|---|
| IC médio E400 | 0,0890 | padrão exploratório no painel retrospectivo |
| Momentum, Holm em 6 ablações | p=0,000115 | robusto apenas à família explícita |
| Árvore, 1.000 placebos | p̂=0,039; limite MC=0,0518 | sugestivo, não aprovado |
| E400 retorno / Sharpe | 12,55% a.a. / 0,556 | cenário-base hipotético |
| Sharpe bootstrap 95% | [−0,188; 1,394] | inclui zero |
| Retorno NW | p=0,0807 | não confirmado a 5% |
| DSR | 14,9% | falha; `N_eff` é aproximação |
| Cenário severo E400 | −5,53% a.a. | elevada sensibilidade a custos |

## Parecer consolidado

O E550 **invalidou a narrativa confirmatória**, não a existência dos resultados
descritivos. Após corrigir o leakage, as métricas pontuais permaneceram, mas isso não
cria um holdout novo. A formulação final permitida é:

> O painel retrospectivo contém um padrão exploratório de ranking associado a momentum.
> A segmentação da árvore é sugestiva, mas não vence o portão conservador do placebo. A
> monetização e a carteira market/sector neutral não foram validadas institucionalmente.

Não há bloqueio de código conhecido aberto para relatar o experimento como pesquisa. Há
bloqueios explícitos para promover ou recomendar a estratégia: universo histórico PIT,
holdout intocado, preços/eventos B3/CVM, setor, borrow, capacidade e hedge negociável.

## Figuras selecionadas para as cinco páginas

| Visual | Página | Pergunta respondida |
|---|---:|---|
| `docs/assets/mosaico_robot.svg` | 1 | Qual é a identidade do robô e por que “Mosaico”? |
| `cumulative_vs_internal_and_cdi.png` | 4 | Qual foi a trajetória líquida e o drawdown frente ao filtro e CDI? |
| `inference_intervals.png` | 4 | Por que IC e monetização recebem conclusões diferentes? |
| `subperiod_stability.png` | 5 | Quanto o resultado varia ao longo do tempo? |

Figuras de risco, otimização e custos foram omitidas para evitar redundância; a tabela da
página 3 e o cenário severo comunicam esse resultado negativo com maior densidade.
