# Avaliação dos modelos climáticos — atributos de precipitação

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de precipitação.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 863.93 | 0.2321 |
| Até fevereiro | Clima, ano e município | Ridge | 799.01 | 0.3432 |
| Safra completa | Clima, ano e município | Ridge | 850.97 | 0.2550 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 863.93 | 0.2321 | -266.57 |
| Até fevereiro | Clima, ano e município | Ridge | 799.01 | 0.3432 | -331.48 |
| Safra completa | Clima, ano e município | Ridge | 850.97 | 0.2550 | -279.53 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 799.01 kg/ha e R² de 0.3432. A redução do RMSE em relação à média municipal foi de 331.48 kg/ha (29.32%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -264.34 | +0.5418 |
| Até janeiro | SVR-RBF | -308.47 | +0.6673 |
| Até janeiro | Random Forest | -252.18 | +0.5304 |
| Até janeiro | Gradient Boosting | -414.77 | +1.0098 |
| Até fevereiro | Ridge | -329.26 | +0.6529 |
| Até fevereiro | SVR-RBF | -342.53 | +0.7290 |
| Até fevereiro | Random Forest | -263.65 | +0.5514 |
| Até fevereiro | Gradient Boosting | -418.46 | +1.0172 |
| Safra completa | Ridge | -277.30 | +0.5647 |
| Safra completa | SVR-RBF | -267.01 | +0.5890 |
| Safra completa | Random Forest | -236.41 | +0.5011 |
| Safra completa | Gradient Boosting | -450.51 | +1.0803 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 850.97 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 863.93 | 0.2321 |
| Até janeiro | Somente clima | Ridge | 879.41 | 0.2043 |
| Até janeiro | Clima, ano e município | Random Forest | 896.08 | 0.1739 |
| Até janeiro | Clima, ano e município | SVR-RBF | 897.15 | 0.1719 |
| Até janeiro | Somente clima | SVR-RBF | 928.80 | 0.1125 |
| Até janeiro | Somente clima | Random Forest | 944.42 | 0.0824 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 975.85 | 0.0203 |
| Até janeiro | Somente clima | Gradient Boosting | 1044.80 | -0.1231 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 799.01 | 0.3432 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 863.09 | 0.2336 |
| Até fevereiro | Clima, ano e município | Random Forest | 884.61 | 0.1949 |
| Até fevereiro | Somente clima | SVR-RBF | 902.84 | 0.1614 |
| Até fevereiro | Somente clima | Random Forest | 910.37 | 0.1473 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 972.17 | 0.0277 |
| Até fevereiro | Somente clima | Gradient Boosting | 1003.80 | -0.0367 |
| Até fevereiro | Somente clima | Ridge | 1016.90 | -0.0639 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 850.97 | 0.2550 |
| Safra completa | Clima, ano e município | Random Forest | 911.85 | 0.1446 |
| Safra completa | Clima, ano e município | SVR-RBF | 938.61 | 0.0936 |
| Safra completa | Clima, ano e município | Gradient Boosting | 940.11 | 0.0907 |
| Safra completa | Somente clima | SVR-RBF | 952.29 | 0.0670 |
| Safra completa | Somente clima | Random Forest | 962.97 | 0.0460 |
| Safra completa | Somente clima | Ridge | 1000.88 | -0.0306 |
| Safra completa | Somente clima | Gradient Boosting | 1053.81 | -0.1425 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
