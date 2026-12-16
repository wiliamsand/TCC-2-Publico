# Comparação das janelas climáticas iniciadas em maio e outubro

Foram usados os dados dos centroides municipais nas duas janelas. A janela de outubro remove maio, junho, julho, agosto e setembro e preserva as mesmas observações município–safra, os cortes finais, os quatro modelos, as três composições de entrada, as grades de hiperparâmetros, os 12 folds externos, as quatro validações internas, a semente e as métricas. Neste experimento, o nome `safra completa` identifica o corte final em abril; para a janela de outubro, a entrada desse cenário cobre outubro–abril.

## Melhores resultados por cenário

| Cenário | Maio: modelo e composição | RMSE | R² | Outubro: modelo e composição | RMSE | R² | ΔRMSE entre os mínimos |
|---|---|---:|---:|---|---:|---:|---:|
| Até janeiro | Ridge — Somente clima | 947,47 | 0,0764 | Ridge — Clima, ano e município | 773,91 | 0,3838 | -173,56 |
| Até fevereiro | Ridge — Clima, ano e município | 892,18 | 0,1811 | Ridge — Clima, ano e município | 753,81 | 0,4154 | -138,36 |
| Safra completa | Ridge — Clima, ano e município | 910,13 | 0,1478 | Ridge — Clima, ano e município | 799,93 | 0,3417 | -110,21 |

O ΔRMSE da tabela compara o menor erro de cada janela. A comparação pareada abaixo mantém cenário, composição e algoritmo.

Entre as 24 combinações que usam clima, iniciar em outubro reduziu o RMSE em 23, aumentou em 1 e não alterou em 0. As 12 combinações de ano e município produziram previsões exatamente iguais, pois não usam os meses climáticos.

![Diferença de RMSE](figures/delta_rmse_outubro_vs_maio.png)

## Melhor resultado e sensibilidade temporal

O melhor resultado de outubro foi Ridge com clima, ano e município no cenário até fevereiro: RMSE de 753,81 kg/ha e R² de 0,4154. A mesma combinação iniciada em maio apresentou RMSE de 892,18 kg/ha e R² de 0,1811. A redução foi de 138,36 kg/ha, equivalente a 15,51%.

Em relação à média histórica municipal, cujo RMSE é 1130,50 kg/ha, o melhor resultado de outubro reduziu o erro em 376,68 kg/ha ou 33,32%.

Como diagnóstico de sensibilidade, ao retirar 2024 a mesma combinação obteve RMSE de 909,37 kg/ha com início em maio e 777,85 kg/ha com início em outubro, uma redução de 131,52 kg/ha. Em 2024, os RMSEs foram 674,78 e 404,12 kg/ha, respectivamente. Outubro melhorou o RMSE anual em 8 dos 12 anos e piorou em 4. Assim, o ganho agregado não depende somente de 2024, embora varie entre as safras.

## Exceções e decisão

A exceção foi Ridge com somente clima no cenário safra completa: o RMSE aumentou de 914,61 para 978,75 kg/ha.

A janela iniciada em outubro será a referência para a etapa de indicadores ecofisiológicos. A decisão se apoia na melhora de 23 das 24 comparações climáticas, no menor resultado agregado e na persistência do ganho quando 2024 é retirado do diagnóstico. Essa escolha não define o modelo final.

As 36 métricas pareadas, as 432 métricas anuais, as 6.048 previsões e os 432 registros de ajuste alinhados estão nos arquivos CSV deste diretório.
