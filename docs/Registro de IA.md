# Registro do uso de IA generativa

Este registro descreve como a IA ajudou no projeto e como suas saídas foram verificadas. Ele não contém nomes ou dados de identificação.

## Pesquisa

A IA ajudou a ler papers e documentação técnica, organizar as diretrizes do desafio, investigar fontes de dados e gerar ideias para hipóteses, sinais e testes estatísticos. As decisões que afetavam o teste foram transformadas em configurações versionadas antes da observação dos resultados.

As fontes e os métodos propostos foram conferidos contra documentação primária, artefatos locais e revisão humana. Pesquisa assistida por IA acelerou a busca; não transformou uma fonte secundária ou uma resposta do modelo em evidência empírica.

## Planejamento e protocolo

A IA transformou a ideia inicial em hipóteses testáveis, contratos versionados e uma sequência de experimentos. A orientação humana exigiu desenvolvimento guiado pelo relatório, rigor estatístico e revisão adversarial.

O protocolo separou treino, validação, embargo e teste. Testes automatizados verificaram a ordem dos timestamps e impediram seleção direta no período de teste.

Na implementação, a IA criou o framework inicial, configurou o repositório com `uv` e suas dependências e apoiou decisões de arquitetura e design do projeto. Depois, ajudou a escrever código, testes, artefatos reproduzíveis e visuais.

Skills específicas orientaram tarefas especializadas de pesquisa, redação, imagem e validação de PDF. Um `AGENTS.md` específico do projeto foi incluído no contexto dos agentes para manter regras metodológicas, atualização documental e convenções de versionamento em todos os prompts.

## Piloto anterior nos Estados Unidos

A primeira rodada usou o S&P 500. Ela criou a base do pipeline e revelou problemas importantes, como deriva da carteira, elegibilidade de preços e excesso de camadas condicionais. Os resultados e pareceres dessa rodada permanecem arquivados em `docs/review/E550/` e nos snapshots anteriores.

A equipe não transportou os resultados para a B3. Ela criou um novo protocolo e executou a pesquisa novamente.

## Migração para a B3

A IA localizou e integrou as fontes oficiais da B3 para a carteira do Ibovespa e a classificação setorial. Ela criou símbolos compatíveis com o Yahoo, manifestos e testes do parser.

O snapshot contém 78 papéis. A extração do Yahoo contém 273.552 linhas e não apresentou falhas duras. O relatório de qualidade registrou 194 anomalias de OHLC e 25 séries que terminam um pregão antes da data máxima.

## Modelo e robustez

A IA executou o Ridge global, oito ablações e a suíte de robustez. Um erro inicial apareceu porque meses com menos de 20 ativos entravam na padronização. A primeira correção aplicou o limite antes do cálculo transversal.

Outro erro apareceu nos setores pequenos. A rotina tentava calcular Newey-West sem observações suficientes. A correção passou a marcar esses setores como não estimáveis, sem fabricar um resultado.

Depois das correções, a suíte automatizada e o lint foram aprovados. Os experimentos foram executados novamente a partir do commit corrigido.

## Estratégia condicional

A IA implementou uma árvore fixa e balanceada de liquidez e volatilidade, um Ridge independente em cada folha e um multiplicador causal derivado do IC/ICIR. Testes automatizados verificaram modelos distintos, atribuição determinística de folhas e uso de retornos somente após o fim do label.

O protocolo foi congelado antes dos resultados. A camada por folha foi inferior ao Ridge global. A confiança recuperou parte da perda, mas não superou o controle. A IA não ajustou cortes ou parâmetros para melhorar o teste observado.

## Redação

A IA reescreveu o relatório após crítica humana sobre complexidade e falta de naturalidade. Ela consultou a skill pública [`danyuchn/asd-ste100-skill`](https://github.com/danyuchn/asd-ste100-skill) como guia editorial. Foram aplicados seus princípios gerais de voz ativa, frases curtas, uma ideia por frase e preservação das ressalvas.

A skill orientou a forma, não o conteúdo estatístico. Todos os números vieram dos artefatos versionados da rodada B3.

A identidade visual do Mosaico também foi gerada por IA. O ativo final usa fundo realmente transparente, quatro módulos coloridos e linguagem visual mais institucional; não contém texto nem dados empíricos.

## Revisão adversarial E560

Três revisores de contexto limpo avaliaram metodologia, estatística e portfólio/narrativa em modo somente leitura. A revisão encontrou datas de ações fora do calendário do benchmark e uso da disponibilidade futura do label no universo de previsão.

A emenda E001 alinhou todas as séries ao calendário antes das janelas móveis. Ela também separou o universo que recebe score do universo com label disponível para ajuste. O painel e E100-E500 foram reconstruídos após um novo commit. O IC mudou de 0,068 para 0,056, e o teste passou de 60 para 96 meses consecutivos.

O review também rebaixou o deslocamento circular a placebo descritivo, qualificou o bootstrap e o DSR como diagnósticos condicionais e exigiu que o relatório mostrasse concentração, beta e setor.

Contexto limpo reduz ancoragem na narrativa de desenvolvimento. Ele não cria independência real, novos dados ou validação externa.

## Revisão adversarial E570

Três novos revisores receberam apenas configurações, código, artefatos e afirmações candidatas de E220/E520. Eles confirmaram a separação temporal e reproduziram os hashes. Também rejeitaram qualquer narrativa de ganho incremental.

A revisão encontrou uma contagem de IC sobrescrita pela contagem de retornos e aluguel cobrado nos meses em caixa. O código foi corrigido, a suíte passou com 69 testes e os experimentos foram regenerados. O relatório passou a separar 81 meses estimáveis de IC de 96 retornos, mostrar concentração e declarar que o modelo condicional não superou o global.

## Revisão de clareza E580

Dois subagentes de contexto limpo avaliaram a versão reestruturada para um leitor que nunca viu a estratégia. O primeiro encontrou uma tese ambígua, falta de explicação do nome, excesso de densidade e uma sobreposição no slide 4. Após as correções, o segundo aprovou as cinco páginas sem bloqueantes ou observações materiais.

Uma checagem E590, também com contexto limpo, verificou a distinção entre o conceito geral de regiões e a implementação por liquidez/volatilidade. Ela também auditou a regra de alocação mostrada no relatório e não encontrou erro material.
