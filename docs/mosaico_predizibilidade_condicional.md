# Mosaico de Predizibilidade Condicional

Este documento descreve a estratégia efetivamente implementada e testada na B3. Configurações congeladas e snapshots de resultados são a fonte de verdade empírica.

## Tese

A previsibilidade pode variar entre regiões do mercado. “Região” significa um grupo de ativos que compartilha condições observáveis e no qual a relação entre sinais e retornos pode ser diferente. O Mosaico separa duas perguntas:

1. em qual região do mercado está cada ação;
2. dentro dessa região, qual ação tem o maior retorno esperado.

A árvore define regiões. Um Ridge por folha produz o ranking. IC e ICIR medem quanto esse ranking funcionou e quanto ele foi estável. A carteira monetiza apenas previsões com confiança positiva.

## Regiões: conceito e implementação

O conceito do Mosaico não define região como sinônimo de liquidez e volatilidade. Ele admite qualquer partição causal, observável e economicamente interpretável que possa ser sustentada pelos dados.

Nesta execução, as fontes disponíveis ofereciam cobertura reproduzível de preço e volume. Para manter quatro grupos com amostras utilizáveis, a implementação definiu as regiões por liquidez e volatilidade. Portanto, essas duas dimensões são a materialização testada da tese, não uma restrição conceitual da estratégia. Nenhuma outra definição de região faz parte dos resultados empíricos apresentados.

## Árvore fixa

A árvore tem profundidade 2 e quatro folhas. A cada fechamento mensal:

1. o universo é dividido pela mediana de liquidez, com desempate por símbolo;
2. cada ramo é dividido pela mediana de volatilidade, novamente com desempate determinístico.

As folhas são:

| Liquidez | Volatilidade |
|---|---|
| baixa | baixa |
| baixa | alta |
| alta | baixa |
| alta | alta |

Os cortes são contemporâneos, balanceados e não foram escolhidos pelo retorno de teste.

## Ridge por folha

Cada folha ajusta um Ridge independente. Os quatro modelos usam as mesmas variáveis: liquidez, volatilidade, momentum e momentum residual. A penalização é escolhida separadamente por folha usando apenas o período de seleção.

O score é padronizado dentro da folha e do mês:

$$Score_{i,t}=z\!\left(\widehat r_{i,t+1}\mid f(i,t)\right)$$

Essa padronização permite comparar scores gerados por modelos diferentes.

## IC, ICIR e confiança

O IC mensal de uma folha é a correlação de Spearman entre score e retorno futuro:

$$IC_{f,t}=Corr_{Spearman}(Score_{i,t},r_{i,t+1}),\quad i\in f$$

O IC mede ordenação naquele mês. O ICIR mede estabilidade no tempo. Para uma história com $T_f$ meses, a média é reduzida em direção a zero:

$$\widetilde{IC}_f=\frac{T_f}{T_f+12}\overline{IC}_f$$

Em seguida:

$$ICIR^{shrunk}_f=\sqrt{12}\frac{\widetilde{IC}_f}{\max(\sigma(IC_f),0{,}05)}$$

O multiplicador usado pela estratégia é:

$$c_f=clip(ICIR^{shrunk}_f,0,1)$$

Ele é uma regra heurística causal, não uma probabilidade de acerto. Cada fold começa com 12 ICs de calibração. Durante o teste, um novo IC só entra depois que seu retorno terminou e antes da próxima decisão elegível.

## Alpha e carteira

O alpha combina direção e estabilidade:

$$\alpha_{i,t}=Score_{i,t}\times c_{f(i,t),t}$$

Ativos com confiança zero são excluídos antes do ranking da carteira. Entre os restantes:

1. o decil com maior alpha forma o lado long;
2. o decil com menor alpha forma o lado short;
3. o long recebe peso total de `+50%`, dividido igualmente entre seus ativos;
4. o short recebe peso total de `−50%`, também dividido igualmente;
5. os demais ativos recebem peso zero.

Assim, a exposição bruta alvo é 100% e a exposição financeira líquida alvo é zero. Com $N_L$ comprados e $N_S$ vendidos, cada peso é $+0{,}5/N_L$ no long e $-0{,}5/N_S$ no short. Se houver menos de dois ativos elegíveis, a carteira fica em caixa. A regra garante neutralidade em reais, mas não neutralidade de beta, setor ou fatores.

Não há otimizador, neutralidade de beta ou neutralidade setorial. A separação entre sinal e carteira permite comparar as camadas sob a mesma regra de pesos e custos.

## Validação temporal

Cada fold contém quatro papéis independentes:

```text
60 meses de treino
→ embargo
→ 11 meses de seleção do Ridge
→ embargo
→ 12 meses de calibração de IC/ICIR
→ embargo
→ 12 meses de teste
```

O treino é expansivo e o processo avança 12 meses por fold. O teste não escolhe cortes, features, penalizações ou parâmetros de confiança.

## Resultado resumido

Nas quatro regiões testadas de liquidez e volatilidade, o Ridge por folha, isoladamente, foi materialmente inferior ao Ridge global. A confiança recuperou boa parte da perda, mas a estratégia completa não superou o controle global pareado. A única folha com IC positivo após Holm foi baixa liquidez e alta volatilidade.

Esse resultado sustenta heterogeneidade exploratória, não valor incremental comprovado. Ele não permite concluir que toda definição possível de região teria o mesmo resultado. Outras partições podem se comportar de forma diferente, mas não foram testadas. O universo retrospectivo, a concentração, a ausência de placebo temporal estimável e a falta de dados de capacidade limitam qualquer uso prático.
