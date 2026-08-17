# Plano de implementação e relatório final

## Objetivo

Implementar e avaliar o Mosaico completo: uma estratégia que divide as ações do Ibovespa em folhas interpretáveis, ajusta um Ridge em cada folha e usa a estabilidade histórica do ranking para decidir quanto confiar em cada previsão. O projeto deve produzir evidência auditável e um relatório final claro de até cinco páginas.

## Princípio de trabalho

Comparar cada camada sob o mesmo universo, calendário, período de teste, regra de carteira e custos. O resultado de uma camada não pode alterar retroativamente sua especificação.

O Ridge global continua como controle. A implementação principal usa uma árvore fixa de profundidade 2, Ridge por folha e confiança derivada de IC/ICIR. A carteira permanece long-short com pesos iguais para isolar a contribuição do sinal.

## Plano de implementação

### 1. Dados e causalidade — concluído

- Capturar a composição atual do Ibovespa e a classificação setorial na B3.
- Usar símbolos do Yahoo com sufixo `.SA` e `^BVSP` como benchmark.
- Guardar snapshot, manifesto, hashes e avisos de qualidade.
- Observar no fechamento mensal e executar na abertura seguinte.
- Manter treino, validação, embargo e teste em ordem temporal.

Aceite: nenhum erro duro de dados e nenhum uso de informação posterior à decisão.

### 2. Baseline global — concluído

- Calcular liquidez, volatilidade, momentum e momentum residual.
- Ajustar Ridge em janela walk-forward expansiva.
- Escolher alpha apenas na validação.
- Comprar o decil superior e vender o inferior com pesos iguais.
- Cobrar custos sobre as ordens após a deriva da carteira.

Aceite: previsões únicas, 20 ou mais ativos por mês e reprodução determinística.

### 3. Estratégia condicional — concluído

- Dividir cada corte mensal pela mediana de liquidez e, dentro de cada ramo, pela mediana de volatilidade.
- Ajustar e selecionar o alpha de um Ridge separado em cada uma das quatro folhas.
- Padronizar os scores dentro da própria folha para torná-los comparáveis.
- Calcular um IC de Spearman por folha e por mês.
- Estimar o ICIR anualizado usando apenas ICs já observáveis, com shrinkage da média para zero e piso no desvio-padrão.
- Definir a confiança entre zero e um e formar o alpha como `score da folha × confiança`.
- Comparar Ridge global, Ridge por folha e Ridge por folha com confiança em 96 meses idênticos de teste.

Aceite: cada previsão vem do Ridge da própria folha; confiança usa apenas rótulos encerrados antes da decisão; nenhuma observação de calibração escolhe o Ridge; todas as estratégias pagam os mesmos custos.

### 4. Falsificação e robustez — concluído

- Executar oito ablações sem escolher uma substituta pelo teste.
- Aplicar Newey-West à série mensal de IC e retorno.
- Executar permutação transversal e deslocamentos circulares no tempo.
- Executar bootstrap móvel em blocos de seis meses.
- Calcular Deflated Sharpe com sensibilidade ao número de tentativas.
- Testar custos, aluguel, frequência, subperíodos, liquidez e setores.

Portão: um resultado só pode ser chamado de confirmado se também resistir ao teste temporal e a dados sem viés de sobrevivência. Com o snapshot retrospectivo atual, a conclusão máxima permitida é evidência exploratória.

### 5. Revisão adversarial — concluído

- Iniciar subagentes somente leitura com contexto limpo.
- Separar os pareceres de metodologia, estatística e portfólio/narrativa.
- Entregar a cada revisor configurações, hashes, artefatos e afirmações do relatório.
- Classificar achados como bloqueadores, maiores ou menores.
- Corrigir achados materiais e repetir os testes afetados.
- Arquivar prompts, pareceres, respostas e log de reprodução em `docs/review/E570/`.

Aceite: nenhum bloqueador aberto e todas as ressalvas materiais presentes no relatório.

### 6. Relatório final — concluído

O roteiro vive em `docs/Relatório Final.md`, e a versão diagramada em `docs/latex/main.tex`. O PDF de validação tem cinco páginas em formato 16:9.

| Página | Mensagem principal |
|---|---|
| 1 | Tese de predizibilidade condicional e identidade do Mosaico |
| 2 | Funcionamento da estratégia: folhas, Ridge, IC, ICIR e confiança |
| 3 | Dados, sinais, carteira e desenho temporal do backtest |
| 4 | Resultados comparáveis das três camadas e robustez |
| 5 | Conclusão final, limitações práticas e uso de IA |

Regras de escrita:

- usar frases curtas e voz ativa;
- explicar termos técnicos na primeira ocorrência;
- manter no corpo apenas números que mudam a decisão;
- distinguir evidência, hipótese e limitação, sem apresentar trabalho pendente como parte da estratégia;
- usar 750 palavras como referência de concisão, sem sacrificar definições necessárias ao leitor novo;
- manter anonimato e reservar espaço para a identidade do robô.

## Critério de conclusão

O relatório apresentará o resultado observado, inclusive se a camada condicional não superar o Ridge global. Ele encerrará a análise com viabilidade e limitações; não descreverá etapas futuras como se o trabalho ainda estivesse em desenvolvimento.

## Resultado da rodada condicional

O Ridge por folha teve Sharpe líquido de 0,25, contra 1,14 no Ridge global comparável. O ICIR elevou o Sharpe condicional para 0,82, mas a diferença de retorno contra o global foi −1,6 ponto percentual ao ano (`p=0,750`). O IC condicional foi 0,056 em 81 meses estimáveis. O resultado permanece exploratório.

A versão diagramada foi aprovada em revisão adversarial final com contexto limpo, sem bloqueantes de conteúdo, método, anonimato, paginação ou layout. Uma segunda rodada E580, dedicada à clareza para leitores novos, também foi aprovada após correções.
