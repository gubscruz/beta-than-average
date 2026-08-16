# Mosaico de Predizibilidade Condicional

Pesquisa de uma estratégia quantitativa *cross-sectional long-short* baseada na hipótese de que a previsibilidade dos retornos não é homogênea no mercado. Em vez de aplicar a mesma convicção a todo o universo, a proposta identifica regiões interpretáveis, mede onde o ranking de retornos funciona de forma estável e dimensiona as posições de acordo com essa evidência.

> **Estado atual:** E500 e o review adversarial E550 foram concluídos. Após corrigir preço ajustado na elegibilidade e deriva da carteira, o Ridge global aninhado tem IC médio 0,037 (`p_HAC=0,007`) e Sharpe líquido 1,14 em 96 meses. O teste temporal por deslocamentos circulares é limítrofe (`p=0,052`), o DSR é 94,0% sob 16 trilhas inventariadas e a camada condicional não melhorou o retorno. A evidência permanece exploratória por reutilização da amostra, universo estático e survivorship bias.

## Hipótese e arquitetura proposta

A hipótese original separa três problemas. O resultado empírico retido é apenas o Ridge global com pesos iguais; árvore, confiança e otimização abaixo descrevem o desenho que foi testado ou condicionado a portões:

1. **Onde prever:** uma árvore rasa divide o universo em folhas economicamente interpretáveis.
2. **O que prever:** uma regressão Ridge produz um ranking de retorno esperado dentro do universo elegível.
3. **Como monetizar:** a qualidade histórica fora da amostra de cada folha ajusta o alpha, que é convertido em uma carteira neutra e controlada por risco.

```text
Timestamps causais; universo piloto retrospectivo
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

## Decisões de pesquisa e resultado atual

| Componente | Especificação inicial |
|---|---|
| Tipo | *Cross-sectional long-short* |
| Regiões | Duas grades fixas testadas; árvore não executada após portão negativo |
| Função proposta | Formar regiões de previsibilidade, não prever diretamente o retorno |
| Modelo retido | Ridge global aninhado com pesos iguais |
| Score | Retorno previsto padronizado transversalmente |
| Qualidade por folha | IC de Spearman por período |
| Confiança | ICIR com shrinkage, piso de volatilidade e limite entre 0 e 1 |
| Benchmark principal | Long no decil superior e short no inferior, com pesos iguais |
| Carteira principal | Long D10, short D1, pesos iguais; otimização descartada pelo portão |
| Risco | Controle estrito testado e rejeitado; atribuição fatorial ainda pendente |
| Rebalanceamento | Mensal; trimestral é apenas sensibilidade |
| Validação | Walk-forward com treino, validação e teste temporalmente separados |
| Mercado piloto | Ações listadas nos EUA |
| Dados piloto | `yfinance` 1.6.0, preço/volume e ações corporativas |
| Universo piloto | Snapshot estático dos constituintes atuais do S&P 500 |
| Alvo piloto | Retorno total futuro de um mês, neutralizado pela média cross-sectional |

As decisões do piloto estão em `configs/E000_contract.toml`, e os hashes da extração aceita estão em `configs/E000_data_snapshot.toml`. O protocolo foi congelado na revisão `d9ff8c0`, antes da execução do primeiro modelo. A configuração E100 e seu registro imutável de resultados estão em `configs/E100_ridge_global.toml` e `configs/E100_result_snapshot.toml`.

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
| Elegibilidade | 252 sessões, `adjusted close` ≥ US$ 5 e dollar volume mediano ≥ US$ 10 milhões |

Os parâmetros exatos estão em `configs/features_v0.toml`. Elegibilidade é calculada apenas com informação disponível na decisão; disponibilidade posterior do label é registrada separadamente.

## Comparações e portões

A arquitetura proposta só seria considerada útil se superasse alternativas mais simples após custos. Os portões encerraram árvore e otimização depois que as camadas anteriores falharam:

| Variante | Pergunta respondida |
|---|---|
| Ridge no universo inteiro | A árvore agrega valor? |
| Folhas elegíveis com pesos iguais | O filtro de previsibilidade agrega valor? |
| Otimizador sem confiança por folha | O controle de risco agrega valor? |
| Confiança por IC médio | Estabilidade acrescenta informação? |
| ICIR sem shrinkage | O shrinkage reduz falsas descobertas? |
| ICIR com shrinkage | O modelo completo melhora o benchmark? |
| Folhas aleatórias | As regiões econômicas são melhores que divisões arbitrárias? |

A comparação central proposta era **modelo completo versus pesos iguais nas folhas previsíveis**. Como a confiança regional não melhorou o retorno, o portão encerrou árvore e otimização antes dessa comparação final.

## Validação e lacunas

Toda avaliação deve preservar a ordem temporal. A árvore, o Ridge, as transformações, o ICIR, a matriz de risco, os custos e os parâmetros da carteira devem ser ajustados apenas com informação disponível na data da decisão.

A evidência executada inclui as métricas abaixo; fatores, tamanho, capacidade e custos observáveis permanecem lacunas explícitas:

- IC de Spearman por período e por folha, IC médio, ICIR e *hit rate*;
- retorno e Sharpe brutos e líquidos, drawdown, expected shortfall e turnover;
- exposições líquida, bruta, setorial e ao mercado, além de concentração;
- comparação com todos os benchmarks relevantes;
- estabilidade por subperíodo, liquidez, tamanho, setor e regime de volatilidade;
- Newey-West para a série de ICs, bootstrap em blocos, permutação e Deflated Sharpe Ratio;
- ablação das camadas executadas e registro explícito de árvore/otimização não executadas pelos portões.

## Documentação

| Arquivo | Papel |
|---|---|
| [`PLAN.md`](PLAN.md) | Plano de implementação, experimentos e produção do relatório |
| [`docs/Estudo.md`](docs/Estudo.md) | Especificação conceitual detalhada, fórmulas, riscos e plano de validação |
| [`docs/Diretrizes Relatório FInal.md`](docs/Diretrizes%20Relatório%20FInal.md) | Transcrição das regras oficiais do relatório final |
| [`docs/Relatório Final.md`](docs/Relatório%20Final.md) | Rascunho consolidado do conteúdo do relatório final |
| [`docs/Registro de IA.md`](docs/Registro%20de%20IA.md) | Registro auditável do uso de IA durante pesquisa, implementação e redação |
| [`configs/E500_result_snapshot.toml`](configs/E500_result_snapshot.toml) | Validação estatística, robustez, limitações e hashes finais |
| [`configs/experiment_registry.toml`](configs/experiment_registry.toml) | Registro de todas as etapas executadas, cobertas ou puladas por portão |
| [`docs/review/E550/`](docs/review/E550/) | Pareceres adversariais, respostas e reprodução pós-correção |
| [`docs/assets/report-figures.manifest.json`](docs/assets/report-figures.manifest.json) | Proveniência dos visuais conceituais e empíricos |
| [`AGENTS.md`](AGENTS.md) | Regras de trabalho e qualidade para colaboradores e agentes |
| [`CLAUDE.md`](CLAUDE.md) | Symlink para `AGENTS.md`; edite sempre `AGENTS.md`, nunca o link |

## Restrições do relatório final

Segundo as diretrizes atuais, a entrega deve ser um PDF anônimo, em português, horizontal 16:9, legível sem zoom e com no máximo cinco páginas — incluindo capa, referências e apêndices. Não haverá apresentação oral nem consulta a código ou links externos.

O conteúdo será desenvolvido em `docs/Relatório Final.md`. A diagramação e a conversão para o formato final serão realizadas posteriormente pelo responsável pelo projeto.

O relatório também precisa:

- cobrir conceito (20%), modelagem (20%), backtest (15%), resultados (15%), conclusão (10%), uso de IA generativa (15%) e identidade do robô (5%);
- apresentar nome, identidade visual e explicação do robô/estratégia;
- incluir gráficos, imagens, diagramas ou ilustrações sempre que ajudarem a explicar conceitos, representar hipóteses, demonstrar ideias a comprovar ou comunicar resultados;
- distinguir visuais conceituais de evidências empíricas e informar a proveniência dos visuais baseados em resultados;
- priorizar síntese; muito mais de 750 palavras é um sinal de excesso;
- omitir nomes, equipe, universidade, logotipos e qualquer elemento identificável.

## Próximos passos de maior valor

1. Substituir composição e setores retrospectivos por universo histórico com delistados.
2. Pré-registrar a especificação e aguardar dados futuros realmente intocados.
3. Obter custos/borrow observáveis e estimar capacidade e exposição a fatores.
4. Diagramar `docs/Relatório Final.md` no formato final; o conteúdo e E550 já estão consolidados.

## Estrutura

Os diretórios principais do repositório são:

```text
.
├── README.md
├── AGENTS.md
├── docs/
├── data/                 # não versionar dados brutos ou proprietários
├── configs/              # configurações reproduzíveis de experimentos
├── reports/              # artefatos locais e manifestos de execução
├── src/beta_than_average/
│   ├── data/             # ingestão, qualidade e snapshots
│   ├── experiments/      # executores E100–E500
│   ├── features/         # painel mensal causal
│   ├── models/           # Ridge e walk-forward
│   ├── portfolio/        # pesos iguais, custos e risco
│   ├── regions/          # grades e confiança
│   ├── validation/       # inferência e robustez
│   └── visualization/    # visuais determinísticos
└── tests/
```

## Reprodutibilidade

Cada experimento registra versões de dados, universo, calendário, horizonte do alvo, defasagens, períodos, features, hiperparâmetros, custos, restrições, seed, variantes e métricas. O registro consolidado está em `configs/experiment_registry.toml`; desempenho continua sendo evidência exploratória, não promessa de execução.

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
uv run python -m beta_than_average run-e100 --panel data/processed/monthly_model_panel_v0.csv.gz --config configs/E100_ridge_global.toml --output-dir reports/experiments/E100_ridge_global
uv run python -m beta_than_average run-e210 --panel data/processed/monthly_model_panel_v0.csv.gz --config configs/E210_fixed_regions_shrinkage.toml --output-dir reports/experiments/E210_fixed_regions_shrinkage
uv run python -m beta_than_average run-e500 --config configs/E500_final_validation.toml --output-dir reports/experiments/E500_final_validation
uv run python -m beta_than_average build-report-figures --output-dir docs/assets --overwrite
```

O comando `check-contract` lista decisões pendentes enquanto um contrato estiver em rascunho. Um contrato marcado como `frozen` é rejeitado se contiver qualquer campo `TBD`; o executor E100 também rejeita uma configuração ainda não congelada.

## Commits

O projeto usa Conventional Commits exclusivamente no formato:

```text
<type>: <short description>
```

Não utilizar escopo no cabeçalho do commit.
