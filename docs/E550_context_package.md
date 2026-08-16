# E550 — pacote congelado para revisão adversarial

## Objetivo do round

Tentar invalidar o método, os resultados ou a narrativa do Mosaico de Predizibilidade
Condicional. O trabalho é exclusivamente de leitura: o revisor não altera código, dados,
artefatos ou documentação. Não se busca consenso nem confirmação da tese.

## Estado analisado

- branch: `feat/final-validation`;
- base versionada: `dc26e9aef02b7e3ee6d3d2a4a5093d92d1774b5c`;
- E500 presente no working tree e reproduzido em 16/08/2026;
- 67 observações mensais, com retornos de maio/2020 a novembro/2025;
- 29 testes automatizados, Ruff e mypy aprovados antes do round;
- reconstrução a partir do painel processado auditado; aquisição bruta Yahoo não repetida.

O estado versionado e o working tree devem ser avaliados em conjunto. O manifesto de
`reports/artifacts/E500_final_validation/manifest.json` contém hashes das configurações e
o mapa dos resultados.

## Material obrigatório

1. `AGENTS.md` e `PLAN.md`;
2. `configs/E000_contract.yaml` e `configs/E500_final_validation.yaml`;
3. `docs/Estudo.md`, `docs/Registro de IA.md`, `docs/E500_final_validation.md` e
   `docs/Relatório Final.md`;
4. código em `src/mosaico/` e testes em `tests/` relacionados ao foco do revisor;
5. todos os CSVs e o manifesto em `reports/artifacts/E500_final_validation/`;
6. quando necessário, artefatos anteriores referenciados pelo manifesto e pelas configs.

## Fatos congelados, não conclusões impostas

- E400: retorno composto de 12,55% a.a., volatilidade de 29,05%, Sharpe de 0,556 e
  drawdown máximo de −35,83%;
- filtro interno da árvore: 13,94% a.a. e Sharpe de 0,560 sob custos comparáveis;
- CDI: 9,80% a.a., somente referência monetária;
- IC médio E400: 0,0890; Newey–West unilateral `p=0,000059`;
- momentum após Holm sobre seis ablações: `p=0,000115`;
- retorno E400: Newey–West unilateral `p=0,0807`;
- Sharpe E400: bootstrap 95% `[−0,188; 1,394]`;
- DSR inicial com 12 séries e 8,54 tentativas efetivas aproximadas: 15,1%;
- árvore: placebo do spread de IC `p=0,039`; ganho de Sharpe `p=0,270`.

Esses números devem ser conferidos nos artefatos. O revisor pode rejeitar sua definição,
implementação, interpretação ou suficiência.

## Formato obrigatório da resposta

Para cada achado, informar:

1. identificador curto;
2. severidade: `blocking`, `material` ou `minor`;
3. hipótese de falha;
4. inspeção ou teste realizado;
5. evidência precisa, com arquivo/linha ou artefato/campo;
6. impacto sobre método, resultado ou narrativa;
7. ação mínima recomendada.

Separar fatos confirmados de suspeitas não resolvidas. Encerrar com:

- parecer geral: `invalidado`, `utilizável apenas com conclusão limitada` ou
  `não invalidado dentro do escopo`;
- lista de afirmações do relatório que podem permanecer;
- lista de afirmações que precisam ser removidas ou reescritas;
- lacunas que exigem dados novos e não podem ser corrigidas neste repositório.

## Prompt comum arquivado

> Atue como revisor adversarial independente. Leia integralmente o pacote E550 indicado
> neste documento e inspecione o repositório somente em modo leitura. Tente refutar o
> método, os resultados e as afirmações do relatório; não procure confirmar a tese. Não
> altere nenhum arquivo. Entregue achados no formato obrigatório e não suavize limitações
> por se tratar de um MVP ou competição.

Cada revisor recebe esse mesmo prompt, acrescido apenas do foco definido em
`configs/E550_adversarial_review.yaml`.
