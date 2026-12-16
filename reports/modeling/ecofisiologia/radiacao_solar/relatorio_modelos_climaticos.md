# Avaliação dos modelos climáticos — atributos de radiação solar

Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting usando os centroides municipais, a janela iniciada em outubro, os atributos mensais básicos e o grupo de radiação solar.

## Desenho da avaliação

Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em cada fold, os hiperparâmetros foram escolhidos por quatro validações anuais internas expansivas, formadas pelos quatro últimos anos disponíveis no treinamento externo. Como cada ano contém 14 municípios, minimizar a média do erro quadrático das quatro validações equivale a minimizar o RMSE conjunto de suas 56 previsões.

A padronização dos atributos numéricos e a codificação one-hot do município foram incluídas no pipeline e reajustadas em cada treinamento interno. O município foi representado por 13 colunas indicadoras, usando uma categoria como referência. Os modelos estocásticos usaram a semente 42.

Foram comparadas três composições: somente clima; somente ano e município; e clima, ano e município. A comparação entre as duas últimas permite medir se o clima acrescentou informação ao mesmo algoritmo além do contexto temporal e municipal.

## Melhores combinações por cenário

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 772.40 | 0.3862 |
| Até fevereiro | Clima, ano e município | Ridge | 743.17 | 0.4318 |
| Safra completa | Clima, ano e município | Ridge | 788.96 | 0.3596 |

## Melhores combinações que utilizam clima

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² | ΔRMSE vs. média municipal |
|---|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 772.40 | 0.3862 | -358.10 |
| Até fevereiro | Clima, ano e município | Ridge | 743.17 | 0.4318 | -387.33 |
| Safra completa | Clima, ano e município | Ridge | 788.96 | 0.3596 | -341.54 |

Um ΔRMSE negativo indica melhora em relação à média histórica municipal, cujo RMSE é 1.130,50 kg/ha.

O menor erro da rodada foi obtido por Ridge com clima, ano e município no cenário até fevereiro: RMSE de 743.17 kg/ha e R² de 0.4318. A redução do RMSE em relação à média municipal foi de 387.33 kg/ha (34.26%).

Entre as configurações sem clima, o menor RMSE foi 1128.27 kg/ha, obtido pelo Ridge. A diferença de -2.22 kg/ha em relação à média municipal foi pequena, reforçando a necessidade de uma comparação explícita com os atributos climáticos.

![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)

![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)

## Contribuição incremental do clima

| Cenário | Modelo | ΔRMSE do clima | ΔR² do clima |
|---|---|---|---|
| Até janeiro | Ridge | -355.87 | +0.6959 |
| Até janeiro | SVR-RBF | -328.30 | +0.7035 |
| Até janeiro | Random Forest | -216.94 | +0.4641 |
| Até janeiro | Gradient Boosting | -460.54 | +1.0996 |
| Até fevereiro | Ridge | -385.11 | +0.7415 |
| Até fevereiro | SVR-RBF | -379.97 | +0.7941 |
| Até fevereiro | Random Forest | -256.48 | +0.5383 |
| Até fevereiro | Gradient Boosting | -461.45 | +1.1013 |
| Safra completa | Ridge | -339.31 | +0.6693 |
| Safra completa | SVR-RBF | -297.32 | +0.6466 |
| Safra completa | Random Forest | -202.82 | +0.4369 |
| Safra completa | Gradient Boosting | -472.75 | +1.1228 |

Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que adicionar clima a ano e município melhorou o modelo.

O clima reduziu o RMSE em 12 das 12 comparações com a configuração de ano e município. Não houve exceção nessa comparação. O cenário até fevereiro apresentou o menor RMSE entre as melhores combinações de cada janela. O melhor resultado da safra completa foi 788.96 kg/ha.

![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)

## Todas as combinações

| Cenário | Configuração | Modelo | RMSE (kg/ha) | R² |
|---|---|---|---|---|
| Até janeiro | Clima, ano e município | Ridge | 772.40 | 0.3862 |
| Até janeiro | Somente clima | Ridge | 775.28 | 0.3816 |
| Até janeiro | Clima, ano e município | SVR-RBF | 877.33 | 0.2081 |
| Até janeiro | Clima, ano e município | Gradient Boosting | 930.08 | 0.1100 |
| Até janeiro | Clima, ano e município | Random Forest | 931.32 | 0.1076 |
| Até janeiro | Somente clima | SVR-RBF | 937.77 | 0.0952 |
| Até janeiro | Somente clima | Random Forest | 966.16 | 0.0396 |
| Até janeiro | Somente clima | Gradient Boosting | 997.31 | -0.0233 |
| Até janeiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até janeiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até janeiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até janeiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Até fevereiro | Clima, ano e município | Ridge | 743.17 | 0.4318 |
| Até fevereiro | Clima, ano e município | SVR-RBF | 825.65 | 0.2987 |
| Até fevereiro | Somente clima | Ridge | 855.52 | 0.2470 |
| Até fevereiro | Clima, ano e município | Random Forest | 891.78 | 0.1818 |
| Até fevereiro | Somente clima | SVR-RBF | 909.68 | 0.1486 |
| Até fevereiro | Clima, ano e município | Gradient Boosting | 929.18 | 0.1117 |
| Até fevereiro | Somente clima | Random Forest | 935.25 | 0.1001 |
| Até fevereiro | Somente clima | Gradient Boosting | 1042.18 | -0.1174 |
| Até fevereiro | Ano e município | Ridge | 1128.27 | -0.3097 |
| Até fevereiro | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Até fevereiro | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Até fevereiro | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |
| Safra completa | Clima, ano e município | Ridge | 788.96 | 0.3596 |
| Safra completa | Clima, ano e município | SVR-RBF | 908.30 | 0.1512 |
| Safra completa | Clima, ano e município | Gradient Boosting | 917.87 | 0.1332 |
| Safra completa | Somente clima | SVR-RBF | 932.35 | 0.1057 |
| Safra completa | Somente clima | Random Forest | 943.82 | 0.0835 |
| Safra completa | Clima, ano e município | Random Forest | 945.44 | 0.0804 |
| Safra completa | Somente clima | Ridge | 965.70 | 0.0405 |
| Safra completa | Somente clima | Gradient Boosting | 1039.47 | -0.1116 |
| Safra completa | Ano e município | Ridge | 1128.27 | -0.3097 |
| Safra completa | Ano e município | Random Forest | 1148.26 | -0.3565 |
| Safra completa | Ano e município | SVR-RBF | 1205.62 | -0.4954 |
| Safra completa | Ano e município | Gradient Boosting | 1390.62 | -0.9896 |

Foram produzidas 168 previsões externas por combinação. Os parâmetros escolhidos nos 432 ajustes externos e as métricas anuais estão nos arquivos CSV complementares. Os anos externos foram usados para comparar as configurações apresentadas, sem participar da seleção interna dos hiperparâmetros.
