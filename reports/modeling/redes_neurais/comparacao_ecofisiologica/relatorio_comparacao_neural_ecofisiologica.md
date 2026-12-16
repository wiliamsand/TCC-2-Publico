# Comparação neural dos atributos ecofisiológicos

## Critério de seleção da rede

A configuração neural foi escolhida a partir da avaliação anterior pelo menor RMSE médio entre as cinco sementes. Em caso de igualdade, os desempates definidos são o menor desvio-padrão do RMSE e o maior R² médio, nessa ordem. O protocolo selecionou **LSTM**, cenário **Até fevereiro**, com entrada **Clima, ano e município**. Na etapa de seleção, essa combinação obteve RMSE médio de 650,56 ± 52,41 kg/ha e R² médio de 0,562.

## Protocolo da comparação

A arquitetura, o cenário e a composição selecionados foram fixados. A sequência da LSTM contém outubro, novembro, dezembro, janeiro e fevereiro, com as seis variáveis climáticas mensais em cada passo. Os atributos de cada grupo ecofisiológico foram padronizados no treinamento e concatenados como entradas estáticas, juntamente com ano e indicadores municipais. O conjunto básico contém somente a sequência mensal, ano e município.

Foram avaliados o conjunto básico, seis grupos ecofisiológicos e a união dos 24 atributos. Para cada grupo, foram mantidos 12 folds externos expansivos, quatro validações internas anuais, quatro candidatos da LSTM, a semente 42 na escolha interna, 300 épocas e as cinco sementes 7, 42, 2026, 27182, 31415 no reajuste externo. As previsões das sementes permaneceram separadas; a média abaixo é a média dos cinco RMSEs, e não o resultado de um ensemble.

Quando um atributo derivado apresentou desvio-padrão nulo no treinamento de um fold, o divisor foi substituído por 1. Nesse caso, o atributo padronizado fica igual a zero no treinamento. A média e a identificação do desvio nulo usam somente os anos de treinamento, sem consultar o teste externo.

## Resultados

| Posição | Grupo | RMSE semente 42 | RMSE médio | DP do RMSE | R² médio | ΔRMSE médio vs. básico | Variação vs. básico |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | Radiação solar | 673,52 | 650,56 | 52,41 | 0,562 | -107,14 | -14,14% |
| 2 | Coeficiente fototérmico | 589,49 | 657,69 | 81,28 | 0,550 | -100,01 | -13,20% |
| 3 | Todos os grupos | 627,18 | 670,16 | 57,39 | 0,535 | -87,54 | -11,55% |
| 4 | Precipitação | 679,55 | 672,71 | 45,86 | 0,533 | -85,00 | -11,22% |
| 5 | Deficiência hídrica | 763,28 | 674,64 | 105,76 | 0,523 | -83,07 | -10,96% |
| 6 | Temperatura | 614,23 | 686,21 | 73,30 | 0,511 | -71,50 | -9,44% |
| 7 | Excesso hídrico | 844,65 | 742,11 | 82,83 | 0,428 | -15,60 | -2,06% |
| 8 | Clima mensal básico | 830,87 | 757,70 | 72,71 | 0,405 | 0,00 | 0,00% |

O menor RMSE médio foi obtido por **Radiação solar**, com **650,56 ± 52,41 kg/ha** e R² médio de **0,562**. O conjunto básico apresentou 757,70 ± 72,71 kg/ha. A diferença foi de -107,14 kg/ha, ou -14,14%.

Dos sete conjuntos com atributos derivados, **7** apresentaram RMSE médio inferior ao básico. O grupo vencedor superou o básico em **9 dos 12 anos externos**, considerando em cada ano a média dos RMSEs das cinco sementes.

## Interpretação e limite da seleção

O experimento permite verificar se cada representação ecofisiológica ajuda a LSTM selecionada sob o mesmo protocolo temporal. Diferenças de desempenho são associações preditivas neste conjunto; não demonstram efeito causal dos fatores ambientais.

Os anos externos de 2013 a 2024 já foram consultados nas comparações anteriores que motivaram a escolha da arquitetura, do cenário e da composição. Portanto, esta rodada é uma comparação exploratória e não fornece uma estimativa final em um teste intocado. A escolha de um grupo a partir desta tabela também deve ser registrada como seleção de modelo. Uma avaliação futura totalmente independente exigiria novas safras ainda não usadas ou um protocolo externo adicional que incluísse todas as escolhas.

A configuração neural de partida foi escolhida em uma avaliação que já usava os atributos de radiação. Isso pode favorecer a compatibilidade entre a LSTM selecionada e esse grupo. O experimento responde como a configuração neural escolhida se comporta ao trocar os atributos estáticos; uma comparação conjunta e simétrica exigiria incluir arquitetura, cenário, composição e grupo no mesmo nível interno de seleção.

