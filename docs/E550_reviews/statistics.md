# E550 — parecer independente de estatística

Revisor iniciado em contexto limpo, somente leitura, com o prompt e o pacote arquivados
em `docs/E550_context_package.md`.

## Achados

| ID | Severidade | Hipótese, evidência e impacto | Ação recomendada |
|---|---|---|---|
| STAT-01 | material | O spread da árvore teve 38 excedências em 1.000 placebos: `p̂=0,03896`, mas o IC binomial 95% aproximado alcança 0,052. O único gate positivo da árvore é marginal ao erro Monte Carlo. | Usar intervalo exato/parada sequencial ou muito mais permutações; não passar o gate se o limite superior exceder 5%. |
| STAT-02 | material | Holm cobre seis features, não a sequência adaptativa momentum → árvore → filtro → carteira nos mesmos 67 meses. | Separar inferência condicional de confirmação; exigir holdout novo. |
| STAT-03 | material | `N_eff = 1+(N-1)(1-rho médio)` é aproximação heurística e as 12 séries não catalogam necessariamente todas as decisões. | Tratar DSR como sensibilidade, sem precisão probabilística excessiva. |
| STAT-04 | material | Newey–West usa 3 lags e normal assintótica numa série de 67 meses, sem sensibilidade de bandwidth/pequena amostra. | Reportar a especificação e limitar a força inferencial; testar lags em dados novos. |
| STAT-05 | material | Bootstrap circular usa somente bloco de 6 meses; endpoints dependem de uma hipótese não calibrada. | Tratar o intervalo como condicional e futuramente testar blocos/stationary bootstrap. |
| STAT-06 | material | Subperíodos têm 21, 24 e 22 meses, sem análise de poder. | Rotular estabilidade/regimes como exploratórios. |
| STAT-07 | material | Permutação indiscriminada dentro da data pressupõe exchangeabilidade e não preserva setor/heterocedasticidade. | Explicitar o nulo estreito; restringir permutações quando houver setor PIT. |
| STAT-08 | menor | Retornos realizados terminam em novembro/2025, não dezembro. | Corrigir datas. |
| STAT-U01 | material não resolvido | A contagem real de tentativas pode superar as 12 séries do catálogo. | Registro prospectivo imutável de todas as decisões. |
| STAT-U02 | material não resolvido | Não há sensibilidade fora da amostra para alpha Ridge, profundidade, folha mínima, janela e shrinkage. | Congelar uma grade antes de dados novos ou usar nested validation. |

## Parecer

**Utilizável apenas com conclusão limitada.** O IC observado é descritivamente forte, mas
ranking e heterogeneidade não constituem confirmação independente. A rejeição da
monetização é proporcional à incerteza observada.

