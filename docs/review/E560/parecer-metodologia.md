# E560 — Parecer de metodologia

Revisão somente leitura, feita por subagente com contexto limpo. Os itens abaixo descrevem o estado encontrado antes das correções.

## E560-MET-01 — Bloqueador: calendário desalinhado

Alguns ativos tinham cotações em datas nas quais `^BVSP` não negociou. O painel calculava janelas com essas observações e depois adotava o calendário do índice. Isso podia alterar features e divisões temporais entre ativos.

Correção exigida: alinhar cada ativo ao calendário do benchmark antes de calcular qualquer janela. Dias adicionais do Yahoo devem ser descartados e ausências devem permanecer explícitas.

## E560-MET-02 — Bloqueador: execução sem proveniência coerente

Os primeiros artefatos da rodada B3 foram produzidos antes de as correções estarem congeladas em configuração e código versionados. Seus hashes não representavam o protocolo aceito.

Correção exigida: criar uma emenda explícita, versioná-la e repetir E100, E110 e E500 a partir desse estado.

## E560-MET-03 — Maior: universo de previsão dependia do alvo futuro

O filtro que selecionava observações para receber score exigia retorno futuro disponível. Essa regra usa informação posterior à decisão e exclui silenciosamente ativos sem label.

Correção exigida: gerar scores para todos os ativos elegíveis na data da decisão. Usar o retorno futuro apenas no treino, na validação e na avaliação posterior.

## Limites que permanecem

A composição e a classificação setorial atuais do Ibovespa foram aplicadas ao passado. O teste tem viés de sobrevivência e de classificação. O Yahoo também não fornece um histórico institucional de deslistagens. Esses limites impedem uma alegação confirmatória.
