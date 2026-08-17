# Parecer de metodologia

Decisão: **aprovar somente como evidência exploratória**.

## Controles confirmados

- Oito folds cronológicos com embargo entre treino, seleção, calibração e teste.
- Alpha escolhido apenas em treino/seleção; calibração não ajusta o Ridge.
- Quatro pipelines Ridge independentes por fold, um por folha.
- Árvore determinística e contemporânea; quatro folhas com 13 a 20 ações no teste.
- Confiança usa somente ICs cujo `label_end_date` antecede a decisão.
- Zero chaves duplicadas e ordem decisão–execução–fim do label válida nas 6.646 previsões.
- Carteira neutra em valor, top/bottom decil e custos calculados contra pesos após deriva.
- Artefatos E220/E520 reproduzidos com os hashes registrados.

## Achado maior

O painel usa composição e setores atuais no passado. A implementação temporal é causal dentro desse painel, mas a evidência não pode ser causal, confirmatória ou pronta para produção.

## Achados menores

- Quatro meses em caixa e onze meses com apenas um nome por lado geram concentração material.
- O placebo temporal não é estimável.
- A sensibilidade de aluguel cobrava short nos meses em caixa; a correção passou a usar metade da exposição bruta efetiva.
- Os resumos JSON são reconstruíveis, mas não possuem manifesto próprio.
