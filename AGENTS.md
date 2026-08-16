# AGENTS.md

- Treat `docs/Diretrizes Relatório FInal.md` as authoritative. Write report content in `docs/Relatório Final.md`; the user handles final layout and PDF conversion.
- Update relevant docs when code, experiments, results or strategy decisions change.
- The current Ibovespa snapshot is retrospective. Keep all B3 results exploratory and preserve train, validation, embargo and test causality.
- Keep the equal-weight top/bottom-decile portfolio as the baseline. Do not add complexity without an empirical reason.
- Run adversarial reviews with read-only subagents started from clean context. Archive the B3 round in `docs/review/E560/`.
- Use commit headers exactly `<type>: <short description>`, without a scope.
- `CLAUDE.md` is a symlink. Edit this file, not the link.
