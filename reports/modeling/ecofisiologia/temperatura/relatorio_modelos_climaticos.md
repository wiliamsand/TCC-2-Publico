# Avaliação dos modelos climáticos — atributos de temperatura

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de temperatura.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 878.87 | 0.2053 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 868.56 | 0.2239 |
| Safra completa | Clima, ano e município | SVR-RBF | 924.06 | 0.1215 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 878.87 | 0.2053 | -251.63 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 868.56 | 0.2239 | -261.94 |
| Safra completa | Clima, ano e município | SVR-RBF | 924.06 | 0.1215 | -206.43 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por SVR-RBF com clima, ano e município no cenário até fevereiro: RMSE de 868.56 kg/ha e R² de 0.2239. A redução do RMSE em relação à média municipal foi de 261.94 kg/ha (23.17%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -249.41 | +0.5150 |
| Até janeiro | SVR-RBF | -271.32 | +0.5973 |
| Até janeiro | Random Forest | -224.61 | +0.4788 |
| Até janeiro | Gradient Boosting | -482.87 | +1.1418 |
| Até fevereiro | Ridge | -215.92 | +0.4533 |
| Até fevereiro | SVR-RBF | -337.07 | +0.7193 |
| Até fevereiro | Random Forest | -255.85 | +0.5372 |
| Até fevereiro | Gradient Boosting | -433.66 | +1.0474 |
| Safra completa | Ridge | -200.69 | +0.4245 |
| Safra completa | SVR-RBF | -281.56 | +0.6169 |
| Safra completa | Random Forest | -220.26 | +0.4705 |
| Safra completa | Gradient Boosting | -451.58 | +1.0823 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 924.06 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 878.87 | 0.2053 |
| Até janeiro | Somente clima | Ridge | 886.48 | 0.1915 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 907.75 | 0.1522 |
| Até janeiro | Clima, ano e município | Random Forest | 923.65 | 0.1223 |
| Até janeiro | Clima, ano e município | SVR-RBF | 934.30 | 0.1019 |
| Até janeiro | Somente clima | Random Forest | 977.52 | 0.0169 |
| Até janeiro | Somente clima | SVR-RBF | 979.07 | 0.0138 |
| Até janeiro | Somente clima | Gradient Boosting | 990.00 | -0.0084 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 868.56 | 0.2239 |
| Até fevereiro | Clima, ano e município | Random Forest | 892.41 | 0.1807 |
| Até fevereiro | Somente clima | Ridge | 911.34 | 0.1455 |
| Até fevereiro | Clima, ano e município | Ridge | 912.35 | 0.1436 |
| Até fevereiro | Somente clima | Random Forest | 942.72 | 0.0857 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 956.96 | 0.0578 |
| Até fevereiro | Somente clima | SVR-RBF | 960.39 | 0.0511 |
| Até fevereiro | Somente clima | Gradient Boosting | 1023.11 | -0.0769 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | SVR-RBF | 924.06 | 0.1215 |
| Safra completa | Clima, ano e município | Ridge | 927.59 | 0.1148 |
| Safra completa | Clima, ano e município | Random Forest | 928.00 | 0.1140 |
| Safra completa | Clima, ano e município | Gradient Boosting | 939.05 | 0.0928 |
| Safra completa | Somente clima | SVR-RBF | 944.34 | 0.0825 |
| Safra completa | Somente clima | Random Forest | 968.83 | 0.0343 |
| Safra completa | Somente clima | Gradient Boosting | 997.16 | -0.0230 |
| Safra completa | Somente clima | Ridge | 1045.10 | -0.1237 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
