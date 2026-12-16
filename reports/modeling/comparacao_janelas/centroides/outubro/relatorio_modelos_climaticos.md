# Avaliação dos modelos climáticos — centroides e janela iniciada em outubro

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides calculados com a malha municipal de 2025, janelas iniciadas em outubro e atributos climáticos mensais básicos.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 773.91 | 0.3838 |
| Até fevereiro | Clima, ano e município | Ridge | 753.81 | 0.4154 |
| Safra completa | Clima, ano e município | Ridge | 799.93 | 0.3417 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 773.91 | 0.3838 | -356.59 |
| Até fevereiro | Clima, ano e município | Ridge | 753.81 | 0.4154 | -376.68 |
| Safra completa | Clima, ano e município | Ridge | 799.93 | 0.3417 | -330.57 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 753.81 kg/ha e R² de 0.4154. A redução do RMSE em relação à média municipal foi de 376.68 kg/ha (33.32%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -354.36 | +0.6935 |
| Até janeiro | SVR-RBF | -309.41 | +0.6691 |
| Até janeiro | Random Forest | -197.68 | +0.4268 |
| Até janeiro | Gradient Boosting | -389.19 | +0.9578 |
| Até fevereiro | Ridge | -374.46 | +0.7251 |
| Até fevereiro | SVR-RBF | -366.72 | +0.7714 |
| Até fevereiro | Random Forest | -213.44 | +0.4574 |
| Até fevereiro | Gradient Boosting | -373.93 | +0.9261 |
| Safra completa | Ridge | -328.35 | +0.6514 |
| Safra completa | SVR-RBF | -292.63 | +0.6378 |
| Safra completa | Random Forest | -208.41 | +0.4477 |
| Safra completa | Gradient Boosting | -391.65 | +0.9629 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 799.93 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 773.91 | 0.3838 |
| Até janeiro | Somente clima | Ridge | 784.00 | 0.3676 |
| Até janeiro | Clima, ano e município | SVR-RBF | 896.22 | 0.1736 |
| Até janeiro | Clima, ano e município | Random Forest | 950.58 | 0.0703 |
| Até janeiro | Somente clima | SVR-RBF | 970.56 | 0.0309 |
| Até janeiro | Somente clima | Random Forest | 972.46 | 0.0271 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 1001.44 | -0.0318 |
| Até janeiro | Somente clima | Gradient Boosting | 1015.40 | -0.0607 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 753.81 | 0.4154 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 838.90 | 0.2760 |
| Até fevereiro | Somente clima | Ridge | 869.86 | 0.2215 |
| Até fevereiro | Somente clima | SVR-RBF | 927.15 | 0.1156 |
| Até fevereiro | Clima, ano e município | Random Forest | 934.82 | 0.1009 |
| Até fevereiro | Somente clima | Random Forest | 951.43 | 0.0687 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 1016.70 | -0.0635 |
| Até fevereiro | Somente clima | Gradient Boosting | 1057.99 | -0.1516 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 799.93 | 0.3417 |
| Safra completa | Clima, ano e município | SVR-RBF | 912.99 | 0.1424 |
| Safra completa | Clima, ano e município | Random Forest | 939.85 | 0.0912 |
| Safra completa | Somente clima | SVR-RBF | 941.02 | 0.0890 |
| Safra completa | Somente clima | Random Forest | 976.56 | 0.0188 |
| Safra completa | Somente clima | Ridge | 978.75 | 0.0144 |
| Safra completa | Clima, ano e município | Gradient Boosting | 998.97 | -0.0267 |
| Safra completa | Somente clima | Gradient Boosting | 1051.36 | -0.1372 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
