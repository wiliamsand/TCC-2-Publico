# Avaliação dos modelos climáticos — atributos de deficiência hídrica

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de deficiência hídrica.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 834.10 | 0.2842 |
| Até fevereiro | Clima, ano e município | Ridge | 774.88 | 0.3823 |
| Safra completa | Clima, ano e município | Ridge | 908.58 | 0.1507 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 834.10 | 0.2842 | -296.39 |
| Até fevereiro | Clima, ano e município | Ridge | 774.88 | 0.3823 | -355.62 |
| Safra completa | Clima, ano e município | Ridge | 908.58 | 0.1507 | -221.92 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 774.88 kg/ha e R² de 0.3823. A redução do RMSE em relação à média municipal foi de 355.62 kg/ha (31.46%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -294.17 | +0.5939 |
| Até janeiro | SVR-RBF | -281.90 | +0.6176 |
| Até janeiro | Random Forest | -164.51 | +0.3608 |
| Até janeiro | Gradient Boosting | -376.01 | +0.9305 |
| Até fevereiro | Ridge | -353.39 | +0.6919 |
| Até fevereiro | SVR-RBF | -342.42 | +0.7288 |
| Até fevereiro | Random Forest | -233.66 | +0.4959 |
| Até fevereiro | Gradient Boosting | -376.30 | +0.9311 |
| Safra completa | Ridge | -219.70 | +0.4604 |
| Safra completa | SVR-RBF | -266.19 | +0.5874 |
| Safra completa | Random Forest | -189.22 | +0.4102 |
| Safra completa | Gradient Boosting | -402.75 | +0.9855 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 908.58 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 834.10 | 0.2842 |
| Até janeiro | Somente clima | Ridge | 864.07 | 0.2319 |
| Até janeiro | Clima, ano e município | SVR-RBF | 923.72 | 0.1221 |
| Até janeiro | Clima, ano e município | Random Forest | 983.75 | 0.0043 |
| Até janeiro | Somente clima | SVR-RBF | 995.20 | -0.0190 |
| Até janeiro | Somente clima | Random Forest | 999.69 | -0.0282 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 1014.61 | -0.0591 |
| Até janeiro | Somente clima | Gradient Boosting | 1053.83 | -0.1426 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 774.88 | 0.3823 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 863.20 | 0.2334 |
| Até fevereiro | Somente clima | Ridge | 900.64 | 0.1655 |
| Até fevereiro | Clima, ano e município | Random Forest | 914.60 | 0.1394 |
| Até fevereiro | Somente clima | SVR-RBF | 954.21 | 0.0633 |
| Até fevereiro | Somente clima | Random Forest | 967.31 | 0.0373 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 1014.32 | -0.0585 |
| Até fevereiro | Somente clima | Gradient Boosting | 1047.42 | -0.1287 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 908.58 | 0.1507 |
| Safra completa | Clima, ano e município | SVR-RBF | 939.44 | 0.0920 |
| Safra completa | Clima, ano e município | Random Forest | 959.04 | 0.0537 |
| Safra completa | Somente clima | SVR-RBF | 961.46 | 0.0489 |
| Safra completa | Somente clima | Random Forest | 974.45 | 0.0231 |
| Safra completa | Clima, ano e município | Gradient Boosting | 987.87 | -0.0040 |
| Safra completa | Somente clima | Ridge | 994.01 | -0.0165 |
| Safra completa | Somente clima | Gradient Boosting | 1052.98 | -0.1407 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
