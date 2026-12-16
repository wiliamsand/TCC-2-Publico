# Avaliação dos modelos climáticos — atributos de coeficiente fototérmico

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de coeficiente fototérmico.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 777.10 | 0.3787 |
| Até fevereiro | Clima, ano e município | Ridge | 751.16 | 0.4195 |
| Safra completa | Clima, ano e município | Ridge | 802.96 | 0.3367 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 777.10 | 0.3787 | -353.39 |
| Até fevereiro | Clima, ano e município | Ridge | 751.16 | 0.4195 | -379.34 |
| Safra completa | Clima, ano e município | Ridge | 802.96 | 0.3367 | -327.54 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 751.16 kg/ha e R² de 0.4195. A redução do RMSE em relação à média municipal foi de 379.34 kg/ha (33.55%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -350.90 | +0.6880 |
| Até janeiro | SVR-RBF | -299.40 | +0.6505 |
| Até janeiro | Random Forest | -242.14 | +0.5118 |
| Até janeiro | Gradient Boosting | -528.05 | +1.2241 |
| Até fevereiro | Ridge | -377.11 | +0.7292 |
| Até fevereiro | SVR-RBF | -360.91 | +0.7613 |
| Até fevereiro | Random Forest | -266.24 | +0.5561 |
| Até fevereiro | Gradient Boosting | -453.65 | +1.0863 |
| Safra completa | Ridge | -325.31 | +0.6464 |
| Safra completa | SVR-RBF | -294.89 | +0.6421 |
| Safra completa | Random Forest | -226.65 | +0.4827 |
| Safra completa | Gradient Boosting | -464.50 | +1.1071 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 802.96 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 777.10 | 0.3787 |
| Até janeiro | Clima, ano e município | Ridge | 777.37 | 0.3783 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 862.58 | 0.2345 |
| Até janeiro | Clima, ano e município | Random Forest | 906.12 | 0.1553 |
| Até janeiro | Clima, ano e município | SVR-RBF | 906.22 | 0.1551 |
| Até janeiro | Somente clima | SVR-RBF | 953.92 | 0.0638 |
| Até janeiro | Somente clima | Random Forest | 954.75 | 0.0622 |
| Até janeiro | Somente clima | Gradient Boosting | 997.15 | -0.0230 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 751.16 | 0.4195 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 844.71 | 0.2659 |
| Até fevereiro | Somente clima | Ridge | 861.01 | 0.2373 |
| Até fevereiro | Clima, ano e município | Random Forest | 882.02 | 0.1996 |
| Até fevereiro | Somente clima | SVR-RBF | 917.08 | 0.1347 |
| Até fevereiro | Somente clima | Random Forest | 927.59 | 0.1148 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 936.98 | 0.0968 |
| Até fevereiro | Somente clima | Gradient Boosting | 1014.68 | -0.0592 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 802.96 | 0.3367 |
| Safra completa | Clima, ano e município | SVR-RBF | 910.74 | 0.1467 |
| Safra completa | Clima, ano e município | Random Forest | 921.61 | 0.1262 |
| Safra completa | Somente clima | Random Forest | 924.04 | 0.1215 |
| Safra completa | Clima, ano e município | Gradient Boosting | 926.13 | 0.1176 |
| Safra completa | Somente clima | SVR-RBF | 937.33 | 0.0961 |
| Safra completa | Somente clima | Ridge | 950.46 | 0.0706 |
| Safra completa | Somente clima | Gradient Boosting | 1004.61 | -0.0383 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
