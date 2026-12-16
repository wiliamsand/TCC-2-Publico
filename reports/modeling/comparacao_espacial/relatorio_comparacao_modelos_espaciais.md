# Comparação dos modelos: pontos manuais e centroides

Os mesmos quatro modelos, três composições de entrada, grades de hiperparâmetros, 12 folds externos, quatro validações internas, métricas e semente foram aplicados aos dois conjuntos. A única diferença entre os datasets é a série climática associada a Boa Vista do Incra e Quinze de Novembro.

## Melhores resultados de cada fonte

| Cenário | Ponto manual: modelo e composição | RMSE | R² | Centroide: modelo e composição | RMSE | R² | ΔRMSE |
|---|---|---:|---:|---|---:|---:|---:|
| Até janeiro | Ridge — Somente clima | 975,05 | 0,0219 | Ridge — Somente clima | 947,47 | 0,0764 | -27,58 |
| Até fevereiro | Ridge — Clima, ano e município | 895,40 | 0,1752 | Ridge — Clima, ano e município | 892,18 | 0,1811 | -3,22 |
| Safra completa | SVR-RBF — Clima, ano e município | 979,98 | 0,0120 | Ridge — Clima, ano e município | 910,13 | 0,1478 | -69,85 |

O ΔRMSE é calculado como centroide menos ponto manual; valores negativos indicam melhora com os centroides.

Entre as 24 combinações que usam clima, os centroides reduziram o RMSE em 9, aumentaram em 15 e não alteraram em 0. As 12 combinações de ano e município produziram previsões exatamente iguais, conforme esperado.

Como houve mais pioras que melhoras entre as combinações climáticas, a mudança para centroides não produziu um ganho preditivo consistente entre modelos e cenários.

O melhor resultado geral dos pontos manuais teve RMSE de 895,40 kg/ha; o melhor resultado geral dos centroides teve RMSE de 892,18 kg/ha. A diferença entre esses dois mínimos foi -3,22 kg/ha, equivalente a 0,36% de redução.

![Diferença de RMSE](figures/delta_rmse_centroides_vs_pontos_manuais.png)

## Sensibilidade ao ano de 2024

No melhor resultado geral dos centroides, a avaliação de 2013–2023 produziu RMSE de 898,18 kg/ha com pontos manuais e 909,37 kg/ha com centroides. Em 2024, os valores foram 864,20 e 674,78 kg/ha, respectivamente. Portanto, a pequena melhora agregada de 2013–2024 depende do resultado favorável do último ano.

A maior melhora pareada ocorreu no Ridge com clima, ano e município na safra completa. No fold de 2024, os parâmetros escolhidos mudaram de `{"model__alpha": 0.1}` para `{"model__alpha": 1000.0}`. O RMSE anual passou de 2658,62 para 812,06 kg/ha. Considerando somente 2013–2023 como diagnóstico, os valores são 903,39 e 918,53 kg/ha; nesse recorte, os centroides são piores.

A retirada de 2024 é uma análise posterior de sensibilidade e não substitui as métricas principais calculadas sobre 2013–2024. Ela mostra que a escolha interna da regularização pode amplificar uma pequena alteração nas entradas climáticas.

## Interpretação

A tabela `comparacao_metricas.csv` contém a comparação pareada de todas as 36 combinações. As métricas anuais e as 6.048 previsões alinhadas estão nos arquivos complementares. A escolha espacial será fundamentada pelo conjunto dessas diferenças e pela reprodutibilidade da coordenada, sem interpretar uma variação pequena de uma única combinação isoladamente.
