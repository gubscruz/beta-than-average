# Parecer adversarial — estatística

Revisão independente e somente leitura. Não foram encontrados erros numéricos bloqueantes, mas quatro achados materiais e um menor limitam a inferência.

## E550-STAT-01 — Material: permutação estreita demais

- **Hipótese de falha:** embaralhar scores independentemente dentro de cada mês supõe intercambialidade transversal e elimina dependência temporal.
- **Evidência:** a distribuição nula publicada tinha desvio 0,00464, muito abaixo do erro HAC do IC, 0,01394. Um teste com todos os deslocamentos circulares das séries de score entre 96 datas encontrou quatro deslocamentos tão altos quanto o observado: `p=5/96=0,0521`. Permutação coerente por símbolo e restrita a setor continuou pequena (`p≈0,0005` em 2.000 sorteios), portanto setor sozinho não explica o resultado.
- **Impacto:** `p=0,0002` não deve ser lido como confirmação independente.
- **Correção:** rotular a permutação original como diagnóstico condicional simplificado e publicar o teste que preserva dependência temporal.
- **Status sugerido:** corrigir.

## E550-STAT-02 — Material: número de tentativas do DSR é discricionário

- **Hipótese de falha:** 16 tentativas não estavam inventariadas e não representam um número efetivo estimado.
- **Evidência:** a probabilidade do DSR é sensível: 95,55% com 8 tentativas, 94,94% com 9, 91,30% com 16, 85,54% com 32 e 73,54% com 100 nos resultados pré-correção.
- **Impacto:** o DSR não é um limiar calibrado exato.
- **Correção:** inventariar as trilhas, publicar curva de sensibilidade e tratá-lo como diagnóstico.
- **Status sugerido:** corrigir/limitar conclusão.

## E550-STAT-03 — Material: teste causal, mas não confirmação intocada

- **Hipótese de falha:** o mesmo intervalo de 96 meses foi observado no E100 e reutilizado para decisões posteriores.
- **Evidência:** E110, E200, E210 e E500 reconhecem o reaproveitamento do período mar/2018–fev/2026.
- **Impacto:** as previsões são algoritmicamente fora da amostra em cada fold, mas HAC e bootstrap não criam uma confirmação de pesquisa independente.
- **Correção:** separar os dois conceitos e exigir dados futuros pré-registrados para confirmação.
- **Status sugerido:** limitar conclusão.

## E550-STAT-04 — Material: “hipótese rejeitada” excede o poder

- **Hipótese de falha:** ausência de superioridade foi narrada como equivalência ou efeito zero.
- **Evidência:** os intervalos do E210 ainda permitiam melhorias mensais de aproximadamente 0,13% a 0,26%; o MDE após Holm era de cerca de 0,44%–0,56% ao mês.
- **Impacto:** o portão operacional pode encerrar a linha, mas não prova ausência de previsibilidade condicional.
- **Correção:** escrever “não validada para as grades e shrinkage testados”.
- **Status sugerido:** corrigir.

## E550-STAT-05 — Menor: completude dos subperíodos

O relatório dizia quatro períodos completos de dois anos. Há 22 meses em 2018–2019, três blocos completos de 24 meses entre 2020 e 2025 e dois meses em 2026. Corrigir a contagem.

## Tentativas de refutação sem falha encontrada

- Recomputações confirmaram IC, retornos, Newey–West e correção de Holm.
- Inferência por fold foi mais fraca (IC `p≈0,043`; retorno `p≈0,055`; teste de sinais 7/8, bilateral `p≈0,070`), coerente com cautela.
- Bootstrap foi estável a comprimentos de bloco alternativos.
- O contraste de liquidez é sugestivo, mas não recebeu correção ampla por todas as explorações.

## Parecer final

O material pode sustentar um relatório exploratório, desde que suavize permutação, DSR, reutilização da amostra e a conclusão condicional. Não sustenta confirmação independente.
