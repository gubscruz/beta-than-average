# Parecer de portfólio e narrativa

Decisão sobre o relatório anterior: **rejeitar e reescrever em torno de E220/E520**.

## Bloqueadores encontrados

- O relatório tratava árvore e ICIR como trabalho futuro, embora já estivessem implementados.
- Métricas, gráfico e placebo pertenciam ao baseline antigo.
- A conclusão incremental estava ausente.

## Números obrigatórios

| Estratégia | Retorno anual | Volatilidade | Sharpe | MDD | Giro mensal |
|---|---:|---:|---:|---:|---:|
| Global aninhado | 14,27% | 12,53% | 1,139 | −17,09% | 64,54% |
| Ridge por folha | 2,73% | 11,07% | 0,246 | −25,71% | 99,24% |
| Folha × confiança | 12,70% | 15,57% | 0,815 | −19,14% | 101,67% |

## Limites de portfólio

- Confiança zero exclui ativos, mas o gross volta a 100% quando a carteira está investida.
- Quatro meses em caixa; um nome por lado em onze meses; peso máximo de 50%.
- Beta de −0,688 a 0,294 e setor líquido até 50%; não há neutralização.
- Capacidade, impacto e aluguel por ativo não foram medidos.

A estrutura recomendada foi adotada: tese e veredito; decisão da estratégia; dados e temporalidade; comparação incremental; robustez, limites e IA.
