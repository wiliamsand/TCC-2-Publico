# Avaliação dos modelos climáticos — atributos de todos os grupos ecofisiológicos

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de todos os grupos ecofisiológicos.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Random Forest | 885.15 | 0.1939 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 880.69 | 0.2020 |
| Safra completa | Clima, ano e município | Ridge | 843.71 | 0.2676 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Random Forest | 885.15 | 0.1939 | -245.34 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 880.69 | 0.2020 | -249.81 |
| Safra completa | Clima, ano e município | Ridge | 843.71 | 0.2676 | -286.79 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário safra completa: RMSE de 843.71 kg/ha e R² de 0.2676. A redução do RMSE em relação à média municipal foi de 286.79 kg/ha (25.37%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -72.62 | +0.1632 |
| Até janeiro | SVR-RBF | -271.34 | +0.5974 |
| Até janeiro | Random Forest | -263.11 | +0.5504 |
| Até janeiro | Gradient Boosting | -440.63 | +1.0611 |
| Até fevereiro | Ridge | -175.27 | +0.3753 |
| Até fevereiro | SVR-RBF | -267.74 | +0.5905 |
| Até fevereiro | Random Forest | -257.31 | +0.5398 |
| Até fevereiro | Gradient Boosting | -509.94 | +1.1916 |
| Safra completa | Ridge | -284.56 | +0.5773 |
| Safra completa | SVR-RBF | -260.34 | +0.5761 |
| Safra completa | Random Forest | -265.27 | +0.5544 |
| Safra completa | Gradient Boosting | -517.04 | +1.2044 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário safra completa apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 843.71 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Random Forest | 885.15 | 0.1939 |
| Até janeiro | Somente clima | Random Forest | 909.69 | 0.1486 |
| Até janeiro | Clima, ano e município | SVR-RBF | 934.28 | 0.1020 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 949.99 | 0.0715 |
| Até janeiro | Somente clima | SVR-RBF | 984.75 | 0.0023 |
| Até janeiro | Somente clima | Gradient Boosting | 1003.59 | -0.0362 |
| Até janeiro | Somente clima | Ridge | 1015.99 | -0.0620 |
| Até janeiro | Clima, ano e município | Ridge | 1055.65 | -0.1465 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 880.69 | 0.2020 |
| Até fevereiro | Clima, ano e município | Random Forest | 890.95 | 0.1833 |
| Até fevereiro | Somente clima | Random Forest | 907.53 | 0.1527 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 937.88 | 0.0950 |
| Até fevereiro | Clima, ano e município | Ridge | 953.00 | 0.0656 |
| Até fevereiro | Somente clima | SVR-RBF | 953.11 | 0.0654 |
| Até fevereiro | Somente clima | Gradient Boosting | 982.38 | 0.0071 |
| Até fevereiro | Somente clima | Ridge | 1035.66 | -0.1035 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 843.71 | 0.2676 |
| Safra completa | Clima, ano e município | Gradient Boosting | 873.58 | 0.2149 |
| Safra completa | Clima, ano e município | Random Forest | 882.99 | 0.1979 |
| Safra completa | Somente clima | Random Forest | 929.14 | 0.1118 |
| Safra completa | Clima, ano e município | SVR-RBF | 945.28 | 0.0807 |
| Safra completa | Somente clima | SVR-RBF | 958.49 | 0.0548 |
| Safra completa | Somente clima | Ridge | 960.20 | 0.0515 |
| Safra completa | Somente clima | Gradient Boosting | 973.13 | 0.0257 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
