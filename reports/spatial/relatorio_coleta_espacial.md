# Validação da coleta espacial

Foram comparadas duas coletas da NASA POWER realizadas na mesma execução: os pontos escolhidos manualmente e os centroides calculados a partir da malha municipal. As duas usam os mesmos parâmetros, a comunidade AG e o período de 01/05/2000 a 30/04/2024.

## Centroides e cobertura

Os 14 centroides foram calculados em SIRGAS 2000 / UTM zona 22S (EPSG:31982) e convertidos para latitude e longitude (EPSG:4326). Todos ficaram dentro dos respectivos polígonos municipais.

A distância entre o ponto manual e o centroide variou de 0,40 a 11,97 km, com média de 5,42 km.

Cada conjunto contém 14 arquivos com 8.766 dias por município, totalizando 122.724 registros. Não foram encontrados dias ausentes ou duplicados, campos vazios nem valores de preenchimento menores ou iguais a -900.

A nova coleta dos pontos manuais foi idêntica à coleta manual anterior no período usado pelo estudo.

## Séries alteradas

A mudança das coordenadas alterou alguma série em 2 dos 14 municípios. Nos demais, o ponto manual e o centroide retornaram exatamente os mesmos valores diários para os seis parâmetros.

| Município | Distância (km) | Parâmetros alterados |
|---|---:|---|
| Boa Vista do Incra | 8,88 | T2M, T2M_MAX, T2M_MIN, PRECTOTCORR, RH2M |
| Quinze de Novembro | 2,83 | T2M, T2M_MAX, T2M_MIN, PRECTOTCORR, RH2M |

Boa Vista do Incra e Quinze de Novembro mudaram de célula para as cinco variáveis meteorológicas. A radiação solar permaneceu igual em todos os municípios, resultado compatível com sua grade espacial mais ampla.

## Grupos com séries integralmente idênticas

### Pontos manuais

| Grupo | Quantidade | Municípios |
|---:|---:|---|
| 1 | 5 | Colorado; Lagoa dos Três Cantos; Não-Me-Toque; Selbach; Tapera |
| 2 | 4 | Ibirubá; Quinze de Novembro; Saldanha Marinho; Santa Bárbara do Sul |
| 3 | 2 | Boa Vista do Cadeado; Cruz Alta |
| 4 | 2 | Boa Vista do Incra; Fortaleza dos Valos |

### Centroides

| Grupo | Quantidade | Municípios |
|---:|---:|---|
| 1 | 5 | Colorado; Lagoa dos Três Cantos; Não-Me-Toque; Selbach; Tapera |
| 2 | 3 | Ibirubá; Saldanha Marinho; Santa Bárbara do Sul |
| 3 | 2 | Boa Vista do Cadeado; Cruz Alta |
| 4 | 2 | Fortaleza dos Valos; Quinze de Novembro |

Os centroides modificaram a composição de dois grupos, mas várias séries continuaram compartilhadas. O centroide torna a seleção da coordenada reproduzível; ele não aumenta a resolução espacial do produto NASA POWER.

## Arquivos

- `data/processed/coordenadas_centroides.csv`;
- `data/raw/nasa_comparacao/pontos_manuais/`;
- `data/raw/nasa_comparacao/centroides/`;
- `reports/spatial/comparacao_pontos_manuais_centroides.csv`;
- `reports/spatial/grupos_series_climaticas_identicas.csv`.

Esta etapa valida a mudança das entradas climáticas. O possível efeito sobre RMSE e R² será medido na etapa seguinte, com o mesmo protocolo dos modelos iniciais.
