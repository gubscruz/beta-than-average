# E560 — Síntese e respostas

Três subagentes somente leitura receberam o mesmo pacote de contexto limpo. Eles revisaram metodologia, estatística e portfólio/narrativa de forma independente.

| Achado | Resposta | Estado |
|---|---|---|
| MET-01: calendário | O painel passou a alinhar ativos ao calendário de `^BVSP` antes das janelas. Foram excluídas 554 linhas em nove datas sem pregão do índice. | Resolvido e testado |
| MET-02: proveniência | A emenda `E001_b3_calendar_amendment.toml` foi congelada antes da nova execução. E100, E110 e E500 foram repetidos com hashes coerentes. | Resolvido |
| MET-03: label futuro | O modelo passou a pontuar todo ativo elegível na decisão. O label futuro é usado apenas para ajuste, validação e avaliação. | Resolvido e testado |
| STAT-01: placebo temporal | O teste agora usa 53 símbolos presentes nos 96 meses. O resultado, `p=0,135`, é apresentado apenas como placebo descritivo. | Resolvido |
| STAT-02: alcance inferencial | O relatório qualifica Newey–West, permutação e bootstrap como condicionais. O Deflated Sharpe ficou apenas como sensibilidade no artefato. | Resolvido na interpretação |
| STAT-03: ablações | A conclusão passou de “equivalência” para “nenhuma diferença detectada após Holm”. | Resolvido |
| PN-01: praticabilidade | O relatório informa número de posições, concentração, beta, setor, custos, aluguel e ausência de estudo de capacidade. | Resolvido na interpretação |
| PN-02: identidade | A ilustração foi refeita como robô e os SVGs foram gerados sem metadados pessoais. | Resolvido |
| PN-03: narrativa | O relatório foi reescrito em cinco partes curtas, com linguagem direta e uma conclusão proporcional à evidência. | Resolvido |

## Decisão

Não restam bloqueadores da revisão E560. A rodada sustenta uma associação transversal promissora entre os sinais e o retorno seguinte, mas não confirma uma estratégia investível. A confirmação exige universo histórico sem viés de sobrevivência, dados de execução e aluguel mais realistas, controles fatoriais e uma janela independente.

O relatório redesenhado também passou por uma revisão somente leitura com contexto limpo. Os achados e as correções estão em `parecer-relatorio-v2.md`; o segundo passe foi aprovado sem bloqueadores ou achados maiores.
