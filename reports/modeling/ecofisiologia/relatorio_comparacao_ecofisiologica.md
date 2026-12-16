# Comparação dos atributos ecofisiológicos

## Objetivo

Esta análise compara cada grupo de atributos derivados com o conjunto climático mensal básico obtido nos centroides municipais e com janela iniciada em outubro. Todos os grupos usam exatamente os mesmos municípios, anos, cenários, divisões temporais, modelos, grades de hiperparâmetros e métricas. Assim, a única diferença em cada par é a inclusão dos atributos do grupo avaliado.

Os atributos derivados são acrescentados às variáveis mensais básicas. A avaliação por grupos permite observar se cada família de atributos trouxe informação útil aos modelos. O conjunto `todos` verifica o efeito da inclusão simultânea das 24 variáveis criadas.

## Melhor resultado de cada grupo

| Grupo | Cenário | Modelo | RMSE (kg/ha) | ΔRMSE pareado (kg/ha) | Pares com melhora | Pares com piora |
|---|---|---|---:|---:|---:|---:|
| Precipitação | Até fevereiro | Ridge | 799,01 | 45,20 | 12 | 12 |
| Deficiência hídrica | Até fevereiro | Ridge | 774,88 | 21,07 | 5 | 19 |
| Excesso hídrico | Até fevereiro | Ridge | 810,77 | 56,95 | 3 | 21 |
| Temperatura | Até fevereiro | SVR-RBF | 868,56 | 29,66 | 11 | 13 |
| Radiação solar | Até fevereiro | Ridge | 743,17 | -10,65 | 23 | 1 |
| Coeficiente fototérmico | Até fevereiro | Ridge | 751,16 | -2,65 | 20 | 4 |
| Todos os grupos | Safra completa | Ridge | 843,71 | 43,78 | 13 | 11 |

As contagens consideram as 24 combinações que usam clima em cada grupo: três cenários, duas composições de entrada e quatro modelos. As 12 combinações de ano e município foram usadas como controle e produziram previsões idênticas em todos os conjuntos.

## Melhor resultado por cenário

| Grupo | Cenário | Entrada | Modelo | RMSE eco (kg/ha) | R² eco | Melhor RMSE básico (kg/ha) | Δ entre mínimos (kg/ha) |
|---|---|---|---|---:|---:|---:|---:|
| Precipitação | Até fevereiro | Clima, ano e município | Ridge | 799,01 | 0,343 | 753,81 | 45,20 |
| Precipitação | Até janeiro | Clima, ano e município | Ridge | 863,93 | 0,232 | 773,91 | 90,02 |
| Precipitação | Safra completa | Clima, ano e município | Ridge | 850,97 | 0,255 | 799,93 | 51,04 |
| Deficiência hídrica | Até fevereiro | Clima, ano e município | Ridge | 774,88 | 0,382 | 753,81 | 21,07 |
| Deficiência hídrica | Até janeiro | Clima, ano e município | Ridge | 834,10 | 0,284 | 773,91 | 60,19 |
| Deficiência hídrica | Safra completa | Clima, ano e município | Ridge | 908,58 | 0,151 | 799,93 | 108,65 |
| Excesso hídrico | Até fevereiro | Clima, ano e município | Ridge | 810,77 | 0,324 | 753,81 | 56,95 |
| Excesso hídrico | Até janeiro | Somente clima | Ridge | 888,26 | 0,188 | 773,91 | 114,35 |
| Excesso hídrico | Safra completa | Clima, ano e município | Ridge | 859,06 | 0,241 | 799,93 | 59,13 |
| Temperatura | Até fevereiro | Clima, ano e município | SVR-RBF | 868,56 | 0,224 | 753,81 | 114,75 |
| Temperatura | Até janeiro | Clima, ano e município | Ridge | 878,87 | 0,205 | 773,91 | 104,96 |
| Temperatura | Safra completa | Clima, ano e município | SVR-RBF | 924,06 | 0,121 | 799,93 | 124,14 |
| Radiação solar | Até fevereiro | Clima, ano e município | Ridge | 743,17 | 0,432 | 753,81 | -10,65 |
| Radiação solar | Até janeiro | Clima, ano e município | Ridge | 772,40 | 0,386 | 773,91 | -1,51 |
| Radiação solar | Safra completa | Clima, ano e município | Ridge | 788,96 | 0,360 | 799,93 | -10,97 |
| Coeficiente fototérmico | Até fevereiro | Clima, ano e município | Ridge | 751,16 | 0,419 | 753,81 | -2,65 |
| Coeficiente fototérmico | Até janeiro | Somente clima | Ridge | 777,10 | 0,379 | 773,91 | 3,20 |
| Coeficiente fototérmico | Safra completa | Clima, ano e município | Ridge | 802,96 | 0,337 | 799,93 | 3,03 |
| Todos os grupos | Até fevereiro | Clima, ano e município | Gradient Boosting | 880,69 | 0,202 | 753,81 | 126,87 |
| Todos os grupos | Até janeiro | Clima, ano e município | Random Forest | 885,15 | 0,194 | 773,91 | 111,25 |
| Todos os grupos | Safra completa | Clima, ano e município | Ridge | 843,71 | 0,268 | 799,93 | 43,78 |

O melhor resultado ecofisiológico foi **Radiação solar**, cenário **Até fevereiro**, entrada **Clima, ano e município** e modelo **Ridge**: RMSE de **743,17 kg/ha** e R² de **0,432**. Para a mesma combinação de cenário, entrada e modelo, o conjunto básico obteve **753,81 kg/ha**, resultando em ΔRMSE de **-10,65 kg/ha**.

Em relação à média histórica municipal (RMSE de 1130,50 kg/ha), o melhor resultado reduziu o erro em **387,33 kg/ha**.

As duas somas de radiação são derivadas da mesma série usada para calcular as médias mensais básicas e podem ser reconstruídas, salvo o arredondamento, ponderando essas médias pela quantidade de dias. Elas reorganizam informação já disponível. No Ridge, acrescentar essas combinações lineares depois da padronização modifica a geometria dos atributos e o efeito da penalização L2. A melhora observada pode decorrer dessa nova representação e não demonstra que uma nova condição ambiental foi incorporada.

## Diagnóstico temporal do melhor resultado

Mantendo exatamente o grupo, cenário, entrada e modelo vencedores, o período de 2013 a 2023 apresentou RMSE de **767,76 kg/ha** com os atributos ecofisiológicos e **777,85 kg/ha** com o conjunto básico. Em 2024, os valores foram **378,81 kg/ha** e **404,12 kg/ha**, respectivamente. O grupo derivado teve menor RMSE em **8 dos 12 anos** externos.

Essa separação verifica se o resultado agregado depende de 2024, ano que já havia alterado comparações anteriores. Ela não muda o protocolo nem remove o ano da avaliação principal.

## Interpretação metodológica

Os resultados por grupo são comparações exploratórias previamente definidas a partir dos temas do capítulo 2 do livro *Ecofisiologia da Soja*. Não foi montado posteriormente um subconjunto escolhendo variáveis individuais conforme o desempenho nos anos externos, pois isso usaria o conjunto de teste para selecionar atributos e tornaria a estimativa otimista. Uma futura seleção de atributos deverá ocorrer apenas dentro de cada conjunto de treinamento, em validação interna.

Valores negativos de ΔRMSE indicam melhora com os atributos derivados. A figura `figures/delta_rmse_grupos_ecofisiologicos.png` compara, em cada cenário, o menor RMSE de cada grupo com o menor RMSE do conjunto básico.
