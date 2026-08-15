# AGENTS.md

## Project context

- The repository currently contains only research documentation: no code, data, backtest or empirical results.
- `docs/Estudo.md` is the strategy specification; `docs/Diretrizes Relatório FInal.md` is authoritative for report rules; `docs/Relatório Final.md` is the report draft.
- Numbers in the study are illustrative. Distinguish proposed, implemented and empirically validated claims.
- Update the relevant documentation when work changes strategy decisions, experiment status, results or report content.
- Use Conventional Commits with exactly `<type>: <short description>`; do not add a scope.
- Run the mandatory adversarial review with subagents started from clean context, following `PLAN.md`; the primary agent consolidates their read-only findings.

## Strategy invariants

- Preserve point-in-time causality throughout the universe, features, labels, tree, preprocessing, IC/ICIR, risk, costs and weights.
- The shallow tree forms interpretable predictability regions; one Ridge model produces the initial score.
- Leaf confidence is based on out-of-sample Spearman IC/ICIR with shrinkage and must not reuse the observations that fitted the score.
- The alpha is the cross-sectionally standardized Ridge score multiplied by bounded leaf confidence.
- Equal-weighted top/bottom-decile long-short is the primary baseline. Compare every optimization layer with it under identical costs.
- Keep signal, leaf confidence, risk, costs and portfolio construction separable for ablation.
- The main portfolio is financially, market and sector neutral, with explicit concentration, liquidity, short and turnover limits.
- Validation is walk-forward with distinct training, validation and test roles; the main robustness suite is Newey-West on IC, block bootstrap, permutation and Deflated Sharpe Ratio.

## Final report

- Follow `docs/Diretrizes Relatório FInal.md` if any summary conflicts with it.
- Write and maintain the report in `docs/Relatório Final.md`. Focus on content and Markdown structure; the user will handle presentation layout and PDF formatting later.
- It must cover strategy concept (20%), modeling (20%), backtest (15%), results (15%), conclusion (10%), generative-AI use (15%) and robot identity (5%).
- Include the robot name, visual identity and name rationale; exclude participant, team, university and institutional identifiers.
- Assume no oral explanation, code review or external-link access. Use only reproducible results and keep the content concise enough for the eventual five-page report.
