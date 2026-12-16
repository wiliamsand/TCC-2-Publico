# Baselines e protocolo de validação temporal

A avaliação utiliza janela expansiva. O primeiro fold treina com as safras de 2001 a 2012 e prevê 2013. Cada fold seguinte incorpora a safra anterior ao treinamento e prevê o próximo ano, até 2024. Os 14 municípios do ano avaliado permanecem juntos fora do treinamento.

As métricas principais são calculadas conjuntamente sobre as 168 previsões fora da amostra. As métricas anuais são diagnósticas e não são usadas para formar uma média de folds.

Foram avaliadas duas referências constantes e duas tendências lineares. A tendência regional possui um único intercepto e uma única inclinação. A tendência com efeito municipal possui interceptos próprios para os 14 municípios e uma inclinação temporal comum. Todos os parâmetros são recalculados somente com os anos de treinamento de cada fold.

## Partições

| Fold | Treino | Teste | N treino | N teste |
|---:|---|---:|---:|---:|
| 1 | 2001–2012 | 2013 | 168 | 14 |
| 2 | 2001–2013 | 2014 | 182 | 14 |
| 3 | 2001–2014 | 2015 | 196 | 14 |
| 4 | 2001–2015 | 2016 | 210 | 14 |
| 5 | 2001–2016 | 2017 | 224 | 14 |
| 6 | 2001–2017 | 2018 | 238 | 14 |
| 7 | 2001–2018 | 2019 | 252 | 14 |
| 8 | 2001–2019 | 2020 | 266 | 14 |
| 9 | 2001–2020 | 2021 | 280 | 14 |
| 10 | 2001–2021 | 2022 | 294 | 14 |
| 11 | 2001–2022 | 2023 | 308 | 14 |
| 12 | 2001–2023 | 2024 | 322 | 14 |

## Resultados agregados

| Cenário | Baseline | RMSE (kg/ha) | R² |
|---|---|---:|---:|
| Até fevereiro | Média histórica municipal | 1130.50 | -0.3149 |
| Até fevereiro | Média histórica regional | 1149.70 | -0.3599 |
| Até fevereiro | Tendência linear com efeito municipal | 1133.75 | -0.3224 |
| Até fevereiro | Tendência linear regional | 1152.90 | -0.3675 |
| Até janeiro | Média histórica municipal | 1130.50 | -0.3149 |
| Até janeiro | Média histórica regional | 1149.70 | -0.3599 |
| Até janeiro | Tendência linear com efeito municipal | 1133.75 | -0.3224 |
| Até janeiro | Tendência linear regional | 1152.90 | -0.3675 |
| Safra completa | Média histórica municipal | 1130.50 | -0.3149 |
| Safra completa | Média histórica regional | 1149.70 | -0.3599 |
| Safra completa | Tendência linear com efeito municipal | 1133.75 | -0.3224 |
| Safra completa | Tendência linear regional | 1152.90 | -0.3675 |

Os baselines não usam atributos climáticos. Por isso, seus resultados são iguais nos três cenários; a repetição mantém o mesmo formato que será usado nas comparações posteriores.

A inclusão da tendência linear não melhorou as referências constantes. O RMSE da tendência com efeito municipal foi 3.25 kg/ha maior que o da média municipal, e o RMSE da tendência regional foi 3.20 kg/ha maior que o da média regional. Isso indica que uma extrapolação temporal linear simples não representou melhor as oscilações das safras de 2013 a 2024.
