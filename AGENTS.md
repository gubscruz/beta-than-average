# AGENTS.md

- Treat `docs/Diretrizes Relatório FInal.md` as authoritative and write report content in `docs/Relatório Final.md`; the user will handle final layout and PDF conversion.
- Include graphs, images, diagrams or illustrations in the final report whenever they clarify concepts, hypotheses, ideas to be tested or empirical results. Label conceptual visuals as illustrative and link empirical visuals to reproducible provenance.
- Update relevant docs when implementation, experiment status, results or strategy decisions change. `docs/Estudo.md` is conceptual; versioned configs and result snapshots are empirical provenance.
- Preserve point-in-time causality and distinct train, validation and untouched-test roles. Keep signal, IC/ICIR confidence, costs, risk and portfolio construction separable for ablation.
- The current S&P 500 universe is a static 2026 snapshot and has survivorship bias. All current results through E500 are exploratory rather than final evidence.
- Equal-weighted top/bottom-decile long-short is the primary baseline; compare later layers under identical costs.
- Run the mandatory adversarial review described in `PLAN.md` with read-only subagents started from clean context.
- Use commit headers exactly `<type>: <short description>`, without a scope.
- `CLAUDE.md` is a symlink; edit this file, not the link.
