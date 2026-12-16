# Passo a passo metodológico

Este documento registra o desenvolvimento do estudo sobre a previsão da produtividade da soja no Alto Jacuí/RS. Cada etapa apresenta o procedimento adotado, sua justificativa e seu estado de execução. Consulte as [fontes de dados e os arquivos utilizados](README.md#fontes-de-dados) e a bibliografia do [TCC](TCC%202%20Wiliam%20Final.pdf).

## 1. Objetivo e delimitação

O estudo tem como objetivo desenvolver e comparar modelos de aprendizado de máquina para estimar o rendimento médio municipal da soja, em kg/ha, utilizando dados públicos do IBGE/PAM e da NASA POWER.

O recorte geográfico abrange os 14 municípios do Alto Jacuí/RS: Boa Vista do Cadeado, Boa Vista do Incra, Colorado, Cruz Alta, Fortaleza dos Valos, Ibirubá, Lagoa dos Três Cantos, Não-Me-Toque, Quinze de Novembro, Saldanha Marinho, Salto do Jacuí, Santa Bárbara do Sul, Selbach e Tapera.

**Estado:** escopo definido na proposta aprovada do TCC 1.

## 2. Coleta dos dados agrícolas

Os dados foram obtidos na tabela 1612 do SIDRA/IBGE, vinculada à Produção Agrícola Municipal (PAM), com os seguintes filtros:

- produto: soja (em grão);
- municípios: os 14 integrantes da região de estudo;
- anos: 2001 a 2024;
- variáveis: área plantada (ha), área colhida (ha), quantidade produzida (t) e rendimento médio da produção (kg/ha).

O início em 2001 foi escolhido porque, conforme a consulta realizada pelo pesquisador, a partir desse ano todos os municípios apresentavam dados completos. O arquivo disponível contém 336 registros, correspondentes a 14 municípios em 24 anos, sem duplicação da chave município–ano.

**Arquivo:** `data/raw/ibge/producao.csv`.

**Estado:** coleta concluída. A consulta original ao SIDRA foi realizada em 4 de agosto de 2026, conforme informado pelo pesquisador em 6 de outubro de 2026. A [seção 4.1 do TCC](TCC%202%20Wiliam%20Final.pdf) (p. 4) descreve a seleção e a validação dos dados agrícolas. A função [`load_ibge`](scripts/preprocess_dataset.py#L170) verifica os registros por município e ano.

## 3. Coleta dos dados climáticos com pontos manuais

Para a coleta inicial, foi escolhido manualmente no Google Earth um ponto próximo ao centro de cada município. Esses pontos representam aproximações visuais e não centroides geométricos calculados a partir dos limites territoriais.

As coordenadas foram utilizadas em consultas pontuais à API diária da NASA POWER, na comunidade agroclimatológica (`AG`), para o período de 01/05/2000 a 30/04/2026.

| Parâmetro | Variável coletada |
|---|---|
| `T2M` | Temperatura média do ar a 2 m |
| `T2M_MAX` | Temperatura máxima do ar a 2 m |
| `T2M_MIN` | Temperatura mínima do ar a 2 m |
| `PRECTOTCORR` | Precipitação total corrigida |
| `RH2M` | Umidade relativa do ar a 2 m |
| `ALLSKY_SFC_SW_DWN` | Radiação solar incidente de ondas curtas na superfície |

Foram armazenados 14 CSVs, cada um com 9.496 registros diários. A inspeção inicial não encontrou campos vazios nem valores `-999` nesses arquivos. Isso não substitui a validação completa dos dados.

**Script:** `scripts/download_nasa.py`.

**Arquivos:** `data/raw/nasa/<municipio>.csv`.

**Estado:** coleta inicial concluída. A data de coleta e a conferência das unidades e dos metadados da API ainda precisam ser documentadas. O uso dos dados climáticos posteriores a abril de 2024 permanece a definir, pois o alvo agrícola disponível termina em 2024.

### 3.1 Centroides municipais e nova coleta controlada

Para substituir a escolha visual por um procedimento reproduzível, foi utilizada a edição 2025 da malha municipal do IBGE, conforme informado pelo pesquisador. Os arquivos locais são `municipios_aj.shp`, `.shx`, `.dbf` e `.prj`. A inspeção confirmou 14 polígonos válidos, um para cada município do estudo, sem geometrias vazias nem códigos municipais duplicados. O arquivo local declara o sistema de referência WGS 84 (`EPSG:4326`). A [seção 4.2 do TCC](TCC%202%20Wiliam%20Final.pdf) (p. 5) explica a escolha dos centroides. O script [`calculate_centroids.py`](scripts/calculate_centroids.py) valida a malha e calcula as coordenadas.

O cálculo não foi realizado diretamente em graus. Os polígonos foram transformados para SIRGAS 2000 / UTM zona 22S (`EPSG:31982`), sistema projetado em metros aplicável à longitude da região. Depois do cálculo geométrico, os centroides foram convertidos novamente para `EPSG:4326`, formato utilizado nas consultas à NASA POWER. Os 14 centroides ficaram dentro dos respectivos polígonos. A maior diferença entre a área calculada nessa projeção e o campo `AREA_KM2` da malha foi de 0,110%.

A distância geodésica entre o ponto manual e o centroide variou de 0,40 a 11,97 km, com média de 5,42 km. As coordenadas resultantes foram gravadas com o código IBGE, nome do município, sistemas de referência, áreas e validação de pertencimento.

Para que a comparação alterasse somente a coordenada, os pontos manuais e os centroides foram consultados novamente na mesma execução da API diária da NASA POWER, em 07/09/2026. As duas coletas utilizaram a comunidade `AG`, os mesmos seis parâmetros e o período de 01/05/2000 a 30/04/2024. Os arquivos climáticos anteriores foram preservados.

Cada conjunto contém 14 arquivos, com 8.766 dias por município e 122.724 registros no total. Não foram encontrados dias ausentes ou duplicados, campos vazios ou valores de preenchimento menores ou iguais a −900. A nova coleta dos pontos manuais foi exatamente igual à coleta manual anterior no período usado pelo estudo, o que permite atribuir as diferenças seguintes à mudança das coordenadas.

A alteração para centroides modificou alguma série em somente dois municípios: Boa Vista do Incra e Quinze de Novembro. Em ambos mudaram temperatura média, máxima e mínima, precipitação e umidade relativa. A radiação solar permaneceu idêntica nos 14 municípios. Os grupos de séries compartilhadas também mudaram de composição, mas continuaram existindo, pois a troca da coordenada não altera a resolução espacial do produto NASA POWER.

**Scripts:** `scripts/calculate_centroids.py`, `scripts/download_nasa.py` e `scripts/validate_spatial_downloads.py`.

**Arquivos:** `data/processed/coordenadas_centroides.csv`, diretórios `data/raw/nasa_comparacao/pontos_manuais/` e `data/raw/nasa_comparacao/centroides/`, além das tabelas e do relatório em `reports/spatial/`.

**Estado:** centroides calculados e coletas espaciais concluídas e verificadas. A comparação de RMSE e R² foi executada posteriormente, conforme a Seção 7.3.

## 4. Associação temporal e cenários

O rendimento do ano `Y` será associado à janela de 01/05/`Y-1` a 30/04/`Y`. Por exemplo, o rendimento de 2024 será associado ao intervalo de 01/05/2023 a 30/04/2024.

Serão comparados três cenários, definidos pela última data de informação climática utilizada:

| Cenário | Início da janela inicial | Data de corte |
|---|---|---|
| Antecipado 1 | 01/05/`Y-1` | 31/01/`Y` |
| Antecipado 2 | 01/05/`Y-1` | Último dia de fevereiro de `Y` |
| Final da safra | 01/05/`Y-1` | 30/04/`Y` |

Os cenários permitem investigar o desempenho com quantidades crescentes de informação climática. São cortes de calendário definidos para o estudo; não representam observações das datas de semeadura, dos estádios fenológicos ou da colheita de cada lavoura. O cenário final utiliza a janela completa estabelecida pelo projeto e será apresentado como estimativa ao final dessa janela.

### 4.1 Construção dos datasets básicos

Para cada município e ano de rendimento, os dados diários foram agrupados por mês. A agregação adotada foi:

- soma dos valores diários para a precipitação;
- média dos valores diários para temperaturas média, máxima e mínima, umidade relativa e radiação solar.

Os resultados foram arredondados para duas casas decimais na precipitação e quatro casas nas médias. A ordem maio–abril foi preservada nas colunas. Cada dataset contém as identificações `ano` e `municipio`, os atributos climáticos mensais e a variável-alvo `rendimento_medio_kg_ha`.

As áreas plantada e colhida e a quantidade produzida foram validadas, mas não incorporadas como atributos. Como o rendimento médio é calculado a partir da quantidade produzida e da área colhida, esses campos forneceriam componentes diretos da variável-alvo.

O script verifica cabeçalhos, tipos numéricos, valores ausentes da NASA representados por números menores ou iguais a −900, datas duplicadas ou não consecutivas, cobertura completa de cada mês, limites da umidade, valores negativos de precipitação ou radiação e coerência entre as três temperaturas. Também verifica a composição completa do painel município–ano do IBGE.

| Dataset | Meses climáticos | Atributos climáticos | Linhas |
|---|---:|---:|---:|
| `dataset_ate_janeiro.csv` | 9 | 54 | 336 |
| `dataset_ate_fevereiro.csv` | 10 | 60 | 336 |
| `dataset_safra_completa.csv` | 12 | 72 | 336 |

**Script:** `scripts/preprocess_dataset.py`.

**Arquivos:** `data/processed/dataset_ate_janeiro.csv`, `data/processed/dataset_ate_fevereiro.csv` e `data/processed/dataset_safra_completa.csv`.

**Verificação da execução (06/09/2026):** os três arquivos apresentaram 336 chaves município–ano únicas, nenhum campo vazio e nenhuma divergência em relação aos rendimentos do arquivo original. Como conferência independente da agregação, a precipitação de maio de 2000 para Boa Vista do Cadeado foi recalculada diretamente nos 31 registros diários; o total de 105,60 mm coincidiu com o dataset da safra 2001.

**Estado:** integração básica implementada e verificada.

### 4.2 Análise exploratória dos datasets básicos

A análise exploratória foi realizada sobre as 336 observações município–safra. Como os três cenários possuem as mesmas chaves e a mesma variável-alvo, as estatísticas do rendimento foram calculadas uma única vez. No período de 2001 a 2024, o rendimento médio geral foi de 2.704,99 kg/ha, com mediana de 2.706,50 kg/ha, mínimo de 540 kg/ha e máximo de 4.500 kg/ha. A menor média anual ocorreu em 2005, com 812,57 kg/ha, e a maior em 2021, com 4.023,14 kg/ha.

#### 4.2.1 Intervalo interquartil e triagem de valores extremos

O intervalo interquartil, representado por IQR, mede a dispersão dos 50% centrais de uma distribuição. Ele é calculado pela diferença entre o terceiro quartil (`Q3`), abaixo do qual se encontram aproximadamente 75% das observações, e o primeiro quartil (`Q1`), abaixo do qual se encontram aproximadamente 25%:

$$
IQR = Q3 - Q1
$$

Para fazer uma triagem descritiva de possíveis valores extremos, foram utilizadas as cercas propostas por Tukey:

$$
\text{limite inferior} = Q1 - 1{,}5 \times IQR
$$

$$
\text{limite superior} = Q3 + 1{,}5 \times IQR
$$

No conjunto estudado, `Q1 = 2.100 kg/ha` e `Q3 = 3.480 kg/ha`; portanto, `IQR = 1.380 kg/ha`. Os limites resultantes foram 30 e 5.550 kg/ha. Como os rendimentos observados variaram de 540 a 4.500 kg/ha, nenhuma observação foi sinalizada.

As cercas do IQR constituem um procedimento de triagem, e não uma prova de que uma observação contém erro. Nenhuma linha seria removida sem a verificação da fonte e do contexto agrícola, pois condições climáticas severas podem produzir rendimentos extremos legítimos.

#### 4.2.2 Correlação de Pearson

O coeficiente de correlação de Pearson, representado por `r`, mede a direção e a intensidade da associação linear entre duas variáveis quantitativas. Para pares de valores climáticos `x` e rendimentos `y`, o coeficiente é calculado por:

$$
r = \frac{\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar{x})^2}\sqrt{\sum_{i=1}^{n}(y_i-\bar{y})^2}}
$$

O coeficiente varia entre −1 e 1. Valores positivos indicam que as duas variáveis tendem a aumentar conjuntamente; valores negativos indicam que uma tende a diminuir quando a outra aumenta. Quanto mais próximo o valor estiver de −1 ou 1, mais intensa é a associação linear. Um valor próximo de zero indica pouca associação linear, mas não descarta a existência de uma relação não linear.

Foram calculadas correlações de Pearson entre cada atributo climático mensal e o rendimento. A maior correlação absoluta do cenário até janeiro foi observada para a umidade relativa média de janeiro (`r = 0,6438`). Nos cenários até fevereiro e safra completa, foi a umidade relativa média de fevereiro (`r = 0,6805`). Nesse último caso, o sinal positivo indica que maiores valores de umidade relativa em fevereiro tenderam a ocorrer com maiores rendimentos no conjunto analisado.

Esses coeficientes descrevem associações no período completo. Eles não demonstram causalidade, não controlam simultaneamente os demais atributos e podem ser influenciados por valores extremos, tendências temporais e relações entre as próprias variáveis climáticas. Também não medem a capacidade de prever safras futuras, que será avaliada separadamente pelo backtesting temporal.

O coeficiente de Pearson não deve ser confundido com o R² utilizado para avaliar os modelos. O primeiro mede a associação linear entre duas variáveis; o segundo compara as previsões do modelo com a variabilidade dos valores observados. Embora `r²` coincida com o R² em uma regressão linear simples com intercepto avaliada nos mesmos dados de ajuste, essa equivalência não se aplica de forma geral aos modelos multivariados nem às previsões fora da amostra deste estudo.

Como diagnóstico de redundância, o limiar operacional `|r| ≥ 0,95` sinalizou 15 pares de atributos ao considerar separadamente os três cenários. O limiar não determina a retirada automática de variáveis. A comparação exata dos dados diários usados no estudo, de 01/05/2000 a 30/04/2024, identificou quatro grupos que compartilham séries climáticas completas:

- Colorado, Lagoa dos Três Cantos, Não-Me-Toque, Selbach e Tapera;
- Ibirubá, Quinze de Novembro, Saldanha Marinho e Santa Bárbara do Sul;
- Boa Vista do Cadeado e Cruz Alta;
- Boa Vista do Incra e Fortaleza dos Valos.

O resultado é compatível com consultas de diferentes coordenadas retornando a mesma célula espacial do produto e será considerado na comparação entre pontos manuais e centroides calculados. A configuração inicial não foi alterada nesta etapa.

As estatísticas e correlações do período completo têm finalidade descritiva. Elas não serão usadas para selecionar atributos. Qualquer imputação, padronização, seleção ou ajuste de hiperparâmetros empregado nos modelos deverá ser aprendido somente com os dados de treinamento de cada fold temporal.

**Script:** `scripts/explore_dataset.py`.

**Arquivos:** `reports/eda/relatorio_eda.md`, tabelas CSV em `reports/eda/` e figuras em `reports/eda/figures/`.

**Ambiente:** dependências registradas em `requirements.txt` e instaladas no ambiente virtual `.venv`.

**Verificação da execução (06/09/2026):** o script validou a igualdade das chaves e dos rendimentos entre os três cenários, a ausência de campos vazios e valores não finitos, o painel completo de 14 municípios por 24 anos e a cobertura de 8.766 dias em cada série climática comparada. Foram geradas seis figuras, sete tabelas e um relatório reproduzível.

**Estado:** análise exploratória implementada e verificada; nenhum registro foi excluído.

## 5. Sequência de comparações

A configuração inicial será composta pelos pontos manuais, pelas janelas iniciadas em maio e pelo conjunto básico de atributos climáticos mensais descrito na Seção 4.1.

| Comparação planejada | Fator investigado | Pergunta experimental |
|---|---|---|
| Pontos manuais × centroides calculados | Representação espacial dos municípios | A mudança do ponto de consulta altera as séries climáticas e o desempenho? |
| Início em maio × início em outubro | Extensão da janela climática | Os meses de maio a setembro acrescentam informação útil? |
| Atributos básicos × básicos acrescidos de indicadores do livro | Representação das condições climáticas | Os indicadores derivados melhoram o desempenho em relação ao conjunto básico? |

As comparações serão realizadas nos três cenários. Alterar o início da janela para outubro preservará o ano de referência do rendimento e a data de corte de cada cenário.

Em cada comparação, será alterado o fator investigado, mantendo os demais componentes equivalentes: observações avaliadas, algoritmos, procedimento de ajuste, partições dos dados, métricas e, quando aplicável, sementes aleatórias. Se uma etapa adotar uma nova configuração de referência, essa decisão será registrada antes da comparação seguinte.

Os indicadores ecofisiológicos terão suas fórmulas, unidades, janelas e eventuais limiares documentados individualmente. Será distinguido o fundamento apresentado no livro da definição operacional escolhida para o estudo.

**Estado:** as comparações espaciais, das janelas e dos atributos ecofisiológicos foram concluídas. Os centroides foram adotados como referência espacial por fornecerem coordenadas reproduzíveis, e a janela iniciada em outubro foi adotada devido aos resultados da Seção 7.4. Os atributos ecofisiológicos foram definidos e construídos na Seção 7.5 e avaliados na Seção 7.6.

## 6. Métricas comuns de avaliação

Serão utilizadas as métricas previstas na proposta do TCC 1:

| Métrica | Finalidade | Sentido de melhora |
|---|---|---|
| RMSE — raiz do erro quadrático médio | Quantificar o erro das estimativas em kg/ha, com maior peso para erros grandes | Menor |
| R² — coeficiente de determinação | Avaliar as previsões em relação à variabilidade dos rendimentos observados | Maior |

**Todas as comparações utilizarão RMSE e R²**, com as mesmas definições e a mesma forma de agregação. Qualquer inclusão posterior de métrica deverá ser aplicada também às demais comparações, para preservar a comparabilidade.

As métricas principais serão calculadas sobre o conjunto único das 168 previsões fora da amostra, sem calcular a média das métricas anuais. O RMSE será expresso em kg/ha. O R² poderá assumir valores negativos quando as previsões forem piores que a referência constante representada pela média dos valores observados.

## 7. Protocolo de validação temporal

A avaliação adotará backtesting temporal com janela expansiva:

- o primeiro fold usará 2001–2012 para treinamento e 2013 para teste;
- a safra testada será incorporada ao treinamento do fold seguinte;
- o último fold usará 2001–2023 para treinamento e 2024 para teste;
- todos os 14 municípios de um ano permanecerão juntos no conjunto de teste;
- não haverá embaralhamento das observações entre anos.

O protocolo produz 12 folds anuais e 168 previsões fora da amostra por configuração. Ele representa o objetivo de usar safras passadas para estimar uma safra futura nos mesmos municípios.

Transformações, seleção de atributos e ajuste de hiperparâmetros deverão utilizar somente o treinamento de cada fold. O procedimento interno de escolha dos hiperparâmetros será definido antes da implementação dos modelos que o exigirem.

Antes dos modelos climáticos, foram definidos quatro baselines:

- média histórica regional calculada com todas as observações do treinamento;
- média histórica de cada município calculada somente com os anos anteriores disponíveis no treinamento;
- tendência linear regional, com um intercepto e uma inclinação temporal comuns a todas as observações;
- tendência linear com efeito municipal, composta por uma inclinação temporal comum e um intercepto específico para cada município.

Todos os parâmetros são recalculados em cada fold usando somente os anos anteriores à safra prevista. A tendência com efeito municipal permite representar diferenças persistentes entre os municípios sem estimar 14 tendências independentes a partir de poucas safras. Como nenhum baseline utiliza clima, os resultados são iguais nos três cenários, mas são preservados em cada cenário para manter o formato das comparações.

### 7.1 Resultados dos baselines

| Baseline | RMSE (kg/ha) | R² |
|---|---:|---:|
| Média histórica municipal | 1.130,50 | −0,3149 |
| Tendência linear com efeito municipal | 1.133,75 | −0,3224 |
| Média histórica regional | 1.149,70 | −0,3599 |
| Tendência linear regional | 1.152,90 | −0,3675 |

A média municipal permaneceu com o menor erro. A tendência com efeito municipal aumentou o RMSE em 3,25 kg/ha em relação à média municipal, enquanto a tendência regional aumentou o RMSE em 3,20 kg/ha em relação à média regional. Portanto, a inclusão de uma extrapolação temporal linear simples não melhorou as previsões de 2013–2024. Isso não demonstra ausência de evolução tecnológica ou temporal da produtividade; mostra somente que uma reta ajustada aos anos anteriores não representou melhor as fortes oscilações das safras avaliadas.

Os valores negativos de R² indicam que os quatro baselines foram piores, no conjunto das previsões de 2013–2024, que uma referência constante calculada a partir da média dos valores observados nesse período. Esses resultados constituem referências para os modelos seguintes e ainda não demonstram capacidade dos atributos climáticos.

**Script:** `scripts/evaluate_baselines.py`.

**Arquivos:** `reports/modeling/validation_folds.csv`, `baseline_predictions.csv`, `baseline_metrics.csv`, `baseline_metrics_by_year.csv` e `relatorio_baselines.md`.

**Verificação da execução (07/09/2026):** foram produzidos 12 folds, 168 previsões por combinação cenário–baseline e 2.016 previsões no total. Todas as chaves cenário–modelo–ano–município são únicas, e o fim do treinamento é anterior ao ano previsto em todos os registros. As previsões das duas tendências no primeiro fold também foram conferidas por uma solução independente de mínimos quadrados.

**Estado:** protocolo e baselines implementados e verificados.

### 7.2 Avaliação inicial dos modelos climáticos

A primeira modelagem supervisionada utilizou a configuração inicial do estudo: coordenadas manuais, janelas climáticas iniciadas em maio e atributos mensais básicos. Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient Boosting nos três cenários temporais.

Para separar o efeito do clima do contexto temporal e espacial, cada algoritmo foi avaliado com três composições de entrada:

- somente os atributos climáticos mensais;
- somente o ano e o município;
- atributos climáticos, ano e município.

O ano foi tratado como atributo numérico, enquanto o município foi codificado por one-hot encoding, com uma categoria de referência e 13 colunas indicadoras. A inclusão do município é compatível com o objetivo de prever novas safras para os mesmos 14 municípios; essa representação não permite afirmar que o modelo generaliza para municípios inéditos.

Os atributos numéricos foram padronizados pelo `StandardScaler`. A padronização e a codificação municipal foram incluídas no pipeline e ajustadas novamente em cada treinamento, sem utilizar informações do ano externo avaliado.

#### 7.2.1 Seleção interna de hiperparâmetros

Dentro de cada fold externo, os quatro últimos anos disponíveis no treinamento foram usados como validações anuais internas expansivas. Por exemplo, para prever 2013, os anos internos de validação foram 2009, 2010, 2011 e 2012, sempre treinando apenas com os anos anteriores ao ano interno avaliado. Cada validação contém os 14 municípios.

Os hiperparâmetros foram escolhidos pela menor média do erro quadrático nas quatro validações. Como elas têm o mesmo tamanho, esse critério equivale a minimizar o RMSE conjunto das 56 previsões internas. Depois da escolha, a melhor configuração foi reajustada com todo o treinamento externo e aplicada à safra externa.

As grades foram definidas antes da execução:

| Modelo | Valores avaliados |
|---|---|
| Ridge | `alpha`: 0,1; 1; 10; 100; 1.000 |
| SVR-RBF | `C`: 100; 1.000; 10.000; `epsilon`: 50; 200 |
| Random Forest | 200 árvores; `max_features=sqrt`; profundidade: sem limite, 5 ou 10; mínimo por folha: 2 ou 5 |
| Gradient Boosting | profundidade 2; mínimo por folha 5; estimadores: 100, 200 ou 300; taxa de aprendizado: 0,03 ou 0,1 |

Random Forest e Gradient Boosting usaram a semente 42. Esta etapa fornece uma comparação inicial reproduzível com uma única semente; a estabilidade dos modelos estocásticos será examinada em uma etapa específica.

#### 7.2.2 Resultados

| Cenário | Melhor composição | Modelo | RMSE (kg/ha) | R² | Redução do RMSE ante a média municipal |
|---|---|---|---:|---:|---:|
| Até janeiro | Somente clima | Ridge | 975,05 | 0,0219 | 155,45 |
| Até fevereiro | Clima, ano e município | Ridge | **895,40** | **0,1752** | **235,09** |
| Safra completa | Clima, ano e município | SVR-RBF | 979,98 | 0,0120 | 150,51 |

Os melhores modelos dos três cenários superaram a média histórica municipal, cujo RMSE foi 1.130,50 kg/ha. O melhor resultado geral foi obtido pelo Ridge até fevereiro, com redução de 20,80% no RMSE. Entre as configurações sem clima, o melhor resultado foi o Ridge com ano e município, com RMSE de 1.128,27 kg/ha, apenas 2,22 kg/ha abaixo da média municipal.

Ao comparar diretamente `ano + município` com `clima + ano + município` no mesmo algoritmo, a inclusão do clima reduziu o RMSE em 11 das 12 combinações cenário–modelo. A exceção foi o Ridge na safra completa, cujo RMSE aumentou 28,07 kg/ha. Portanto, os atributos climáticos acrescentaram informação preditiva na maior parte desta avaliação inicial, embora o ganho dependa do algoritmo e da janela.

O cenário até fevereiro apresentou o menor erro entre as melhores combinações. A inclusão de março e abril não melhorou o melhor resultado nesta rodada. Essa observação ainda não define o modelo final: MLP, LSTM, estabilidade por sementes e as comparações espaciais, temporais e ecofisiológicas permanecem pendentes.

**Script:** `scripts/evaluate_climate_models.py`.

**Arquivos:** `reports/modeling/climate_model_predictions.csv`, `climate_model_tuning.csv`, `climate_model_metrics.csv`, `climate_model_metrics_by_year.csv`, `climate_contribution.csv`, `relatorio_modelos_climaticos.md` e três figuras em `reports/modeling/figures/`.

**Verificação da execução (07/09/2026):** foram validadas 6.048 previsões externas únicas, 432 buscas de hiperparâmetros e 36 resultados agregados. Cada combinação produziu 168 previsões. O fim do treinamento precede o ano previsto em todos os registros, os quatro anos de validação interna precedem o teste externo e as previsões da configuração sem clima são idênticas entre os três cenários. Os RMSEs também foram recalculados diretamente a partir das previsões.

**Estado:** avaliação inicial implementada e verificada; nenhum modelo final foi selecionado.

### 7.3 Comparação dos modelos com pontos manuais e centroides

Os dados das duas coletas espaciais foram agregados separadamente com o mesmo procedimento mensal. Os três datasets produzidos para a nova coleta dos pontos manuais ficaram exatamente iguais aos datasets iniciais. Nos datasets dos centroides, somente as 48 observações de Boa Vista do Incra e Quinze de Novembro apresentaram alteração climática; as chaves município–ano e os rendimentos permaneceram iguais.

Toda a avaliação da Seção 7.2 foi reexecutada para as duas fontes. Foram preservados os quatro modelos, as três composições de entrada, as grades de hiperparâmetros, os 12 folds externos, as quatro validações internas, a semente 42 e as definições de RMSE e R². Cada fonte produziu 6.048 previsões, 432 registros de seleção de hiperparâmetros e 36 resultados agregados. A execução da nova coleta manual reproduziu exatamente as previsões, os ajustes e as métricas da avaliação inicial.

| Cenário | Melhor resultado manual | RMSE | R² | Melhor resultado com centroides | RMSE | R² | ΔRMSE |
|---|---|---:|---:|---|---:|---:|---:|
| Até janeiro | Ridge — somente clima | 975,05 | 0,0219 | Ridge — somente clima | 947,47 | 0,0764 | −27,58 |
| Até fevereiro | Ridge — clima, ano e município | 895,40 | 0,1752 | Ridge — clima, ano e município | **892,18** | **0,1811** | −3,22 |
| Safra completa | SVR-RBF — clima, ano e município | 979,98 | 0,0120 | Ridge — clima, ano e município | 910,13 | 0,1478 | −69,85 |

O ΔRMSE da tabela compara o menor erro encontrado em cada fonte e cenário; na safra completa, os modelos vencedores são diferentes. Considerando as 24 comparações pareadas que utilizam clima, mantendo cenário, composição e algoritmo, os centroides reduziram o RMSE em 9 e aumentaram em 15. As 12 combinações de ano e município, que não usam clima, produziram previsões exatamente iguais. Portanto, não houve ganho preditivo consistente entre os modelos.

O melhor resultado geral permaneceu no cenário até fevereiro com Ridge, clima, ano e município. O RMSE passou de 895,40 para 892,18 kg/ha, redução de 3,22 kg/ha ou 0,36%, e o R² passou de 0,1752 para 0,1811. Em relação à média histórica municipal, o resultado com centroides reduziu o RMSE em 238,32 kg/ha ou 21,08%.

Uma análise posterior de sensibilidade mostrou influência relevante de 2024. Para o melhor resultado geral, o recorte 2013–2023 apresentou RMSE de 898,18 kg/ha com pontos manuais e 909,37 kg/ha com centroides; em 2024, os valores foram 864,20 e 674,78 kg/ha. A pequena melhora agregada depende, portanto, do resultado favorável do último ano.

A maior melhora pareada ocorreu no Ridge com clima, ano e município na safra completa: 246,21 kg/ha. No fold de 2024, a validação interna trocou `alpha = 0,1` por `alpha = 1.000`, e o RMSE anual passou de 2.658,62 para 812,06 kg/ha. Quando apenas 2013–2023 são examinados como diagnóstico, os centroides ficam piores nessa combinação: 918,53 contra 903,39 kg/ha. A retirada de 2024 não substitui o resultado principal; ela evidencia que a escolha da regularização pode amplificar pequenas alterações nos atributos.

Os centroides serão usados como referência nas próximas comparações porque sua obtenção é objetiva e reproduzível a partir da malha, e não porque tenham melhorado a maioria dos modelos. Os pontos manuais e todos os resultados desta comparação foram preservados para documentar a evolução metodológica.

**Scripts:** `scripts/preprocess_dataset.py`, `scripts/evaluate_baselines.py`, `scripts/evaluate_climate_models.py` e `scripts/compare_spatial_models.py`.

**Arquivos:** datasets em `data/processed/comparacao_espacial/`, avaliações individuais e arquivos `comparacao_metricas.csv`, `comparacao_metricas_por_ano.csv`, `comparacao_previsoes.csv`, figura e relatório em `reports/modeling/comparacao_espacial/`.

**Estado:** comparação implementada e verificada; centroides adotados como referência espacial para os experimentos seguintes. Nenhum modelo final foi selecionado.

### 7.4 Comparação das janelas iniciadas em maio e outubro

Com os centroides fixados como representação espacial, foi avaliado o efeito de retirar os meses de maio a setembro das entradas climáticas. A configuração de maio contém 54 atributos até janeiro, 60 até fevereiro e 72 até abril. A configuração de outubro contém, respectivamente, 24, 30 e 42 atributos. Em ambas, cada mês é representado pelas mesmas seis variáveis e as 336 chaves município–safra e seus rendimentos permanecem iguais.

Os cortes finais dos três cenários foram preservados: janeiro, fevereiro e abril do ano `Y`. Portanto, as comparações são maio–janeiro contra outubro–janeiro, maio–fevereiro contra outubro–fevereiro e maio–abril contra outubro–abril. O identificador `safra completa` continua indicando o corte final em abril; na alternativa iniciada em outubro, a entrada desse cenário cobre outubro–abril.

Toda a avaliação da Seção 7.2 foi repetida. Foram mantidos os algoritmos, as composições de entrada, as grades, os folds externos e internos, a semente e as métricas. Assim, o início da janela foi o fator experimental alterado.

| Cenário | Melhor resultado iniciado em maio | RMSE | R² | Melhor resultado iniciado em outubro | RMSE | R² | ΔRMSE entre os mínimos |
|---|---|---:|---:|---|---:|---:|---:|
| Até janeiro | Ridge — somente clima | 947,47 | 0,0764 | Ridge — clima, ano e município | 773,91 | 0,3838 | −173,56 |
| Até fevereiro | Ridge — clima, ano e município | 892,18 | 0,1811 | Ridge — clima, ano e município | **753,81** | **0,4154** | −138,36 |
| Safra completa | Ridge — clima, ano e município | 910,13 | 0,1478 | Ridge — clima, ano e município | 799,93 | 0,3417 | −110,21 |

O ΔRMSE da tabela compara o menor erro de cada janela. Na comparação pareada, que mantém cenário, composição e algoritmo, outubro reduziu o RMSE em 23 das 24 combinações que utilizam clima. A única piora ocorreu no Ridge somente com clima e corte em abril: o RMSE passou de 914,61 para 978,75 kg/ha. As 12 combinações de ano e município produziram previsões exatamente iguais, como esperado, pois não usam atributos climáticos.

O melhor resultado geral foi o Ridge com clima, ano e município até fevereiro. A retirada de maio a setembro reduziu o RMSE de 892,18 para 753,81 kg/ha, uma diferença de 138,36 kg/ha ou 15,51%, e elevou o R² de 0,1811 para 0,4154. Em relação à média histórica municipal, o novo resultado reduziu o RMSE em 376,68 kg/ha ou 33,32%.

A sensibilidade temporal foi examinada sem substituir a avaliação principal de 2013–2024. Para a mesma combinação vencedora, no recorte 2013–2023 o RMSE caiu de 909,37 para 777,85 kg/ha, redução de 131,52 kg/ha. Em 2024, caiu de 674,78 para 404,12 kg/ha. A janela de outubro melhorou o RMSE anual em 8 dos 12 anos e piorou em 4. O ganho agregado, portanto, permanece sem 2024, embora não ocorra em todas as safras.

Os resultados indicam que maio a setembro não acrescentaram informação útil aos modelos básicos nesta avaliação e, em geral, aumentaram o erro. Isso pode decorrer da menor proximidade desses meses com o desenvolvimento da cultura e da redução da quantidade de atributos, mas o experimento não isola esses mecanismos. A janela de outubro será adotada como referência para criar e comparar os indicadores ecofisiológicos. Essa decisão ainda não seleciona o modelo final.

**Scripts:** `scripts/preprocess_dataset.py`, `scripts/evaluate_climate_models.py` e `scripts/compare_temporal_windows.py`.

**Arquivos:** datasets em `data/processed/comparacao_janelas/centroides/outubro/`; avaliação de outubro e arquivos `comparacao_metricas_maio_outubro.csv`, `comparacao_metricas_por_ano_maio_outubro.csv`, `comparacao_previsoes_maio_outubro.csv`, `comparacao_ajustes_maio_outubro.csv`, figura e relatório em `reports/modeling/comparacao_janelas/`.

**Verificação da execução (07/09/2026):** a avaliação de outubro produziu 6.048 previsões externas, 432 registros de ajuste e 36 métricas agregadas. O comparador alinhou também 432 métricas anuais. Os atributos climáticos de outubro–abril coincidem exatamente com as colunas correspondentes nos datasets de maio–abril, e as previsões das composições sem clima são idênticas entre as janelas.

**Estado:** comparação concluída; a janela iniciada em outubro foi adotada como referência temporal para a próxima etapa. Nenhum modelo final foi selecionado.

### 7.5 Definição e construção dos atributos ecofisiológicos

Os atributos ecofisiológicos foram derivados exclusivamente das seis séries diárias já coletadas para os centroides municipais na NASA POWER. Eles foram acrescentados aos datasets básicos iniciados em outubro, sem utilizar rendimento, área ou quantidade produzida em seu cálculo. Fotoperíodo, limites fotoperiódicos e juvenilidade foram excluídos por decisão do pesquisador, pois o estudo não possui datas de semeadura, estádios fenológicos, cultivar ou grupo de maturidade relativa.

#### 7.5.1 Atributos diretos e proxies

Um atributo direto é uma transformação de uma variável efetivamente observada na fonte climática. Dias chuvosos, intensidade da precipitação, temperatura extrema e radiação acumulada são exemplos. A transformação pode resumir vários dias, mas continua medindo a própria variável climática.

Um proxy também é calculado por uma fórmula explícita, porém representa apenas uma parte do fenômeno de interesse. A maior sequência de dias secos, por exemplo, mede uma estiagem meteorológica e foi usada como proxy de deficiência hídrica. A deficiência experimentada pela planta também depende da evapotranspiração, do armazenamento de água no solo e do sistema radicular, que não estão disponíveis. Da mesma forma, chuva intensa ou persistente foi usada como proxy de excesso hídrico, sem afirmar que houve saturação do solo, pois não há dados de infiltração, relevo ou drenagem.

#### 7.5.2 Definição dos períodos de calendário

Sem observações fenológicas históricas, não é possível localizar diretamente emergência, florescimento, enchimento de grãos ou maturidade em cada município–safra. Foram então definidos dois períodos fixos e identificados expressamente como aproximações de calendário:

- outubro–novembro aproxima o estabelecimento e o desenvolvimento vegetativo, pois começa na janela temporal adotada e antecede o período crítico seguinte;
- dezembro–janeiro aproxima o período de maior demanda hídrica e o desenvolvimento reprodutivo. O livro identifica dezembro e janeiro como os meses mais críticos para a soja no Rio Grande do Sul e situa a maior demanda de água entre florescimento e enchimento de grãos.

Essas aproximações não significam que todas as lavouras estavam no mesmo estádio. Diferenças de data de semeadura, cultivar, duração do ciclo e manejo permanecem sem representação. Nos nomes dos atributos, `janela` indica toda a informação disponível desde 1º de outubro até o corte do cenário: 31 de janeiro, último dia de fevereiro ou 30 de abril.

#### 7.5.3 Grupos e fórmulas

| Grupo | Novos atributos | Conteúdo principal | Natureza |
|---|---:|---|---|
| Precipitação | 4 | Dias chuvosos e SDII na janela e em dezembro–janeiro | Direta |
| Deficiência hídrica | 2 | CDD na janela e em dezembro–janeiro | Proxy meteorológico |
| Excesso hídrico | 8 | CWD, RX1day, RX5day e R20mm nos dois períodos | Proxy pluviométrico |
| Temperatura | 6 | Graus-dia, afastamento de 25 °C, calor extremo, amplitude e extremos absolutos | Direta, com períodos aproximados |
| Radiação solar | 2 | Radiação acumulada na janela e em dezembro–janeiro | Direta, com período aproximado |
| Coeficiente fototérmico | 2 | Relação entre radiação e temperatura nos dois períodos fixos | Proxy de calendário |

Os índices de precipitação seguem estas definições: dia chuvoso quando `PRECTOTCORR ≥ 1 mm`; CDD como a maior sequência com precipitação abaixo de 1 mm; CWD como a maior sequência com pelo menos 1 mm; SDII como a chuva total dos dias chuvosos dividida pela quantidade desses dias; RX1day como a maior chuva diária; RX5day como a maior soma móvel de cinco dias; e R20mm como a contagem de dias com pelo menos 20 mm. Os limiares e as fórmulas foram adotados das definições do ETCCDI/Climdex, enquanto o livro fundamenta sua relação com quantidade e distribuição da chuva.

O atributo de graus-dia em outubro–novembro foi calculado por `Σ max(T2M − 7,6 °C; 0)`. Em dezembro–janeiro, foram calculados o afastamento médio absoluto de 25 °C e a quantidade de dias com `T2M_MAX > 40 °C`. As temperaturas de 7,6 °C, 25 °C e 40 °C foram extraídas das temperaturas cardinais apresentadas no Capítulo 2.

A consulta de conferência à API diária, com comunidade `AG`, informou `ALLSKY_SFC_SW_DWN` em MJ/m²/dia. A radiação acumulada foi obtida pela soma direta dos valores diários. O coeficiente fototérmico foi calculado como:

`Q = média da radiação solar / (temperatura média do período − temperatura-base)`.

Foi usada temperatura-base de 7,6 °C em outubro–novembro e de 0 °C em dezembro–janeiro, conforme as bases vegetativa e reprodutiva apresentadas no livro. Como os estádios reais não são conhecidos, ambos os coeficientes são proxies de calendário.

O afastamento da temperatura ótima inicial de 31,5 °C chegou a ser considerado. Nos dados de outubro–novembro, `T2M` variou de 9,98 °C a 28,31 °C; nesse intervalo e no período fixo de 61 dias, o atributo apresentou relação linear exata com os graus-dia de base 7,6 °C. Ele foi retirado antes da modelagem para evitar duas colunas com a mesma informação.

#### 7.5.4 Datasets e verificações

Foram produzidos datasets com o conjunto básico acrescido de cada grupo separadamente e um conjunto `todos`, formado pela união exata dos seis grupos. Cada configuração possui três arquivos, correspondentes aos cortes em janeiro, fevereiro e abril. O grupo completo contém 24 atributos novos, totalizando 48, 54 e 66 atributos climáticos nos três cenários, respectivamente.

Os 21 datasets possuem 336 chaves município–safra únicas, sem valores ausentes ou não finitos. As colunas básicas e os rendimentos coincidem numericamente com os datasets de outubro. Os 13 atributos referentes aos períodos fixos outubro–novembro e dezembro–janeiro coincidem exatamente entre os três cenários. Todos os 24 atributos possuem variação no conjunto de dados. Como verificação independente, 16 atributos da observação de Boa Vista do Cadeado na safra 2001 foram recalculados diretamente a partir do CSV diário e coincidiram com o dataset até fevereiro.

Alguns atributos agregados, como graus-dia e radiação acumulada, podem ser reconstruídos a partir dos resumos mensais básicos e não acrescentam uma nova variável ambiental. Outros, como sequências secas, máximas móveis e dias acima de limiares, preservam aspectos da distribuição diária que haviam sido perdidos na agregação mensal. O efeito preditivo de cada grupo foi avaliado na Seção 7.6 com o mesmo protocolo temporal e as mesmas métricas.

**Script:** `scripts/build_ecophysiological_features.py`.

**Arquivos:** datasets em `data/processed/ecofisiologia/centroides/outubro/`; catálogo, resumo e relatório em `reports/ecofisiologia/`.

**Estado:** 24 atributos definidos, construídos e verificados em 8 set. 2026. Avaliação preditiva executada na Seção 7.6.

### 7.6 Comparação dos grupos de atributos ecofisiológicos

Cada um dos seis grupos da Seção 7.5 foi acrescentado separadamente ao conjunto mensal básico. Também foi avaliado o conjunto `todos`, formado pela união dos 24 atributos derivados. Em todas as avaliações foram mantidos os centroides municipais, o início em outubro, os três cortes finais, as 336 observações, os quatro algoritmos, as três composições de entrada, as grades de hiperparâmetros, os 12 folds externos, as quatro validações internas, a semente 42 e as definições de RMSE e R².

O conjunto mensal básico de outubro foi usado como referência em comparações pareadas. Para cada grupo, foram alinhados cenário, composição de entrada, algoritmo, ano e município. As 12 combinações que usam somente ano e município produziram previsões exatamente iguais e funcionaram como controle. As contagens de melhora e piora abaixo consideram as 24 combinações que usam clima em cada grupo.

| Grupo acrescentado | Melhor cenário | Melhor modelo e entrada | RMSE (kg/ha) | R² | ΔRMSE pareado (kg/ha) | Pares melhores | Pares piores |
|---|---|---|---:|---:|---:|---:|---:|
| Precipitação | Até fevereiro | Ridge — clima, ano e município | 799,01 | 0,3432 | +45,20 | 12 | 12 |
| Deficiência hídrica | Até fevereiro | Ridge — clima, ano e município | 774,88 | 0,3823 | +21,07 | 5 | 19 |
| Excesso hídrico | Até fevereiro | Ridge — clima, ano e município | 810,77 | 0,3237 | +56,95 | 3 | 21 |
| Temperatura | Até fevereiro | SVR-RBF — clima, ano e município | 868,56 | 0,2239 | +29,66 | 11 | 13 |
| Radiação solar | Até fevereiro | Ridge — clima, ano e município | **743,17** | **0,4318** | **−10,65** | **23** | **1** |
| Coeficiente fototérmico | Até fevereiro | Ridge — clima, ano e município | 751,16 | 0,4195 | −2,65 | 20 | 4 |
| Todos os grupos | Safra completa | Ridge — clima, ano e município | 843,71 | 0,2676 | +43,78 | 13 | 11 |

O ΔRMSE pareado mantém cenário, composição e modelo do melhor resultado de cada grupo; valores negativos indicam melhora. O melhor resultado geral foi obtido com os dois atributos de radiação solar no cenário até fevereiro. Em relação ao mesmo Ridge com clima, ano e município no conjunto básico, o RMSE caiu de 753,81 para 743,17 kg/ha, redução de 10,65 kg/ha ou 1,41%, e o R² aumentou de 0,4154 para 0,4318. O RMSE ficou 387,33 kg/ha ou 34,26% abaixo da média histórica municipal.

A radiação solar também reduziu o menor RMSE dos cenários até janeiro, de 773,91 para 772,40 kg/ha, e safra completa, de 799,93 para 788,96 kg/ha. Entre suas 24 comparações pareadas que usam clima, houve 23 melhoras e uma piora. O coeficiente fototérmico apresentou 20 melhoras pareadas, mas superou o menor RMSE básico apenas no cenário até fevereiro, por 2,65 kg/ha. Os demais grupos e o conjunto com todos os atributos não superaram o menor RMSE básico de seus cenários.

As duas somas de radiação derivam da mesma série diária usada para calcular as médias mensais básicas e podem ser reconstruídas, salvo o arredondamento, ponderando cada média pela quantidade de dias do mês. Portanto, elas reorganizam informação que já estava disponível. Como o melhor modelo foi o Ridge, acrescentar essas combinações lineares após a padronização muda a geometria dos atributos e o efeito da penalização L2. O ganho observado pode decorrer dessa nova representação e não significa que uma nova condição ambiental foi incorporada.

A inclusão simultânea dos 24 atributos não reuniu os ganhos observados nos grupos isolados. Seu melhor RMSE foi 843,71 kg/ha, 43,78 kg/ha acima do conjunto básico pareado. Isso mostra que acrescentar mais resumos e proxies pode aumentar a redundância e a dimensionalidade sem melhorar a generalização, sobretudo diante de apenas 336 observações. O experimento não permite atribuir causalidade agronômica à melhora da radiação: ele demonstra somente ganho preditivo nesta amostra e neste protocolo.

No diagnóstico temporal da combinação vencedora, o período 2013–2023 apresentou RMSE de 767,76 kg/ha com radiação e 777,85 kg/ha no conjunto básico. Em 2024, os valores foram 378,81 e 404,12 kg/ha. A radiação reduziu o RMSE anual em 8 dos 12 anos externos. Portanto, a melhora agregada não depende somente de 2024, embora não ocorra em todas as safras.

Os grupos foram definidos antes desta comparação a partir dos temas do Capítulo 2. Não foi criado posteriormente um subconjunto escolhendo atributos individuais conforme o desempenho nos anos externos, pois essa escolha usaria os testes para selecionar entradas e produziria uma estimativa otimista. Se uma seleção de atributos for examinada futuramente, ela deverá ocorrer somente na validação interna de cada fold externo.

**Scripts:** `scripts/evaluate_climate_models.py` e `scripts/compare_ecophysiological_features.py`.

**Arquivos:** avaliações individuais em `reports/modeling/ecofisiologia/<grupo>/`; arquivos `comparacao_metricas.csv`, `comparacao_metricas_por_ano.csv`, `comparacao_previsoes.csv`, `comparacao_ajustes.csv`, `resumo_grupos.csv`, figura e relatório comparativo em `reports/modeling/ecofisiologia/`.

**Verificação da execução (08/09/2026):** os sete conjuntos produziram 42.336 previsões externas, 3.024 registros de ajuste, 252 métricas agregadas e 3.024 métricas anuais. Os RMSEs foram recalculados diretamente das previsões. Todos os finais de treinamento precedem o ano previsto, valores observados e folds coincidem com a referência, e as previsões sem clima são idênticas nos sete grupos.

**Estado:** comparação concluída e verificada. Os atributos de radiação solar produziram o melhor resultado tabular até esta etapa; a seleção do modelo final permanece pendente.

## 8. Registro de cada experimento

Cada experimento deverá documentar:

1. Objetivo e hipótese investigada.
2. Configuração de referência e alteração avaliada.
3. Dados de entrada e procedimento executado.
4. Justificativa e fontes consultadas.
5. Verificações realizadas e arquivos produzidos.
6. RMSE e R² das configurações comparadas.
7. Interpretação, limitações e decisão resultante.

Serão registrados tanto os ganhos quanto as ausências de melhora e as pioras. A redação será organizada como um único estudo, mantendo a distinção entre procedimentos concluídos, experimentos planejados e resultados efetivamente obtidos.

## 9. Avaliação das redes neurais MLP e LSTM

A MLP foi usada como rede neural tabular e a LSTM como rede recorrente para preservar a ordem mensal. A unidade amostral permaneceu sendo o par município–safra, com um rendimento observado; cada dia ou mês não foi tratado como uma amostra independente.

### 9.1 Representação das entradas

As duas redes receberam a mesma informação do conjunto de radiação solar da Seção 7.6. Cada mês foi descrito pelas seis variáveis básicas: temperaturas média, máxima e mínima, precipitação total, umidade relativa média e radiação solar média. Os cenários formaram sequências de quatro passos até janeiro, cinco até fevereiro e sete até abril.

Na MLP, a sequência foi achatada, criando uma posição diferente para cada combinação variável–mês. Na LSTM, foi preservada uma matriz `meses × 6 variáveis`, e a representação produzida no último passo foi usada para estimar o rendimento. Os dois atributos de radiação acumulada foram concatenados à representação climática das duas redes.

Foram avaliadas duas composições: somente clima e clima, ano e município. Na segunda, o ano padronizado e 13 indicadores municipais foram concatenados à representação climática. O primeiro município em ordem alfabética foi mantido como categoria de referência, como nos modelos tabulares. Não foi criada uma LSTM sem sequência climática, pois essa configuração não teria passos temporais para a camada recorrente; a referência sem clima já havia sido avaliada nas etapas anteriores.

As seis variáveis mensais foram padronizadas por canal, calculando média e desvio somente no treinamento de cada fold. Os atributos estáticos e o ano foram padronizados por coluna. O rendimento também foi padronizado no treinamento para otimizar as redes e convertido novamente para kg/ha antes das métricas.

### 9.2 Arquiteturas, ajuste e sementes

A MLP utilizou ativações ReLU e saída linear. A validação interna comparou uma camada com 32 neurônios e duas camadas com 64 e 32 neurônios, cada alternativa com `weight_decay` de 0,0001 ou 0,01. A LSTM utilizou uma camada recorrente, saída linear e 16 ou 32 unidades ocultas, também combinadas com os dois valores de `weight_decay`.

Todas as redes foram treinadas em lote completo por 300 épocas, com função de perda MSE, otimizador Adam, taxa de aprendizado 0,01 e recorte da norma do gradiente em 1,0. Não foi usada parada antecipada, pois seria necessário reservar dentro de cada treinamento outro período para determinar a época de interrupção.

Foram mantidos os 12 folds externos e as quatro validações anuais internas expansivas. Em cada fold externo, os quatro candidatos de cada rede foram comparados usando a semente 42 e o RMSE conjunto das 56 previsões internas. O candidato escolhido foi reajustado com todo o treinamento externo usando cinco sementes definidas antes da execução: 7, 42, 2026, 27182 e 31415.

A semente 42 foi preservada como resultado principal para permitir uma comparação direta e reprodutível. A média e o desvio-padrão dos cinco RMSEs foram usados como diagnóstico de estabilidade. As previsões das sementes não foram promediadas; portanto, o resultado médio não representa um ensemble.

O processamento foi realizado em CPU com PyTorch 2.14.0+cpu. As bibliotecas `random`, NumPy e PyTorch receberam a mesma semente em cada treinamento, e o modo de algoritmos determinísticos do PyTorch foi habilitado.

### 9.3 Resultados

| Cenário | Rede | RMSE — semente 42 | R² — semente 42 | RMSE médio de 5 sementes | Desvio-padrão | RMSE Ridge pareado |
|---|---|---:|---:|---:|---:|---:|
| Até janeiro | MLP | **644,44** | **0,5727** | 656,99 | 67,62 | 772,40 |
| Até janeiro | LSTM | 806,95 | 0,3301 | 843,17 | 47,26 | 772,40 |
| Até fevereiro | MLP | 662,38 | 0,5486 | 712,61 | 43,88 | 743,17 |
| Até fevereiro | LSTM | 673,52 | 0,5333 | **650,56** | 52,41 | 743,17 |
| Safra completa | MLP | 727,51 | 0,4555 | 804,53 | 75,35 | 788,96 |
| Safra completa | LSTM | 721,29 | 0,4647 | 696,75 | 61,33 | 788,96 |

A tabela apresenta a composição com clima, ano e município, que produziu os principais resultados. As métricas da composição somente com clima estão preservadas no relatório e nos CSVs.

Na semente principal, o melhor resultado foi a MLP até janeiro: RMSE de 644,44 kg/ha e R² de 0,5727. O RMSE ficou 127,95 kg/ha ou 16,56% abaixo do Ridge pareado com os mesmos dados e 486,05 kg/ha ou 43,00% abaixo da média histórica municipal. Considerando as 12 comparações de arquitetura, cenário e composição, as redes da semente 42 superaram o Ridge em 10 e ficaram piores em duas.

O resultado muda quando a estabilidade é usada como critério. O menor RMSE médio foi da LSTM combinada até fevereiro, com 650,56 ± 52,41 kg/ha. A MLP combinada até janeiro ficou próxima, com 656,99 ± 67,62 kg/ha. Pelas médias das sementes, as redes superaram o Ridge em 9 das 12 comparações. Na semente 42, MLP e LSTM venceram três das seis comparações diretas cada; pelas médias, a LSTM venceu quatro e a MLP duas. Não há, portanto, uma arquitetura vencedora em todos os cenários e critérios.

No diagnóstico temporal da MLP vencedora com semente 42, o RMSE de 2013–2023 foi 665,37 kg/ha, contra 799,42 kg/ha do Ridge. Em 2024, os valores foram 337,42 e 359,79 kg/ha. A MLP reduziu o RMSE anual em 7 dos 12 anos. O ganho agregado não depende somente de 2024, embora varie entre anos.

As redes apresentaram variação relevante entre sementes, com desvios-padrão entre 28,21 e 79,72 kg/ha nas 12 configurações. A amostra contém somente 336 observações, e o primeiro fold treina com 168; por isso, sobreajuste e sensibilidade à inicialização permanecem limitações materiais. A MLP chegou a perdas de treinamento muito baixas em algumas execuções, mas a conclusão foi baseada exclusivamente nas previsões externas.

Os resultados externos comparam arquiteturas já definidas. A semente 42 favorece a MLP, enquanto a média favorece a LSTM. O critério baseado na estabilidade entre inicializações foi definido e aplicado na Seção 10.

**Script:** `scripts/evaluate_neural_networks.py`.

**Arquivos:** `reports/modeling/redes_neurais/neural_predictions.csv`, `neural_tuning.csv`, `neural_training_runs.csv`, `neural_metrics_by_seed.csv`, `neural_metrics_by_year.csv`, `neural_stability_summary.csv`, `neural_vs_ridge.csv`, `neural_sensitivity.csv`, duas figuras e `relatorio_redes_neurais.md`.

**Verificação da execução (08/09/2026):** foram produzidas 10.080 previsões externas, 144 seleções internas, 720 treinamentos externos, 60 métricas completas por semente e 720 métricas anuais. Os RMSEs completos e anuais foram recalculados diretamente das previsões; os folds internos precedem os testes externos; o fim do treinamento precede o ano previsto; não há chaves duplicadas, ausências ou valores não finitos. As dependências instaladas passaram em `pip check`. Duas repetições curtas da mesma LSTM, com dados, parâmetros e semente iguais, produziram perda e previsões exatamente idênticas no mesmo ambiente.

**Estado:** MLP e LSTM implementadas e avaliadas. A MLP obteve o menor RMSE na semente principal, enquanto a LSTM obteve a menor média entre sementes. A decisão entre as arquiteturas foi realizada posteriormente pelo critério da Seção 10.

## 10. Seleção da rede e comparação neural dos atributos ecofisiológicos

### 10.1 Critério de seleção

A configuração neural foi escolhida pelo menor RMSE médio entre as cinco sementes, pois esse valor representa o desempenho da arquitetura ao longo de diferentes inicializações. Em caso de igualdade, foram definidos dois desempates sucessivos: menor desvio-padrão do RMSE e maior R² médio. A semente 42 permaneceu registrada para reprodução e diagnóstico, mas deixou de ser o critério principal de seleção.

Esse critério selecionou a **LSTM com clima, ano e município no cenário até fevereiro**, cujo RMSE médio foi 650,56 kg/ha, com desvio-padrão de 52,41 kg/ha e R² médio de 0,5623. A MLP até janeiro ficou em segundo lugar, com 656,99 ± 67,62 kg/ha. Portanto, foram fixados a arquitetura LSTM, a janela outubro–fevereiro e a composição com clima, ano e município para a comparação seguinte.

### 10.2 Protocolo da comparação dos grupos

Foram comparados oito conjuntos: clima mensal básico, precipitação, deficiência hídrica, excesso hídrico, temperatura, radiação solar, coeficiente fototérmico e a união dos 24 atributos. A sequência da LSTM permaneceu formada por cinco passos mensais, de outubro a fevereiro, cada um com as seis variáveis básicas. Os indicadores de cada grupo foram tratados como atributos estáticos da safra, padronizados no treinamento e concatenados à representação produzida pela LSTM, juntamente com o ano e os indicadores municipais.

Em cada grupo foram repetidos os 12 folds externos de 2013 a 2024. Dentro de cada fold, os quatro candidatos da LSTM foram comparados nas quatro validações internas anuais com a semente 42. O candidato escolhido foi reajustado por 300 épocas com cada uma das cinco sementes. Assim, a comparação produziu 6.720 previsões, 96 seleções internas e 480 reajustes externos.

Alguns indicadores de eventos extremos ficaram constantes nos treinamentos iniciais, como pode ocorrer com a quantidade de dias acima de 40 °C. Nesses casos, a média continuou sendo calculada no treinamento e o desvio-padrão nulo foi substituído por 1 somente para permitir a transformação. O atributo fica igual a zero nos registros de treinamento daquele fold, e nenhum valor do ano externo é usado para definir a escala.

### 10.3 Resultados

| Posição | Conjunto | RMSE semente 42 | RMSE médio | DP do RMSE | R² médio | ΔRMSE médio ante o básico |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Radiação solar | 673,52 | **650,56** | 52,41 | **0,5623** | **−107,14** |
| 2 | Coeficiente fototérmico | 589,49 | 657,69 | 81,28 | 0,5495 | −100,01 |
| 3 | Todos os grupos | 627,18 | 670,16 | 57,39 | 0,5352 | −87,54 |
| 4 | Precipitação | 679,55 | 672,71 | 45,86 | 0,5327 | −85,00 |
| 5 | Deficiência hídrica | 763,28 | 674,64 | 105,76 | 0,5225 | −83,07 |
| 6 | Temperatura | 614,23 | 686,21 | 73,30 | 0,5111 | −71,50 |
| 7 | Excesso hídrico | 844,65 | 742,11 | 82,83 | 0,4278 | −15,60 |
| 8 | Clima mensal básico | 830,87 | 757,70 | 72,71 | 0,4050 | 0,00 |

Todos os sete conjuntos derivados apresentaram RMSE médio inferior ao clima mensal básico. Os atributos de radiação solar permaneceram em primeiro lugar, reduzindo o RMSE médio em 107,14 kg/ha ou 14,14% e aumentando o R² médio em 0,1573. A radiação apresentou menor RMSE médio que o conjunto básico em 9 dos 12 anos externos. Suas 840 previsões reproduziram exatamente a avaliação neural anterior para a mesma configuração, confirmando a consistência da reexecução.

O coeficiente fototérmico obteve o menor RMSE na semente 42, mas apresentou maior variação entre inicializações: 657,69 ± 81,28 kg/ha. Pelo critério definido antes desta comparação, a radiação é preferida por possuir a menor média, mesmo que outra entrada produza um resultado pontual menor.

### 10.4 Limite da seleção

Os anos externos de 2013 a 2024 já foram examinados nas comparações que orientaram a escolha da arquitetura, da janela e da composição. Esta rodada descreve uma comparação exploratória controlada e não equivale a uma avaliação final em um teste intocado. A escolha da radiação também passa a integrar o processo de seleção do modelo. Uma estimativa futura completamente independente dependerá de novas safras ainda não usadas ou de um protocolo externo adicional que inclua todas essas decisões.

A configuração neural fixada nesta etapa havia sido escolhida em D15 usando os atributos de radiação. Essa dependência pode favorecer a compatibilidade entre a LSTM selecionada e o próprio grupo de radiação. A comparação realizada responde como essa configuração específica reage à troca dos atributos estáticos. Uma comparação conjunta e simétrica exigiria incluir arquitetura, cenário, composição e grupo de atributos dentro do mesmo nível interno de seleção.

**Script:** `scripts/compare_neural_ecophysiological_features.py`; `scripts/evaluate_neural_networks.py` passou a aceitar grupos variáveis de atributos estáticos e a tratar desvio-padrão nulo sem consultar o teste.

**Arquivos:** `reports/modeling/redes_neurais/comparacao_ecofisiologica/`, contendo protocolo de seleção, previsões, ajustes, métricas por semente e por ano, resumo, comparação anual, figura e relatório.

**Verificação da execução (08/09/2026):** foram validadas 6.720 previsões externas únicas, 96 seleções internas, 480 reajustes externos, 40 métricas por semente e 480 métricas anuais. Todos os fins de treinamento precedem os respectivos anos previstos, cada teste anual contém os 14 municípios, não há valores ausentes ou não finitos e as previsões de radiação coincidem exatamente com a rodada anterior.

**Estado:** critério de estabilidade definido e aplicado. A LSTM até fevereiro com clima, ano, município e atributos de radiação solar foi selecionada como configuração neural de referência para as próximas análises, respeitado o caráter exploratório desta seleção.

## 11. Comparação com os trabalhos correlatos e sensibilidade à divisão dos dados

Os resultados dos trabalhos correlatos foram comparados considerando região, período, unidade amostral, variáveis preditoras, algoritmo, divisão dos dados e métricas. A comparação numérica direta é limitada: Guimarães (2019) estudou 27 municípios de Mato Grosso com dados de clima e solo; Pereira, Beker e Schmoeller (2024) estudaram 47 municípios do oeste do Paraná; e Pereira (2024) utilizou 102 pontos de uma única área agrícola em sete safras, incluindo atributos químicos do solo. Como RMSE e R² dependem da distribuição do alvo, valores obtidos nesses conjuntos não constituem um ranking direto com o presente estudo.

Os principais resultados informados foram: MAPE de 4,46% para o XGBoost na previsão dos 27 municípios em 2018 por Guimarães; RMSE de 410,18 kg/ha e R² de 0,81 no teste do Random Forest por Pereira, Beker e Schmoeller; e RMSE de 0,407 t/ha, equivalente a 407 kg/ha, com R² de 0,837 para o Random Forest ajustado por Pereira. A “acurácia” de 95,54% apresentada por Guimarães corresponde a `100% − MAPE` e não possui a mesma interpretação da acurácia de um classificador.

Para verificar o efeito das divisões, foi realizada uma análise de sensibilidade com os dados e a rede deste TCC. Foram fixados LSTM, janela de outubro a fevereiro, atributos mensais e de radiação, 32 unidades ocultas, `weight_decay=0.0001`, 300 épocas e as cinco sementes 7, 42, 2026, 27182 e 31415. Essa combinação de hiperparâmetros havia sido escolhida pela validação interna em 9 dos 12 folds anteriores. O resultado selecionado em D16 permanece 650,56 ± 52,41 kg/ha; nesta análise, todos os cortes foram reexecutados com parâmetros fixos para que a divisão dos dados fosse a principal alteração experimental.

Foram aplicadas as seguintes divisões:

- temporal expansiva de 2013 a 2024, como referência controlada;
- 80% para treino e 20% para teste aleatórios, com `random_state=49`, conforme Pereira, Beker e Schmoeller;
- 20 repetições aleatórias com 2/3 para treino e 1/3 para teste, conforme a primeira análise de Pereira;
- 70% para treino e 30% para validação e validação cruzada aleatória com dez folds nos anos 2001–2023, conforme a segunda análise de Pereira;
- reserva da safra de 2024, adaptação conceitual do último 1/7 usado por Pereira, cujo conjunto possuía exatamente sete safras;
- retirada integral de cada município em 14 folds e retirada de uma célula município–2024 por execução, adaptações das duas abordagens de Guimarães.

As sementes das divisões não foram informadas na tese de Pereira. Foram adotadas e registradas as sementes 0 a 19 para as 20 repetições e 42 para o 70/30 e o 10-fold. Na retirada integral de um município, seu indicador categórico foi omitido porque não existe categoria aprendida para uma localidade ausente. Foi executada também uma referência temporal sem município.

Além de RMSE e R², foi calculado o erro percentual absoluto médio:

`MAPE = (100 / n) × Σ |(yᵢ − ŷᵢ) / yᵢ|`.

Todos os rendimentos são positivos, portanto não foi necessário definir tratamento para denominador igual a zero. Para protocolos repetidos, foram preservados tanto o RMSE agrupado de todas as previsões quanto a média dos RMSEs das divisões. A segunda forma corresponde à descrição das 20 repetições de Pereira.

| Divisão | RMSE agrupado (kg/ha) | RMSE médio entre divisões (kg/ha) | R² agrupado | MAPE (%) |
|---|---:|---:|---:|---:|
| Aleatório 80/20 | **256,86** | 256,86 | 0,916 | 8,83 |
| Aleatório 70/30 em 2001–2023 | 278,81 | 278,81 | 0,909 | 11,08 |
| 10-fold aleatório em 2001–2023 | 281,85 | 279,01 | 0,907 | 10,91 |
| Município inteiro fora | 286,12 | 282,55 | 0,906 | 10,67 |
| Aleatório 2/3–1/3, 20 repetições | 308,66 | 307,15 | 0,894 | 11,39 |
| Uma célula município–2024 por execução | 330,22 | 242,99 | 0,004 | 6,83 |
| Última safra reservada, 2024 | 340,95 | 340,95 | −0,064 | 7,21 |
| Temporal expansivo sem município | 612,38 | 546,05 | 0,613 | 24,70 |
| Temporal expansivo, controle | 624,15 | 548,18 | 0,595 | 25,56 |

O 80/20 reduziu o RMSE agrupado em 58,85% em relação ao controle temporal fixo. A média das 20 divisões de 2/3–1/3 foi 50,79% menor. Esses ganhos decorrem de uma pergunta de avaliação mais fácil: no 80/20, as 24 safras e os 14 municípios aparecem simultaneamente em treino e teste. A rede pode utilizar registros de outros municípios no mesmo ano e anos posteriores às observações testadas.

O teste com um município inteiro fora também compartilha as 24 safras entre treino e teste. Seu RMSE de 286,12 kg/ha demonstra transferência espacial quando o comportamento regional do ano já está representado, e não previsão de um ano futuro. Na comparação estritamente pareada de 2024, reservar toda a safra produziu 340,95 kg/ha; retirar cada município separadamente, conhecendo os outros 13 rendimentos de 2024, produziu 330,22 kg/ha, melhora de 3,14%.

Na comparação numérica aproximada, a LSTM deste TCC obteve MAPE de 6,83% na divisão município–ano, 2,37 pontos percentuais acima dos 4,46% do XGBoost de Guimarães. No 80/20, a LSTM obteve RMSE de 256,86 kg/ha e R² de 0,916, enquanto o Random Forest de Pereira, Beker e Schmoeller apresentou 410,18 kg/ha e 0,81. Considerando a média dos folds do 10-fold, a LSTM obteve 279,01 kg/ha e 0,906, enquanto o Random Forest ajustado de Pereira apresentou 407 kg/ha e 0,837. Essas posições numéricas não demonstram superioridade da LSTM, pois os conjuntos, regiões, atributos e unidades amostrais são diferentes.

Assim, as divisões dos correlatos realmente produzem métricas menores neste conjunto, mas não substituem a validação temporal para o objetivo de antecipar safras. Elas avaliam interpolação em um painel parcialmente conhecido ou transferência espacial com os anos já representados. O resultado deve ser apresentado como sensibilidade ao protocolo de avaliação, mantendo a validação temporal como referência principal.

**Script:** `scripts/compare_related_work_protocols.py`.

**Arquivos:** `reports/modeling/comparacao_trabalhos_correlatos/`, contendo tabela dos trabalhos, divisões auditáveis, 17.135 previsões, 425 treinamentos, métricas por divisão e semente, resumo, figura e relatório.

**Verificação da execução (09/09/2026):** foram validadas 85 divisões e nove protocolos. Treino e teste não compartilham linhas; os protocolos temporais usam somente anos anteriores; os valores observados coincidem com o dataset; não há valores ausentes ou não finitos; e a divisão da última safra reproduz exatamente o fold temporal de 2024 com a mesma semente.
