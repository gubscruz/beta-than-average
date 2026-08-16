# E550 — Pacote de contexto para review adversarial

> Este arquivo registra o contexto entregue aos revisores no início do round. Resultados pós-correção e respostas estão em `sintese-e-respostas.md`; não reinterpretar este pacote como estado final.

## Mandato

Realizar revisão independente e somente leitura. Não alterar arquivos, não propor narrativa promocional e não assumir que a tese está correta. Todo achado deve citar arquivo, linha, configuração, artefato ou cálculo reproduzível.

## Perguntas da pesquisa

1. Um Ridge simples gera sinal cross-sectional fora da amostra?
2. A qualidade do sinal varia de forma persistente entre regiões interpretáveis?
3. Condicionar a carteira a essa previsibilidade melhora pesos iguais após custos?

## Fontes autoritativas

- Regras da entrega: `docs/Diretrizes Relatório FInal.md`
- Plano e portões: `PLAN.md`
- Especificação conceitual: `docs/Estudo.md`
- Rascunho avaliado: `docs/Relatório Final.md`
- Registro de IA: `docs/Registro de IA.md`
- Invariantes do projeto: `AGENTS.md`

## Protocolo, configurações e resultados imutáveis

- `configs/E000_contract.toml`
- `configs/E000_data_snapshot.toml`
- `configs/E100_ridge_global.toml`, `configs/E100_result_snapshot.toml`
- `configs/E110_ridge_ablation.toml`, `configs/E110_result_snapshot.toml`
- `configs/E200_fixed_regions.toml`, `configs/E200_result_snapshot.toml`
- `configs/E210_fixed_regions_shrinkage.toml`, `configs/E210_result_snapshot.toml`
- `configs/E410_risk_controlled.toml`, `configs/E410_result_snapshot.toml`
- `configs/E500_final_validation.toml`, `configs/E500_result_snapshot.toml`

## Código relevante

- Dados/features: `src/beta_than_average/data/`, `src/beta_than_average/features/monthly.py`
- Splits e modelos: `src/beta_than_average/splits.py`, `src/beta_than_average/models/`
- Regiões/confiança: `src/beta_than_average/regions/`
- Carteira/custos/risco: `src/beta_than_average/portfolio/`
- Inferência/robustez: `src/beta_than_average/validation/`
- Executores: `src/beta_than_average/experiments/`
- Testes: `tests/`

## Artefatos locais reproduzíveis

Os arquivos abaixo são ignorados pelo Git, mas estão presentes no workspace e possuem hashes nos snapshots:

- `reports/experiments/E100_ridge_global/`
- `reports/experiments/E110_ridge_ablation/`
- `reports/experiments/E200_fixed_regions/`
- `reports/experiments/E210_fixed_regions_shrinkage/`
- `reports/experiments/E410_risk_controlled_global/`
- `reports/experiments/E500_final_validation/`

Os visuais selecionados e seu manifesto estão em `docs/assets/`.

## Formato obrigatório do parecer

Para cada achado:

- ID e severidade: bloqueante, material ou menor;
- hipótese de falha;
- evidência concreta;
- impacto sobre método, resultado ou narrativa;
- teste/correção recomendado;
- status sugerido: corrigir, limitar conclusão ou aceitar com justificativa.

Encerrar com: (a) tentativas de refutação que não encontraram problema; (b) aspectos não verificáveis; (c) parecer sobre se o relatório excede a evidência.
