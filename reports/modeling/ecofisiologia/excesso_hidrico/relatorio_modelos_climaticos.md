# Avaliação dos modelos climáticos — atributos de excesso hídrico

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de excesso hídrico.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 888.26 | 0.1883 |
| Até fevereiro | Clima, ano e município | Ridge | 810.77 | 0.3237 |
| Safra completa | Clima, ano e município | Ridge | 859.06 | 0.2408 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 888.26 | 0.1883 | -242.24 |
| Até fevereiro | Clima, ano e município | Ridge | 810.77 | 0.3237 | -319.73 |
| Safra completa | Clima, ano e município | Ridge | 859.06 | 0.2408 | -271.44 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 810.77 kg/ha e R² de 0.3237. A redução do RMSE em relação à média municipal foi de 319.73 kg/ha (28.28%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -136.85 | +0.2984 |
| Até janeiro | SVR-RBF | -269.62 | +0.5941 |
| Até janeiro | Random Forest | -179.12 | +0.3902 |
| Até janeiro | Gradient Boosting | -370.44 | +0.9188 |
| Até fevereiro | Ridge | -317.50 | +0.6334 |
| Até fevereiro | SVR-RBF | -298.59 | +0.6490 |
| Até fevereiro | Random Forest | -214.24 | +0.4590 |
| Até fevereiro | Gradient Boosting | -355.03 | +0.8862 |
| Safra completa | Ridge | -269.21 | +0.5504 |
| Safra completa | SVR-RBF | -272.57 | +0.5997 |
| Safra completa | Random Forest | -183.50 | +0.3989 |
| Safra completa | Gradient Boosting | -391.63 | +0.9628 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 859.06 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 888.26 | 0.1883 |
| Até janeiro | Clima, ano e município | SVR-RBF | 936.00 | 0.0986 |
| Até janeiro | Clima, ano e município | Random Forest | 969.14 | 0.0337 |
| Até janeiro | Somente clima | SVR-RBF | 984.04 | 0.0037 |
| Até janeiro | Clima, ano e município | Ridge | 991.42 | -0.0113 |
| Até janeiro | Somente clima | Random Forest | 997.15 | -0.0230 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 1020.18 | -0.0708 |
| Até janeiro | Somente clima | Gradient Boosting | 1068.02 | -0.1735 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 810.77 | 0.3237 |
| Até fevereiro | Somente clima | Ridge | 892.77 | 0.1800 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 907.04 | 0.1536 |
| Até fevereiro | Clima, ano e município | Random Forest | 934.02 | 0.1025 |
| Até fevereiro | Somente clima | SVR-RBF | 945.64 | 0.0800 |
| Até fevereiro | Somente clima | Random Forest | 957.48 | 0.0568 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 1035.59 | -0.1034 |
| Até fevereiro | Somente clima | Gradient Boosting | 1102.37 | -0.2502 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 859.06 | 0.2408 |
| Safra completa | Somente clima | Ridge | 910.97 | 0.1462 |
| Safra completa | Clima, ano e município | SVR-RBF | 933.05 | 0.1043 |
| Safra completa | Somente clima | SVR-RBF | 949.87 | 0.0718 |
| Safra completa | Clima, ano e município | Random Forest | 964.76 | 0.0424 |
| Safra completa | Somente clima | Random Forest | 973.19 | 0.0256 |
| Safra completa | Clima, ano e município | Gradient Boosting | 998.99 | -0.0267 |
| Safra completa | Somente clima | Gradient Boosting | 1062.08 | -0.1605 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
