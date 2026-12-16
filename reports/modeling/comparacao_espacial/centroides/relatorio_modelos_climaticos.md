# Avaliação dos modelos climáticos — centroides municipais

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides calculados com a malha municipal de 2025, janelas iniciadas em maio e atributos climáticos mensais básicos.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 947.47 | 0.0764 |
| Até fevereiro | Clima, ano e município | Ridge | 892.18 | 0.1811 |
| Safra completa | Clima, ano e município | Ridge | 910.13 | 0.1478 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 947.47 | 0.0764 | -183.03 |
| Até fevereiro | Clima, ano e município | Ridge | 892.18 | 0.1811 | -238.32 |
| Safra completa | Clima, ano e município | Ridge | 910.13 | 0.1478 | -220.36 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 892.18 kg/ha e R² de 0.1811. A redução do RMSE em relação à média municipal foi de 238.32 kg/ha (21.08%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -145.77 | +0.3165 |
| Até janeiro | SVR-RBF | -207.54 | +0.4705 |
| Até janeiro | Random Forest | -79.12 | +0.1805 |
| Até janeiro | Gradient Boosting | -280.74 | +0.7222 |
| Até fevereiro | Ridge | -236.09 | +0.4908 |
| Até fevereiro | SVR-RBF | -216.08 | +0.4880 |
| Até fevereiro | Random Forest | -156.18 | +0.3439 |
| Até fevereiro | Gradient Boosting | -329.70 | +0.8316 |
| Safra completa | Ridge | -218.14 | +0.4575 |
| Safra completa | SVR-RBF | -218.78 | +0.4935 |
| Safra completa | Random Forest | -155.77 | +0.3431 |
| Safra completa | Gradient Boosting | -372.18 | +0.9225 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 910.13 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 947.47 | 0.0764 |
| Até janeiro | Clima, ano e município | Ridge | 982.51 | 0.0069 |
| Até janeiro | Clima, ano e município | SVR-RBF | 998.09 | -0.0249 |
| Até janeiro | Somente clima | SVR-RBF | 1013.40 | -0.0566 |
| Até janeiro | Somente clima | Random Forest | 1069.09 | -0.1759 |
| Até janeiro | Clima, ano e município | Random Forest | 1069.14 | -0.1760 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 1109.89 | -0.2673 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Somente clima | Gradient Boosting | 1186.53 | -0.4484 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 892.18 | 0.1811 |
| Até fevereiro | Somente clima | SVR-RBF | 984.89 | 0.0020 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 989.55 | -0.0074 |
| Até fevereiro | Clima, ano e município | Random Forest | 992.08 | -0.0126 |
| Até fevereiro | Somente clima | Ridge | 1005.37 | -0.0399 |
| Até fevereiro | Somente clima | Random Forest | 1014.41 | -0.0587 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 1060.92 | -0.1580 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Somente clima | Gradient Boosting | 1144.23 | -0.3470 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 910.13 | 0.1478 |
| Safra completa | Somente clima | Ridge | 914.61 | 0.1394 |
| Safra completa | Clima, ano e município | SVR-RBF | 986.85 | -0.0019 |
| Safra completa | Clima, ano e município | Random Forest | 992.49 | -0.0134 |
| Safra completa | Somente clima | SVR-RBF | 993.37 | -0.0152 |
| Safra completa | Somente clima | Random Forest | 1014.14 | -0.0581 |
| Safra completa | Clima, ano e município | Gradient Boosting | 1018.44 | -0.0671 |
| Safra completa | Somente clima | Gradient Boosting | 1058.93 | -0.1536 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
