# E500 — validação final e robustez

## Protocolo congelado

O E500 recompõe os experimentos anteriores sem alterar Ridge, árvore, confiança, alpha
ou carteira. O candidato primário é o `E400` e o benchmark interno é o filtro binário da
árvore. A inferência usa:

- Newey–West com três defasagens sobre IC, retorno e diferença pareada;
- 10.000 bootstraps circulares em blocos fixos de seis meses;
- Deflated Sharpe Ratio com catálogo deduplicado de 12 variantes observadas;
- repetição das 1.000 árvores placebo do E320;
- subperíodos, regimes descritivos, meses extremos e quatro cenários de custo;
- CDI mensal oficial do Banco Central, SGS 4391.

Todas as variantes foram recalculadas com 10 bps por turnover e 300 bps a.a. de borrow,
salvo E410/E420, cujos custos já incluem o hedge e o short efetivamente executados. A
lista completa está em `trial_catalog.csv`; duplicatas econômicas, como Ridge global e
`all_features`, aparecem uma única vez.

## Resultado estatístico

| Evidência | Estimativa | Resultado |
|---|---:|---|
| IC médio E400 | 0,0890 | Newey–West 95%: [0,0437; 0,1343], p unilateral = 0,00006 |
| IC de momentum após seis ablações | 0,0887 | p HAC ajustado por Holm = 0,000115 |
| Retorno médio E400 | 16,15% a.a. aritmético | NW 95%: [−6,45%; 38,75%], p = 0,0807 |
| Sharpe E400 | 0,556 | Bootstrap 95%: [−0,188; 1,394] |
| Retorno anual composto | 12,55% | Bootstrap 95%: [−9,60%; 39,47%] |
| Deflated Sharpe Ratio | 14,88% | Não atinge o portão de 95% |
| Spread de IC da árvore | p̂ = 0,039; limite MC 95% = 0,0518 | Não passa o portão conservador |
| Incremento de Sharpe do filtro | p = 0,270 | Não passa o placebo |

O DSR considera 12 séries catalogadas, equivalentes a 8,55 tentativas pela aproximação de
correlação média de 0,314. O Sharpe máximo esperado nessa aproximação é 1,022, acima do
Sharpe observado de 0,556. O Probabilistic Sharpe simples é 89,3%, mas cai para 14,9%
quando seleção e não normalidade são consideradas.

Como momentum foi escolhido após observar seis conjuntos de features, os seis p-valores
HAC de IC também foram corrigidos por Holm. Momentum permaneceu significativo
(`p ajustado=0,000115`). A correção cobre essa ablação explícita, mas não transforma todo
o histórico de pesquisa em uma amostra intocada.

O E400 também não supera o filtro interno: a diferença média anualizada é −2,31 p.p.,
com p unilateral pareado de 0,623. No bootstrap, a probabilidade de o Sharpe do E400 ser
maior que o do filtro é 50,8%, essencialmente um empate.

## Estabilidade e benchmarks

| Período | Sharpe E400 | Sharpe filtro | Sharpe momentum |
|---|---:|---:|---:|
| 2020–2021 | −0,020 | 0,425 | 0,831 |
| 2022–2023 | 0,876 | 0,474 | 0,467 |
| 2024–2025 | 0,535 | 0,761 | 0,208 |

O resultado não é uniforme: E400 falhou no primeiro bloco e funcionou nos dois seguintes.
Em análise descritiva, o Sharpe foi 1,00 quando o retorno absoluto do mercado ficou abaixo
da mediana e 0,223 em meses de maior estresse. A carteira teve Sharpe 1,381 no regime de
maior liquidez e −0,288 no de menor liquidez. Esses cortes usam o teste completo e não são
regras negociáveis nem autorização para retunar o modelo.

Retornos anualizados no mesmo intervalo foram 12,55% para E400, 13,94% para o filtro
interno e 9,80% para o CDI. CDI não é uma carteira long-short comparável em risco; ele é
mostrado apenas como referência monetária acumulada.

Remover o pior mês eleva o Sharpe para 0,801; remover o melhor reduz para 0,456. O sinal
não depende de um único ganho extremo, mas a incerteza continua ampla. No cenário severo
de custos do E400, o retorno anualizado já havia ficado negativo em E400–E420.

## Decisão

O E500 sustenta duas conclusões diferentes:

1. **Há um padrão exploratório de ranking cross-sectional:** IC positivo com HAC dentro
   da família explícita; a heterogeneidade da árvore é sugestiva, mas marginal ao erro
   Monte Carlo.
2. **Não há evidência suficiente de monetização robusta:** retorno não passa 5%, Sharpe
   bootstrap inclui zero, DSR falha e E400 não supera o filtro interno.

Portanto, a tese recebe suporte no nível preditivo, mas a estratégia **não pode ser
declarada validada para implantação**. E400 permanece apenas como candidato parcimonioso.
O E550 foi concluído e invalidou a linguagem confirmatória. Uma alegação institucional
ainda exige amostra realmente intocada, universo histórico, setor PIT, borrow observado
e hedge negociável.

## Correção pós-E550

O review encontrou que a disponibilidade do preço futuro participava da composição do
painel. O universo foi congelado antes dos labels, Ridge e seleção deixaram de exigir
outcomes futuros, e E100–E500 foram reexecutados. As métricas pontuais permaneceram, pois
as 6.762 linhas reconstruídas tinham execução e next-open completos. Manifestos agora
registram hashes de inputs, painel e outputs. A correção não cria holdout novo: os
resultados positivos continuam exploratórios.

## Cobertura incompleta

Setor, tamanho, disponibilidade histórica de short e neutralidade setorial não puderam ser
validados. Frequências alternativas também não foram simuladas porque os labels mensais
não identificam saídas intermediárias sem impor hipóteses novas. Liquidez e estresse são
diagnósticos ex post, não testes confirmatórios.

## Reprodução

```powershell
python -m mosaico.cli run-final-validation --validation-config configs/E500_final_validation.yaml
```

Use `--rebuild-data` para refazer também a aquisição Yahoo. Sem a opção, todas as camadas
estatísticas são reconstruídas a partir do painel processado auditado.
