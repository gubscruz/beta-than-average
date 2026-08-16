# E560 — Parecer de estatística

Revisão somente leitura, feita por subagente com contexto limpo. Os itens abaixo descrevem o estado encontrado antes das correções.

## E560-STAT-01 — Maior: placebo temporal em painel desbalanceado

O deslocamento circular misturava séries com calendários diferentes. Assim, o teste não preservava uma estrutura temporal comparável entre ativos.

Correção exigida: restringir o placebo aos símbolos presentes em todos os 96 meses. Mesmo corrigido, tratá-lo como diagnóstico descritivo, e não como teste formal.

## E560-STAT-02 — Maior: alcance dos testes estava exagerado

Newey–West, permutação transversal e bootstrap em blocos são condicionais ao universo, aos dados e ao protocolo observado. O Deflated Sharpe depende de uma contagem discricionária de tentativas. Nenhum deles corrige viés de sobrevivência.

Correção exigida: declarar o escopo condicional, apresentar a sensibilidade do Deflated Sharpe sem convertê-la em confirmação e reduzir a conclusão.

## E560-STAT-03 — Maior: ausência de diferença não prova equivalência

As ablações sem diferença após Holm não demonstram que as variantes são equivalentes. Elas apenas não forneceram evidência suficiente de diferença nesta amostra.

Correção exigida: usar essa formulação no relatório e manter o modelo completo sem seleção orientada pelo teste.

## Limites que permanecem

Falta uma amostra com universo histórico e uma janela independente posterior às decisões de pesquisa. Também faltam controles formais de exposições fatoriais. A evidência atual é exploratória.
