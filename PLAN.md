# Plano de pesquisa e relatório

## Objetivo

Testar se quatro sinais simples de preço e volume conseguem ordenar o retorno mensal das ações do Ibovespa. O projeto deve produzir evidência auditável e um relatório claro de até cinco páginas.

## Princípio de trabalho

Começar pelo modelo mais simples que responde à pergunta. Uma camada nova só entra se resolver um problema observado e superar o baseline sob os mesmos custos.

Nesta rodada, o baseline é o Ridge global com carteira long-short de pesos iguais. Regiões condicionais, árvores e otimização ficaram adiadas.

## Plano de implementação

### 1. Dados e causalidade — concluído

- Capturar a composição atual do Ibovespa e a classificação setorial na B3.
- Usar símbolos do Yahoo com sufixo `.SA` e `^BVSP` como benchmark.
- Guardar snapshot, manifesto, hashes e avisos de qualidade.
- Observar no fechamento mensal e executar na abertura seguinte.
- Manter treino, validação, embargo e teste em ordem temporal.

Aceite: nenhum erro duro de dados e nenhum uso de informação posterior à decisão.

### 2. Baseline — concluído

- Calcular liquidez, volatilidade, momentum e momentum residual.
- Ajustar Ridge em janela walk-forward expansiva.
- Escolher alpha apenas na validação.
- Comprar o decil superior e vender o inferior com pesos iguais.
- Cobrar custos sobre as ordens após a deriva da carteira.

Aceite: previsões únicas, 20 ou mais ativos por mês e reprodução determinística.

### 3. Falsificação e robustez — concluído

- Executar oito ablações sem escolher uma substituta pelo teste.
- Aplicar Newey-West à série mensal de IC e retorno.
- Executar permutação transversal e deslocamentos circulares no tempo.
- Executar bootstrap móvel em blocos de seis meses.
- Calcular Deflated Sharpe com sensibilidade ao número de tentativas.
- Testar custos, aluguel, frequência, subperíodos, liquidez e setores.

Portão: um resultado só pode ser chamado de confirmado se também resistir ao teste temporal e a dados sem viés de sobrevivência. A rodada atual não passou esse portão.

### 4. Revisão adversarial — concluído

- Iniciar subagentes somente leitura com contexto limpo.
- Separar os pareceres de metodologia, estatística e portfólio/narrativa.
- Entregar a cada revisor configurações, hashes, artefatos e afirmações do relatório.
- Classificar achados como bloqueadores, maiores ou menores.
- Corrigir achados materiais e repetir os testes afetados.
- Arquivar prompts, pareceres, respostas e log de reprodução em `docs/review/E560/`.

Aceite: nenhum bloqueador aberto e todas as ressalvas materiais presentes no relatório.

### 5. Relatório — concluído

O roteiro vive em `docs/Relatório Final.md`, e a versão diagramada em `docs/latex/main.tex`. O PDF de validação tem cinco páginas em formato 16:9.

| Página | Mensagem principal |
|---|---|
| 1 | Tese de predizibilidade condicional e identidade do Mosaico |
| 2 | Arquitetura completa e fronteira do que foi implementado |
| 3 | Dados, sinais, carteira e desenho do backtest |
| 4 | Resultados, robustez e alcance da evidência |
| 5 | Decisão, próximas camadas e uso de IA |

Regras de escrita:

- usar frases curtas e voz ativa;
- explicar termos técnicos na primeira ocorrência;
- manter no corpo apenas números que mudam a decisão;
- distinguir evidência, hipótese e limitação;
- ficar próximo de 750 palavras;
- manter anonimato e reservar espaço para a identidade do robô.

## Resultado da rodada B3

Após a emenda E560, o IC médio foi 0,056 em 96 meses fora da amostra. A carteira líquida de 10 bps teve Sharpe de 1,12. O placebo temporal balanceado deu `p=0,135` e não serve como confirmação formal.

A decisão é manter o Mosaico como associação transversal exploratória. O próximo experimento deve usar composição histórica, delistados e uma janela futura pré-registrada.
