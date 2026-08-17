# AGENTS.md

- Treat `docs/Diretrizes Relatório FInal.md` as authoritative. Keep `docs/Relatório Final.md` and the five-page source in `docs/latex/main.tex` consistent.
- Update relevant docs when code, experiments, results or strategy decisions change.
- The current Ibovespa snapshot is retrospective. Keep B3 claims exploratory and preserve the temporal roles frozen in each experiment config.
- Keep the equal-weight top/bottom-decile portfolio as the common comparator for signal layers.
- Follow the adversarial-review protocol and archive target in `PLAN.md`; reviewers must be read-only subagents started from clean context.
- Use commit headers exactly `<type>: <short description>`, without a scope.
- `CLAUDE.md` is a symlink. Edit this file, not the link.
