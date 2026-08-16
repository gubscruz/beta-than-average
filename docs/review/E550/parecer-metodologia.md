# Parecer adversarial — metodologia

Não foi encontrado vazamento temporal nos folds centrais. Há quatro achados materiais e dois menores; nenhum bloqueia uma conclusão estritamente exploratória.

## E550-MET-01 — Material: universo e setor não são point-in-time

A composição e o setor GICS de 2026 são replicados no histórico. O sinal mede sobreviventes atuais; E410, exposições e IC setorial também usam classificação futura. Reconstruir universo, delistings e setores por data antes de alegações finais; até lá, declarar “classificação atual aplicada retrospectivamente”.

## E550-MET-02 — Material: regra de preço diverge do contrato

O contrato exige `adjusted close >= USD 5`, mas a implementação usava `close`. A amostra poderia mudar em ações corporativas. Implementar literalmente, medir divergências e repetir E100–E500 se houver qualquer uma.

## E550-MET-03 — Material: turnover ignora deriva

O código comparava pesos-alvo consecutivos sem carregar posições após retornos; a frequência trimestral restaurava pesos gratuitamente. A recomputação elevou o turnover mensal aproximado de 44,71% para 50,58%; uma simulação trimestral coerente indicou turnover 29,38%, retorno 10,96% e Sharpe 1,16. Corrigir a conta-caixa, deriva, inelegibilidade e reexecutar.

## E550-MET-04 — Material: fora da amostra não é confirmação independente

Cada previsão respeita o tempo do fold, mas o mesmo período orientou etapas posteriores. Distinguir “previsão walk-forward” de “amostra confirmatória intocada”.

## E550-MET-05 — Menor: máscara latente de label futuro

`usable_for_training` era usada também para formar a cross-section prevista. Não houve caso elegível sem label no painel atual, logo E100–E500 não mudaram; separar universo de previsão e avaliação ao incorporar delistados.

## E550-MET-06 — Menor: reprodução sem log persistido

Os hashes auditados conferem, mas o procedimento de reconstrução byte a byte estava apenas narrado. Persistir comando, ambiente, hashes esperados/obtidos e resultado.

## Tentativas de refutação sem falha encontrada

- 46.479 scores pré-correção foram recomputados; chaves eram únicas e `decision < execution < label_end` sempre valeu.
- Embargos e atualização tardia da confiança estavam corretos; calibração e teste não entraram no fit do Ridge.
- Os 31 artefatos auditados e as revisões Git citadas existiam.

## Parecer final

A conclusão exploratória é proporcional após corrigir preço e turnover. Universo/setor retrospectivos e reutilização dos 96 meses impedem alegações históricas finais.
