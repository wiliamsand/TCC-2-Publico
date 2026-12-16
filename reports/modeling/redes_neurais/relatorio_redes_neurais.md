# Avaliação das redes neurais MLP e LSTM

## Protocolo

MLP e LSTM receberam a mesma informação climática do conjunto de radiação solar. Cada mês possui as seis variáveis básicas. A MLP recebeu a sequência achatada; a LSTM recebeu matrizes com 4, 5 ou 7 passos mensais. Os dois atributos de radiação acumulada foram concatenados à saída climática das duas redes. Na composição combinada, ano padronizado e 13 indicadores municipais também foram concatenados.

Todas as padronizações foram ajustadas somente no treinamento de cada fold. As seis variáveis sequenciais foram padronizadas por canal usando todas as observações e meses disponíveis no treinamento. O alvo também foi padronizado no treinamento e convertido novamente para kg/ha nas previsões.

Foram mantidos os 12 folds externos e os quatro anos de validação interna expansiva. A validação escolheu entre quatro candidatos de cada arquitetura usando a semente 42 e o RMSE conjunto das 56 previsões internas. Cada candidato e modelo final foi treinado por 300 épocas completas, com Adam, taxa de aprendizado 0.01, MSE e recorte da norma do gradiente em 1,0. Não foi aplicada parada antecipada, evitando reservar ou reutilizar um ano externo para definir a duração do treinamento.

Depois da escolha interna, cada modelo foi reajustado com cinco sementes previamente fixadas: 7, 42, 2026, 27182, 31415. A semente 42 constitui a comparação principal com o Ridge; média e desvio-padrão das cinco execuções descrevem a estabilidade. O processamento foi feito em CPU com PyTorch 2.14.0+cpu e algoritmos determinísticos habilitados.

## Resultados

| Cenário | Entrada | Rede | RMSE semente 42 | R² semente 42 | RMSE médio | DP do RMSE | RMSE Ridge | ΔRMSE rede − Ridge |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Até janeiro | Clima, ano e município | LSTM | 806,95 | 0,330 | 843,17 | 47,26 | 772,40 | 34,55 |
| Até janeiro | Clima, ano e município | MLP | 644,44 | 0,573 | 656,99 | 67,62 | 772,40 | -127,95 |
| Até janeiro | Somente clima | LSTM | 959,50 | 0,053 | 948,16 | 79,72 | 775,28 | 184,22 |
| Até janeiro | Somente clima | MLP | 731,37 | 0,450 | 763,58 | 33,16 | 775,28 | -43,91 |
| Até fevereiro | Clima, ano e município | LSTM | 673,52 | 0,533 | 650,56 | 52,41 | 743,17 | -69,65 |
| Até fevereiro | Clima, ano e município | MLP | 662,38 | 0,549 | 712,61 | 43,88 | 743,17 | -80,79 |
| Até fevereiro | Somente clima | LSTM | 660,54 | 0,551 | 717,23 | 53,69 | 855,52 | -194,98 |
| Até fevereiro | Somente clima | MLP | 838,39 | 0,277 | 803,53 | 28,21 | 855,52 | -17,13 |
| Safra completa | Clima, ano e município | LSTM | 721,29 | 0,465 | 696,75 | 61,33 | 788,96 | -67,67 |
| Safra completa | Clima, ano e município | MLP | 727,51 | 0,455 | 804,53 | 75,35 | 788,96 | -61,45 |
| Safra completa | Somente clima | LSTM | 806,28 | 0,331 | 846,50 | 40,90 | 965,70 | -159,42 |
| Safra completa | Somente clima | MLP | 886,76 | 0,191 | 873,06 | 30,15 | 965,70 | -78,94 |

O menor RMSE principal foi obtido por **MLP**, no cenário **Até janeiro**, com entrada **Clima, ano e município**: **644,44 kg/ha** e R² **0,573**. O Ridge pareado apresentou 772,40 kg/ha, uma diferença de -127,95 kg/ha. Em relação à média histórica municipal, a redução foi 486,05 kg/ha.

Ao considerar a média das cinco sementes, o menor RMSE foi **650,56 ± 52,41 kg/ha**, obtido por **LSTM** em **Até fevereiro** com **Clima, ano e município**.

A arquitetura vencedora depende, portanto, do critério: MLP na execução principal com semente 42 e LSTM quando se considera o RMSE médio das cinco sementes. Essa diferença impede selecionar uma das redes apenas pelo menor valor pontual.

## Sensibilidade temporal do melhor resultado principal

Mantendo a MLP, o cenário, a entrada e a semente do melhor resultado principal, o período 2013–2023 apresentou RMSE de **665,37 kg/ha** para a rede e **799,42 kg/ha** para o Ridge. Em 2024, os valores foram **337,42 kg/ha** e **359,79 kg/ha**, respectivamente. A rede apresentou menor RMSE em **7 dos 12 anos externos**.

Essa separação verifica se o ganho agregado depende do último ano e não altera a avaliação principal de 2013–2024.

## Limitações

O conjunto possui somente 336 observações, e o primeiro fold treina com 168. Redes neurais podem apresentar maior variância e sobreajuste nesse tamanho amostral. As sementes adicionais quantificam parte dessa instabilidade, mas não representam incerteza estatística completa. A comparação principal usa a mesma semente 42 adotada anteriormente; os resultados médios não são tratados como um ensemble de previsões.

MLP e LSTM usam a mesma informação, porém a arquitetura impõe representações diferentes. A LSTM compartilha parâmetros entre passos temporais e preserva a ordem dos meses; a MLP possui uma entrada distinta para cada variável–mês. Como os atributos de radiação acumulada podem ser derivados dos valores mensais, eles reorganizam informação existente.

