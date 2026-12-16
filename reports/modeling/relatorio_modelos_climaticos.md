# Avaliação inicial dos modelos climáticos

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting na configuração inicial do estudo: coordenadas manuais, janelas iniciadas em maio e atributos climáticos mensais básicos.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 975.05 | 0.0219 |
| Até fevereiro | Clima, ano e município | Ridge | 895.40 | 0.1752 |
| Safra completa | Clima, ano e município | SVR-RBF | 979.98 | 0.0120 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 975.05 | 0.0219 | -155.45 |
| Até fevereiro | Clima, ano e município | Ridge | 895.40 | 0.1752 | -235.09 |
| Safra completa | Clima, ano e município | SVR-RBF | 979.98 | 0.0120 | -150.51 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 895.40 kg/ha e R² de 0.1752. A redução do RMSE em relação à média municipal foi de 235.09 kg/ha (20.80%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -109.64 | +0.2422 |
| Até janeiro | SVR-RBF | -218.92 | +0.4938 |
| Até janeiro | Random Forest | -104.45 | +0.2356 |
| Até janeiro | Gradient Boosting | -259.17 | +0.6725 |
| Até fevereiro | Ridge | -232.87 | +0.4848 |
| Até fevereiro | SVR-RBF | -223.28 | +0.5026 |
| Até fevereiro | Random Forest | -161.81 | +0.3554 |
| Até fevereiro | Gradient Boosting | -353.91 | +0.8838 |
| Safra completa | Ridge | +28.07 | -0.0660 |
| Safra completa | SVR-RBF | -225.64 | +0.5074 |
| Safra completa | Random Forest | -158.34 | +0.3483 |
| Safra completa | Gradient Boosting | -379.18 | +0.9371 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 11 das 12 comparações com a configuração de ano e município. A única exceção foi o Ridge na safra completa, cujo RMSE aumentou 28,07 kg/ha. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela; os meses adicionais de março e abril não produziram melhora nesta rodada de modelos básicos.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Somente clima | Ridge | 975.05 | 0.0219 |
| Até janeiro | Clima, ano e município | SVR-RBF | 986.71 | -0.0017 |
| Até janeiro | Somente clima | SVR-RBF | 1005.85 | -0.0409 |
| Até janeiro | Clima, ano e município | Ridge | 1018.63 | -0.0675 |
| Até janeiro | Clima, ano e município | Random Forest | 1043.81 | -0.1209 |
| Até janeiro | Somente clima | Random Forest | 1062.41 | -0.1612 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 1131.45 | -0.3171 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Somente clima | Gradient Boosting | 1181.95 | -0.4373 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 895.40 | 0.1752 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 982.34 | 0.0072 |
| Até fevereiro | Clima, ano e município | Random Forest | 986.45 | -0.0011 |
| Até fevereiro | Somente clima | SVR-RBF | 987.27 | -0.0028 |
| Até fevereiro | Somente clima | Random Forest | 994.17 | -0.0169 |
| Até fevereiro | Somente clima | Ridge | 1003.92 | -0.0369 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 1036.71 | -0.1057 |
| Até fevereiro | Somente clima | Gradient Boosting | 1124.86 | -0.3018 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | SVR-RBF | 979.98 | 0.0120 |
| Safra completa | Clima, ano e município | Random Forest | 989.92 | -0.0082 |
| Safra completa | Somente clima | SVR-RBF | 997.41 | -0.0235 |
| Safra completa | Somente clima | Random Forest | 1001.82 | -0.0326 |
| Safra completa | Clima, ano e município | Gradient Boosting | 1011.44 | -0.0525 |
| Safra completa | Somente clima | Ridge | 1020.68 | -0.0718 |
| Safra completa | Somente clima | Gradient Boosting | 1078.43 | -0.1965 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Clima, ano e município | Ridge | 1156.34 | -0.3757 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
