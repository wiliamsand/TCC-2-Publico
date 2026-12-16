# Previsão da produtividade da soja no Alto Jacuí/RS

Quanto os dados meteorológicos disponíveis até fevereiro ajudam a estimar o rendimento da soja? Este trabalho de conclusão de curso compara as previsões de seis modelos de aprendizado de máquina com a média histórica de cada um dos **14 municípios do Alto Jacuí, no Rio Grande do Sul**. O estudo reúne 24 safras, de 2001 a 2024, com 336 observações de rendimento em quilogramas por hectare (kg/ha).

**Wiliam Fernando Sand e Luis Claudio Gubert** · Instituto Federal de Educação, Ciência e Tecnologia do Rio Grande do Sul (IFRS), Campus Ibirubá

[Artigo completo (PDF)](TCC%202%20Wiliam%20Final.pdf) · [Passo a passo metodológico](passo-a-passo.md) · [Fontes de dados](#fontes-de-dados) · [Instalação](#instalação) · [Execução](#execução)

## Resultados

A rede LSTM obteve o menor erro na avaliação temporal. Com dados climáticos de outubro a fevereiro, dois indicadores de radiação solar acumulada, o ano e a identificação do município, a rede reduziu o RMSE em **42,45% em relação à média histórica municipal** e **12,46% em relação à regressão Ridge**.

Para prever a safra de 2013, os modelos usaram dados de 2001 a 2012. A cada rodada, o treinamento incorporou mais uma safra e o teste avançou um ano, até 2024. Assim, cada modelo produziu [168 previsões em 12 safras de teste](reports/modeling/validation_folds.csv) por execução.

| Modelo com corte até fevereiro | RMSE (kg/ha) | R² |
|---|---:|---:|
| Média histórica municipal | 1.130,50 | −0,3149 |
| Regressão Ridge | 743,17 | 0,4318 |
| SVR com núcleo RBF | 825,65 | 0,2987 |
| Random Forest | 891,78 | 0,1818 |
| Gradient Boosting | 929,18 | 0,1117 |
| Rede neural MLP | 712,61 ± 43,88 | 0,4760 |
| **Rede neural LSTM** | **650,56 ± 52,41** | **0,5623** |

Quanto menor a raiz do erro quadrático médio (RMSE) e maior o coeficiente de determinação (R²), melhor o desempenho. Para MLP e LSTM, a tabela apresenta as médias de cinco execuções com diferentes sementes de inicialização. O valor após ± indica o desvio-padrão do RMSE entre essas execuções.

![Rendimento médio dos 14 municípios de 2013 a 2024. Ridge e LSTM superestimaram o rendimento nas quedas de 2020 e 2022.](reports/modeling/redes_neurais/comparacao_ecofisiologica/figures/rendimento_anual_lstm_ridge_observado.png)

A LSTM superestimou o [rendimento médio observado](reports/modeling/redes_neurais/comparacao_ecofisiologica/rendimento_anual_lstm_ridge_observado.csv) em 929,39 kg/ha em 2020 e 868,66 kg/ha em 2022. As 12 safras de teste também orientaram a escolha da configuração. Para avaliar essa escolha de forma independente, será preciso observar novas safras.

Os relatórios detalham a [comparação com a regressão Ridge](reports/modeling/redes_neurais/relatorio_redes_neurais.md), o [efeito dos atributos ecofisiológicos](reports/modeling/redes_neurais/comparacao_ecofisiologica/relatorio_comparacao_neural_ecofisiologica.md) e a [sensibilidade à divisão entre treino e teste](reports/modeling/comparacao_trabalhos_correlatos/relatorio_comparacao_trabalhos_correlatos.md).

## Fontes de dados

| Fonte | Uso no estudo | Arquivos no repositório |
|---|---|---|
| [IBGE · Produção Agrícola Municipal, tabela 1612 do SIDRA](https://sidra.ibge.gov.br/tabela/1612) | Rendimento médio anual de soja em grão por município, de 2001 a 2024. | [Produção agrícola](data/raw/ibge/producao.csv) |
| [IBGE · Malha municipal de 2025](https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html) | Limites dos municípios para calcular os centroides usados nas consultas meteorológicas. | [Malha recortada](data/raw/ibge/) e [centroides](data/processed/coordenadas_centroides.csv) |
| [NASA POWER · API diária](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) | Temperaturas média, máxima e mínima, precipitação, umidade relativa e radiação solar. | [Pontos manuais](data/raw/nasa_comparacao/pontos_manuais/) e [centroides](data/raw/nasa_comparacao/centroides/) |

A [coleta inicial](data/raw/nasa/) vai de maio de 2000 a abril de 2026. A [comparação entre pontos manuais e centroides](reports/spatial/relatorio_coleta_espacial.md) usa o mesmo período para ambos, de maio de 2000 a abril de 2024. A safra de 2024 é a última com rendimento observado no conjunto agrícola.

## Instalação

Os dados, as previsões e os relatórios já estão no repositório e podem ser consultados sem instalar o Python. Os experimentos originais usaram **Python 3.12.3** e **PyTorch 2.14.0+cpu**.

Para executar os scripts, baixe ou clone o repositório. Abra um terminal na pasta que contém o [requirements.txt](requirements.txt) e siga as instruções do seu sistema.

### Windows (PowerShell)

Com o Python 3.12 selecionado, crie e ative o ambiente virtual.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Linux (Bash)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### Dependências

Com o ambiente ativo, execute estes comandos em qualquer um dos dois sistemas.

```sh
python -m pip install -r requirements.txt
python -m pip check
```

## Execução

Execute os comandos na raiz do projeto, com o ambiente virtual ativo. Os dados incluídos permitem reproduzir os experimentos sem consultar a API da NASA.

### Teste rápido

Os três comandos usam os dados processados e os resultados já disponíveis. Eles fazem treinamentos curtos sem substituir as previsões salvas.

```sh
python scripts/evaluate_neural_networks.py --quick-check
python scripts/compare_neural_ecophysiological_features.py --quick-check
python scripts/compare_related_work_protocols.py --quick-check
```

O primeiro teste gera 14 previsões para cada rede (MLP e LSTM). O segundo gera 14 previsões com os 24 atributos derivados. O terceiro testa uma divisão aleatória com 268 registros de treino e 68 de teste.

### Reprodução dos experimentos

**As etapas abaixo regravam arquivos em [data/processed/](data/processed/) e [reports/](reports/).** Trabalhe em uma cópia se quiser preservar os resultados originais. A etapa de treinamento completo pode ser demorada em CPU.

#### 1. Preparar os dados e calcular as referências históricas

```sh
python scripts/calculate_centroids.py
python scripts/validate_spatial_downloads.py
python scripts/preprocess_dataset.py
python scripts/preprocess_dataset.py --fonte-climatica pontos_manuais
python scripts/preprocess_dataset.py --fonte-climatica centroides
python scripts/preprocess_dataset.py --fonte-climatica centroides --inicio-janela outubro
python scripts/explore_dataset.py
python scripts/evaluate_baselines.py
python scripts/build_ecophysiological_features.py
```

Essa etapa produz 33 arquivos `dataset_*.csv`, cada um com 336 linhas de dados. Confira a [análise exploratória](reports/eda/relatorio_eda.md), as [referências históricas](reports/modeling/relatorio_baselines.md) e o [catálogo de atributos](reports/ecofisiologia/catalogo_atributos.csv).

#### 2. Treinar e comparar os modelos tabulares

A sequência avalia a localização dos pontos, o início da janela climática e os grupos de atributos. Os comandos de comparação leem as previsões geradas pelos comandos de treinamento.

```sh
python scripts/evaluate_climate_models.py --fonte-climatica inicial
python scripts/evaluate_climate_models.py --fonte-climatica pontos_manuais
python scripts/evaluate_climate_models.py --fonte-climatica centroides
python scripts/compare_spatial_models.py
python scripts/evaluate_climate_models.py --fonte-climatica centroides_outubro
python scripts/compare_temporal_windows.py
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_precipitacao
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_deficiencia_hidrica
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_excesso_hidrico
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_temperatura
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_radiacao_solar
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_coeficiente_fototermico
python scripts/evaluate_climate_models.py --fonte-climatica ecofisiologia_todos
python scripts/compare_ecophysiological_features.py
```

#### 3. Avaliar as redes neurais e os protocolos de validação

```sh
python scripts/evaluate_neural_networks.py
python scripts/compare_neural_ecophysiological_features.py
python scripts/compare_related_work_protocols.py
```

Consulte as [métricas por modelo e cenário](reports/modeling/redes_neurais/neural_stability_summary.csv), o [resumo por grupo de atributos](reports/modeling/redes_neurais/comparacao_ecofisiologica/neural_group_summary.csv) e os [resultados por protocolo](reports/modeling/comparacao_trabalhos_correlatos/protocol_summary.csv).

### Nova coleta da NASA POWER (opcional)

Para repetir a coleta de maio de 2000 a abril de 2024, use o comando abaixo após calcular os centroides. Ele requer internet e **substitui os CSVs e metadados** em [data/raw/nasa_comparacao/](data/raw/nasa_comparacao/). Para usar a nova coleta, retome a etapa 1 a partir de `validate_spatial_downloads.py`.

```sh
python scripts/download_nasa.py --coordenadas ambas
```
