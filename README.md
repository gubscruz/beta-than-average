# Mosaico de Predizibilidade Condicional

Pesquisa de uma estratégia quantitativa *cross-sectional long-short* baseada na hipótese de que a previsibilidade dos retornos não é homogênea no mercado. Em vez de aplicar a mesma convicção a todo o universo, a proposta identifica regiões interpretáveis, mede onde o ranking de retornos funciona de forma estável e dimensiona as posições de acordo com essa evidência.

> **Estado atual:** o contrato, a ingestão e o painel mensal v0 estão implementados. O snapshot diário contém 1.967.967 observações de 503 instrumentos, e o painel causal possui 84.638 linhas utilizáveis entre janeiro de 2011 e maio de 2026. Ainda não há modelo treinado, backtest ou resultado empírico. Números presentes no estudo são exemplos ilustrativos.

## Hipótese e arquitetura

A estratégia separa três problemas:

1. **Onde prever:** uma árvore rasa divide o universo em folhas economicamente interpretáveis.
2. **O que prever:** uma regressão Ridge produz um ranking de retorno esperado dentro do universo elegível.
3. **Como monetizar:** a qualidade histórica fora da amostra de cada folha ajusta o alpha, que é convertido em uma carteira neutra e controlada por risco.

```text
Dados point-in-time
→ features conhecidas na decisão
→ árvore rasa de regiões
→ score Ridge
→ IC de Spearman por folha
→ ICIR com shrinkage
→ alpha ajustado por confiança
→ benchmark com pesos iguais
→ carteira otimizada
→ backtest walk-forward líquido de custos
→ validação estatística e robustez
```

O alpha proposto é:

$$
\alpha_{i,t}=c_{f(i),t}\,z(\widehat r_{i,t+1}),
$$

em que $c_{f(i),t}\in[0,1]$ é a confiança estimada para a folha do ativo usando apenas observações anteriores à decisão.

A versão otimizada resolve, em linhas gerais:

$$
\max_w\;\alpha_t^\top w-\lambda w^\top\Sigma_t w-\gamma\lVert w-w_{t-1}\rVert_1,
$$

sujeita a limites de exposição bruta, concentração, liquidez, turnover e neutralidade financeira, de mercado e setorial.

## Decisões de pesquisa atuais

| Componente | Especificação inicial |
|---|---|
| Tipo | *Cross-sectional long-short* |
| Árvore | Rasa, profundidade máxima 2 ou 3 |
| Função da árvore | Formar regiões de previsibilidade, não prever diretamente o retorno |
| Modelo preditivo | Uma regressão Ridge para as folhas elegíveis |
| Score | Retorno previsto padronizado transversalmente |
| Qualidade por folha | IC de Spearman por período |
| Confiança | ICIR com shrinkage, piso de volatilidade e limite entre 0 e 1 |
| Benchmark principal | Long no decil superior e short no inferior, com pesos iguais |
| Carteira principal | Mesma seleção, com pesos otimizados |
| Risco | Covariância com shrinkage; modelo fatorial é uma extensão possível |
| Rebalanceamento inicial | Mensal, sujeito a validação |
| Validação | Walk-forward com treino, validação e teste temporalmente separados |
| Mercado piloto | Ações listadas nos EUA |
| Dados piloto | `yfinance` 1.6.0, preço/volume e ações corporativas |
| Universo piloto | Snapshot estático dos constituintes atuais do S&P 500 |
| Alvo piloto | Retorno total futuro de um mês, neutralizado pela média cross-sectional |

As decisões do piloto estão em `configs/E000_contract.toml`, e os hashes da extração aceita estão em `configs/E000_data_snapshot.toml`. O contrato permanece em rascunho até registrar a revisão do código e congelar formalmente o protocolo; nenhum resultado poderá ser interpretado antes disso.

O uso do universo atual introduz survivorship bias e o `yfinance` não oferece garantia point-in-time ou histórico confiável de deslistados. A v0 serve para testar o pipeline e gerar evidência exploratória; qualquer conclusão final deverá reconhecer essas limitações ou ser reproduzida com uma fonte superior.

### Features e alvo v0

| Campo | Definição |
|---|---|
| Liquidez | `log(1 + mediana de Close × Volume em 20 sessões)` |
| Volatilidade | Desvio-padrão de retornos ajustados em 63 sessões, anualizado |
| Momentum | Retorno ajustado entre 252 e 21 sessões anteriores |
| Momentum residual | Momentum 12–1 menos beta passado × momentum 12–1 do SPY |
| Observação | Fechamento da última sessão mensal do calendário SPY |
| Execução | Abertura ajustada da sessão seguinte |
| Alvo | Retorno total até a abertura do rebalanceamento seguinte, menos média cross-sectional |
| Elegibilidade | 252 sessões, preço ≥ US$ 5 e dollar volume mediano ≥ US$ 10 milhões |

Os parâmetros exatos estão em `configs/features_v0.toml`. Elegibilidade é calculada apenas com informação disponível na decisão; disponibilidade posterior do label é registrada separadamente.

## Comparações obrigatórias

O modelo completo só será considerado útil se superar alternativas mais simples após custos:

| Variante | Pergunta respondida |
|---|---|
| Ridge no universo inteiro | A árvore agrega valor? |
| Folhas elegíveis com pesos iguais | O filtro de previsibilidade agrega valor? |
| Otimizador sem confiança por folha | O controle de risco agrega valor? |
| Confiança por IC médio | Estabilidade acrescenta informação? |
| ICIR sem shrinkage | O shrinkage reduz falsas descobertas? |
| ICIR com shrinkage | O modelo completo melhora o benchmark? |
| Folhas aleatórias | As regiões econômicas são melhores que divisões arbitrárias? |

A comparação central é **modelo completo versus pesos iguais nas folhas previsíveis**. A otimização não deve esconder a qualidade — ou a ausência de qualidade — do sinal.

## Validação mínima

Toda avaliação deve preservar a ordem temporal. A árvore, o Ridge, as transformações, o ICIR, a matriz de risco, os custos e os parâmetros da carteira devem ser ajustados apenas com informação disponível na data da decisão.

A primeira evidência empírica deve incluir:

- IC de Spearman por período e por folha, IC médio, ICIR e *hit rate*;
- retorno e Sharpe brutos e líquidos, drawdown, expected shortfall e turnover;
- exposições líquida, bruta, setorial e ao mercado, além de concentração;
- comparação com todos os benchmarks relevantes;
- estabilidade por subperíodo, liquidez, tamanho, setor e regime de volatilidade;
- Newey-West para a série de ICs, bootstrap em blocos, permutação e Deflated Sharpe Ratio;
- ablação separada de árvore, confiança, risco, custos e otimização.

## Documentação

| Arquivo | Papel |
|---|---|
| [`PLAN.md`](PLAN.md) | Plano de implementação, experimentos e produção do relatório |
| [`docs/Estudo.md`](docs/Estudo.md) | Especificação conceitual detalhada, fórmulas, riscos e plano de validação |
| [`docs/Diretrizes Relatório FInal.md`](docs/Diretrizes%20Relatório%20FInal.md) | Transcrição das regras oficiais do relatório final |
| [`docs/Relatório Final.md`](docs/Relatório%20Final.md) | Fonte do relatório final em Markdown; atualmente vazia |
| [`docs/Registro de IA.md`](docs/Registro%20de%20IA.md) | Registro auditável do uso de IA durante pesquisa, implementação e redação |
| [`AGENTS.md`](AGENTS.md) | Regras de trabalho e qualidade para colaboradores e agentes |
| [`CLAUDE.md`](CLAUDE.md) | Symlink para `AGENTS.md`; edite sempre `AGENTS.md`, nunca o link |

## Restrições do relatório final

Segundo as diretrizes atuais, a entrega deve ser um PDF anônimo, em português, horizontal 16:9, legível sem zoom e com no máximo cinco páginas — incluindo capa, referências e apêndices. Não haverá apresentação oral nem consulta a código ou links externos.

O conteúdo será desenvolvido em `docs/Relatório Final.md`. A diagramação e a conversão para o formato final serão realizadas posteriormente pelo responsável pelo projeto.

O relatório também precisa:

- cobrir conceito (20%), modelagem (20%), backtest (15%), resultados (15%), conclusão (10%), uso de IA generativa (15%) e identidade do robô (5%);
- apresentar nome, identidade visual e explicação do robô/estratégia;
- priorizar gráficos, tabelas e síntese; muito mais de 750 palavras é um sinal de excesso;
- omitir nomes, equipe, universidade, logotipos e qualquer elemento identificável.

## Próximos passos

1. Revisar e congelar `E000_contract`.
2. Construir o benchmark Ridge em walk-forward.
3. Formar decis long-short com pesos iguais e custos.
4. Adicionar árvore rasa, IC/ICIR e shrinkage em camadas separadas.
5. Implementar custos e o backtest walk-forward antes do otimizador.
6. Adicionar risco, restrições e otimização, sempre comparando com pesos iguais.
7. Executar ablações e testes de robustez; registrar resultados positivos e negativos.
8. Produzir o relatório final apenas com resultados reproduzíveis.

## Estrutura prevista

Os diretórios abaixo representam a arquitetura pretendida e devem ser criados conforme a implementação avançar:

```text
.
├── README.md
├── AGENTS.md
├── docs/
├── data/                 # não versionar dados brutos ou proprietários
├── configs/              # configurações reproduzíveis de experimentos
├── notebooks/            # exploração; lógica final deve migrar para src/
├── reports/              # artefatos pequenos e selecionados
├── src/
│   ├── data/
│   ├── features/
│   ├── models/
│   ├── portfolio/
│   ├── backtest/
│   ├── validation/
│   └── visualization/
└── tests/
```

## Reprodutibilidade

Cada experimento deverá registrar versões de dados, universo, calendário, horizonte do alvo, defasagens, períodos de treino/validação/teste, features, transformações, hiperparâmetros, custos, restrições, seed, variantes comparadas e métricas. Até que essa trilha exista e o backtest seja executado, qualquer afirmação de desempenho deve ser tratada como hipótese.

### Ambiente de desenvolvimento

```bash
uv sync --all-groups
uv run pytest
uv run ruff check .
uv run python -m beta_than_average check-contract configs/E000_contract.toml
uv run python -m beta_than_average snapshot-sp500 --output data/raw/universes/sp500_YYYY-MM-DD.csv --as-of YYYY-MM-DD
uv run python -m beta_than_average download-prices --universe data/raw/universes/sp500_YYYY-MM-DD.csv --output data/raw/yfinance/prices.csv.gz --start 2010-01-01 --end YYYY-MM-DD
uv run python -m beta_than_average check-prices --input data/raw/yfinance/prices.csv.gz --output reports/data_quality/prices.json
uv run python -m beta_than_average build-monthly-panel --prices data/raw/yfinance/prices.csv.gz --benchmark data/raw/yfinance/spy.csv.gz --universe data/raw/universes/sp500_YYYY-MM-DD.csv --config configs/features_v0.toml --output data/processed/monthly_model_panel_v0.csv.gz
```

O último comando deve listar decisões pendentes enquanto `E000_contract` estiver em rascunho. Um contrato marcado como `frozen` é rejeitado se contiver qualquer campo `TBD`.

## Commits

O projeto usa Conventional Commits exclusivamente no formato:

```text
<type>: <short description>
```

Não utilizar escopo no cabeçalho do commit.
