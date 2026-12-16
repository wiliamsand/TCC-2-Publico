# Comparação com os trabalhos correlatos e sensibilidade à divisão dos dados

## Escopo da comparação

Este relatório compara os resultados publicados nos três trabalhos correlatos com o presente estudo e reproduz somente suas **estratégias de divisão** no conjunto de dados deste TCC. Trata-se de uma análise de sensibilidade: os dados, a região, a unidade amostral, as variáveis e a LSTM continuam sendo os deste trabalho. Portanto, o experimento não é uma replicação dos modelos publicados.

## Resultados informados pelos trabalhos correlatos

| Trabalho | Área e período | Divisão dos dados | Melhor modelo | Resultado informado |
|---|---|---|---|---|
| Guimarães (2019) | 27 municípios de Mato Grosso; 2010–2018 | um município inteiro em teste; ou uma célula município–ano em teste, repetida para os 27 municípios de 2018; validação de 25% | XGBoost | MAPE 4,46% (acurácia declarada 95,54%) em 2018 |
| Pereira, Beker e Schmoeller (2024) | 47 municípios do oeste do Paraná; 2008–2022 | 80% treino e 20% teste aleatórios; random_state=49 | Random Forest | RMSE 410,18 kg/ha; R² de teste 0,81 |
| Pereira (2024) — primeira análise | uma área agrícola; amostras espaciais e sete safras | 20 repetições aleatórias; 2/3 treino e 1/3 teste | depende do conjunto de atributos analisado | médias de RMSE e R² nas 20 repetições |
| Pereira (2024) — segunda análise | uma área agrícola; 102 pontos em sete safras (714 observações) | última safra reservada (1/7); 6/7 para modelagem, com 70/30; validação cruzada 10-fold | Random Forest ajustado | RMSE 0,407 t/ha (407 kg/ha); R² 0,837 |

Esses números não formam um ranking direto. Guimarães utiliza municípios de Mato Grosso, clima e solo e reporta principalmente MAPE. O artigo de Pereira, Beker e Schmoeller utiliza 47 municípios do oeste do Paraná. A tese de Pereira trabalha com pontos de uma área agrícola e inclui atributos químicos do solo. RMSE também depende da escala e da dispersão dos rendimentos, enquanto R² depende da variância do alvo no conjunto avaliado.

## Protocolo aplicado ao conjunto deste TCC

Foi fixada a configuração neural escolhida antes deste experimento: LSTM com cinco passos mensais de outubro a fevereiro, seis variáveis meteorológicas por mês, dois atributos de radiação acumulada, ano e município. A rede possui 32 unidades ocultas e `weight_decay=0.0001`, combinação selecionada em 9 dos 12 ajustes temporais anteriores. Foram mantidas 300 épocas, Adam com taxa 0.01, recorte de gradiente em 1,0 e as sementes 7, 42, 2026, 27182, 31415. Fixar o modelo permite observar a sensibilidade às divisões sem escolher novos hiperparâmetros a partir dos testes.

O resultado de referência selecionado em D16 permanece **650,56 ± 52,41 kg/ha**, com R² médio de 0,562. Ele usou ajuste interno em cada fold, que escolheu `weight_decay=0.0001` em nove folds e `0.01` em três. O novo controle temporal fixo deve ser usado para comparar as divisões deste relatório; ele não substitui silenciosamente o resultado selecionado em D16.

Na generalização para um município totalmente ausente, o identificador municipal foi retirado porque a rede não possui uma categoria aprendida para o novo município. Uma segunda referência temporal também foi executada sem esse identificador. O teste 1/7 da tese foi adaptado para a sua ideia operacional — reservar a última safra, 2024 — porque este TCC possui 24 safras, e não sete. Pereira (2024) não informa as sementes das 20 repetições nem do 10-fold; foram adotadas, respectivamente, 0 a 19 e 42. O corte 70/30 é apresentado como validação, de acordo com sua função no trabalho original.

## Resultados no conjunto deste TCC

| Divisão | Papel original | Folds | Entradas | RMSE agrupado | RMSE médio entre divisões | DP entre sementes | R² agrupado | MAPE agrupado |
|---|---|---:|---|---:|---:|---:|---:|---:|
| Aleatório 80/20 (semente 49) | teste | 1 | clima, ano, municipio | 256,86 | 256,86 | 12,08 | 0,916 | 8,83 |
| Aleatório 70/30 em 2001–2023 | validação | 1 | clima, ano, municipio | 278,81 | 278,81 | 7,44 | 0,909 | 11,08 |
| Validação cruzada aleatória 10-fold em 2001–2023 | validação cruzada | 10 | clima, ano, municipio | 281,85 | 279,01 | 6,00 | 0,907 | 10,91 |
| Município inteiro fora (14 folds) | teste | 14 | clima, ano | 286,12 | 282,55 | 6,89 | 0,906 | 10,67 |
| Aleatório 2/3–1/3 (20 repetições) | teste | 20 | clima, ano, municipio | 308,66 | 307,15 | 5,34 | 0,894 | 11,39 |
| Uma célula município–2024 por execução | teste | 14 | clima, ano, municipio | 330,22 | 242,99 | 13,11 | 0,004 | 6,83 |
| Última safra reservada (2024) | predição final | 1 | clima, ano, municipio | 340,95 | 340,95 | 21,66 | -0,064 | 7,21 |
| Temporal expansivo sem município | teste externo | 12 | clima, ano | 612,38 | 546,05 | 42,39 | 0,613 | 24,70 |
| Temporal expansivo (referência controlada) | teste externo | 12 | clima, ano, municipio | 624,15 | 548,18 | 67,53 | 0,595 | 25,56 |

O RMSE da referência temporal controlada foi **624,15 ± 67,53 kg/ha**. A divisão aleatória 80/20 produziu 256,86 kg/ha, diferença relativa de 58,85%. Nas 20 repetições de 2/3–1/3, o RMSE agrupado foi 308,66 kg/ha e a média dos RMSEs das divisões foi **307,15 kg/ha**, forma correspondente à descrição de Pereira (2024). Esta última representa uma redução de 50,79% em relação à referência temporal agrupada.

No 80/20, treino e teste compartilham **24 safras**. Assim, a rede pode aprender com outros municípios do mesmo ano que está tentando estimar e também com anos posteriores a algumas observações de teste. Essa condição explica por que uma melhora nessa divisão não demonstra maior capacidade de antecipar uma safra futura.

Reservar somente 2024 gerou 340,95 kg/ha e MAPE de 7,21%. Esse resultado coincide exatamente com o último fold da referência temporal, como esperado. Quando cada célula município–2024 foi retirada separadamente, mantendo os outros 13 municípios de 2024 no treinamento, o RMSE foi 330,22 kg/ha, variação de 3,14% frente ao mesmo conjunto de 14 alvos previsto sem observar nenhuma informação de rendimento de 2024. O MAPE temporal de 2024 foi 7,21%.

O teste com um município inteiro fora obteve RMSE agrupado de 286,12 kg/ha. Embora nenhum histórico do município testado entre no treinamento, os 24 anos aparecem simultaneamente em treino e teste: os demais 13 municípios informam à rede o comportamento regional de cada safra. O resultado mede transferência espacial com o ano conhecido, e não antecipação temporal.

## Comparação numérica aproximada com os resultados publicados

| Referência e divisão aproximada | Resultado publicado | Resultado deste TCC com a divisão correspondente | Leitura literal |
|---|---|---|---|
| Guimarães (2019), uma célula município–ano | XGBoost: MAPE 4,46% | LSTM: MAPE 6,83% | MAPE 2,37 ponto percentual maior |
| Pereira, Beker e Schmoeller (2024), 80/20 | RF: RMSE 410,18 kg/ha; R² 0,81 | LSTM: RMSE 256,86 kg/ha; R² 0,916 | RMSE 153,32 kg/ha menor |
| Pereira (2024), 10-fold | RF: RMSE 407 kg/ha; R² 0,837 | LSTM: média dos folds com RMSE 279,01 kg/ha e R² 0,906 | RMSE 127,99 kg/ha menor |

Essa leitura apenas informa a posição numérica das métricas. Ela não permite concluir que a LSTM deste TCC supera os algoritmos publicados: cada linha usa outra região, população, distribuição de rendimento e conjunto de atributos. Em especial, a tese inclui solo e amostras dentro de uma área, enquanto este estudo prevê médias municipais.

## Interpretação metodológica

As divisões respondem a perguntas diferentes. O protocolo temporal estima o desempenho para uma safra futura, usando somente anos anteriores. O 80/20 aleatório e o 2/3–1/3 avaliam a interpolação entre registros de anos e municípios já representados nos dois conjuntos. O 10-fold aleatório tem interpretação semelhante. O município inteiro fora mede transferência espacial para uma localidade sem histórico de rendimento no treinamento. A célula município–ano mede a capacidade de completar um painel parcialmente conhecido, pois os rendimentos do mesmo ano em outros municípios já estão disponíveis.

Por esse motivo, uma métrica menor nas divisões aleatórias deve ser descrita como **sensibilidade ao protocolo de avaliação**, e não como evolução do modelo de previsão antecipada. Para a pergunta principal deste TCC, a validação temporal continua sendo a estimativa mais coerente. Os resultados dos trabalhos correlatos servem para contextualizar as ordens de erro, desde que as diferenças de dados e objetivos permaneçam explícitas.

## Arquivos de auditoria

`protocol_splits.csv` registra tamanho, período e sobreposição temporal e espacial de cada divisão. `protocol_predictions.csv` mantém todas as previsões individualizadas. `protocol_metrics_by_split.csv`, `protocol_metrics_by_seed.csv` e `protocol_summary.csv` apresentam os níveis sucessivos de agregação. A média das 20 repetições pode ser consultada pela coluna `rmse_medio_entre_divisoes_kg_ha`; o RMSE agrupado preserva a forma de cálculo usada anteriormente neste TCC.
