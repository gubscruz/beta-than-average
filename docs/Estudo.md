# Estudo da estratégia Mosaico

## Pergunta

A previsibilidade de quatro sinais simples muda entre regiões do mercado? Um filtro baseado na estabilidade histórica do ranking melhora a monetização desse sinal?

“Região” é um grupo de ativos com condições observáveis semelhantes. Nesta execução, as fontes disponíveis e a necessidade de manter grupos utilizáveis levaram à definição por liquidez e volatilidade. Essas dimensões materializam o conceito no teste da B3, mas não são a definição geral da estratégia.

O estudo compara ações no mesmo mês. Ele mede associação preditiva, não o nível futuro do mercado nem um mecanismo causal.

## Estratégia implementada

Em cada fechamento mensal, uma árvore fixa divide o universo pela mediana de liquidez. Dentro de cada ramo, uma nova divisão pela mediana de volatilidade produz quatro folhas balanceadas. Os cortes usam somente a seção transversal daquela data e desempate por símbolo.

Cada folha ajusta um Ridge independente com quatro variáveis padronizadas no mês:

| Sinal | Cálculo | Função |
|---|---|---|
| Liquidez | Log da mediana de `close × volume` em 20 sessões | Descreve atividade negociada |
| Volatilidade | Desvio-padrão dos retornos em 63 sessões | Mede instabilidade recente |
| Momentum | Retorno entre 252 e 21 sessões atrás | Captura continuidade sem o último mês |
| Momentum residual | Momentum menos beta passado × momentum do Ibovespa | Isola movimento próprio da ação |

Os scores são padronizados dentro de cada folha. O IC mensal de Spearman mede a qualidade do ranking. Sua média é encolhida para zero e dividida pelo desvio-padrão histórico, com anualização, piso e corte entre zero e um. Esse multiplicador é chamado de confiança; ele não representa probabilidade.

O alpha é o score da folha multiplicado pela confiança causal. Confiança zero exclui o ativo. Entre os restantes, o decil superior fica long e recebe `+50%`; o inferior fica short e recebe `−50%`. Cada lado divide sua exposição igualmente entre os ativos selecionados, os demais recebem peso zero e a carteira fica em caixa se houver menos de dois elegíveis. O alvo é gross de 100% e exposição financeira líquida zero, sem neutralidade de beta ou setor.

## Universo e ordem temporal

O universo contém 78 constituintes atuais do Ibovespa. A B3 forneceu composição e setores; o `yfinance`, preços, volume e ações corporativas; o `^BVSP`, o benchmark. O filtro exige 252 sessões, preço mínimo de R$ 2 e mediana negociada de R$ 5 milhões em 20 sessões.

Cada fold usa 60 meses de treino expansivo, 11 meses para selecionar o alpha dos Ridges, 12 meses independentes para calibrar IC/ICIR e 12 meses de teste. Um mês de embargo separa cada papel. Oito folds produziram 96 meses de teste entre março de 2018 e fevereiro de 2026.

O controle global, o Ridge por folha e o modelo completo usam os mesmos meses, custos e regra de carteira. Assim, a comparação isola o efeito das camadas condicionais.

## Inferência e interpretação

Newey-West estima médias mensais com dependência serial aproximada. A permutação transversal quebra a relação entre nomes no mesmo mês. O bootstrap móvel reamostra blocos da trajetória observada. O Deflated Sharpe é uma sensibilidade à quantidade assumida de tentativas. Nenhum desses diagnósticos remove viés de sobrevivência ou substitui um teste temporal.

O placebo circular não foi estimável para o modelo condicional: a elegibilidade variável não deixou três símbolos presentes em todos os meses ativos.

Nas quatro regiões testadas de liquidez e volatilidade, o Ridge por folha foi inferior ao controle global. A confiança recuperou parte dessa perda, mas não produziu retorno incremental detectável. Somente a folha de baixa liquidez e alta volatilidade apresentou IC positivo após Holm; isso não demonstra diferença formal contra as demais folhas.

O veredito é específico para essa partição. Outras definições de região podem produzir resultados diferentes, mas não foram avaliadas e não fazem parte da evidência do estudo.

## Limites da evidência

O snapshot atual do Ibovespa e os setores atuais foram aplicados a todo o passado. O estudo também não mede capacidade, impacto, disponibilidade individual de aluguel ou neutralidade fatorial. A carteira condicional pode concentrar 50% em um ativo quando poucas previsões têm confiança positiva.

Por essas razões, o resultado é uma associação exploratória, não validação da estratégia para produção ou capital real.
