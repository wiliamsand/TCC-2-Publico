# Análise exploratória dos datasets básicos

A análise considera as 336 observações município–safra de 2001 a 2024. Os três cenários têm as mesmas chaves e o mesmo rendimento; por isso, as estatísticas do alvo são apresentadas uma única vez.

## Rendimento da soja

A média geral foi 2.704,99 kg/ha, com mediana de 2.706,50 kg/ha, mínimo de 540 kg/ha e máximo de 4.500 kg/ha.

A menor média entre os 14 municípios ocorreu em 2005 (812,57 kg/ha), e a maior em 2021 (4.023,14 kg/ha).

Na comparação descritiva por município, Colorado teve a maior média no período (3.088,50 kg/ha), enquanto Salto do Jacuí teve a menor (2.419,04 kg/ha).

![Evolução anual](figures/rendimento_evolucao_anual.png)

![Distribuição do rendimento](figures/rendimento_distribuicao.png)

![Rendimento por município](figures/rendimento_por_municipio.png)

## Triagem de valores extremos

Foi aplicada ao rendimento uma triagem descritiva pela regra de 1,5 vezes o intervalo interquartil (IQR), usando conjuntamente as 336 observações. Os limites calculados foram 30,00 e 5.550,00 kg/ha. Foram sinalizadas 0 observações.

A sinalização não implica erro e nenhuma linha foi removida. Eventos climáticos severos podem produzir rendimentos legítimos nos extremos; eventuais exclusões exigiriam evidência de erro na fonte.

## Relações entre clima e rendimento

Foram calculadas correlações de Pearson entre cada atributo climático mensal e o rendimento. Elas descrevem associações lineares no conjunto completo e não demonstram causalidade nem desempenho preditivo fora da amostra.

| Cenário | Atributo com maior correlação absoluta | Correlação |
|---|---|---:|
| Até janeiro | `umidade_relativa_media_jan` | 0.6438 |
| Até fevereiro | `umidade_relativa_media_fev` | 0.6805 |
| Safra completa | `umidade_relativa_media_fev` | 0.6805 |

Os doze maiores valores absolutos de cada cenário são mostrados nas figuras:

![Correlações — Até janeiro](figures/correlacoes_ate_janeiro.png)

![Correlações — Até fevereiro](figures/correlacoes_ate_fevereiro.png)

![Correlações — Safra completa](figures/correlacoes_safra_completa.png)

Também foi feita uma triagem de redundância entre os próprios atributos. O limiar operacional |r| ≥ 0.95 sinalizou 15 pares considerando separadamente os três cenários. Esse limiar é apenas um diagnóstico definido para o estudo e não determina a exclusão automática de atributos.

## Resolução espacial observada

A comparação exata dos registros diários de 01/05/2000 a 30/04/2024 encontrou 4 grupos com séries climáticas compartilhadas por mais de um município:

- Colorado; Lagoa dos Três Cantos; Não-Me-Toque; Selbach; Tapera
- Ibirubá; Quinze de Novembro; Saldanha Marinho; Santa Bárbara do Sul
- Boa Vista do Cadeado; Cruz Alta
- Boa Vista do Incra; Fortaleza dos Valos

Isso mostra que alguns pontos manuais consultaram a mesma célula espacial do produto NASA POWER. O resultado será considerado na comparação posterior com centroides calculados; ele não justifica alterar os dados desta configuração inicial.

## Limite de uso desta exploração

As tabelas e correlações desta análise usam todo o período apenas para descrição e verificação. Elas não serão usadas para selecionar atributos ou ajustar modelos. Dentro do backtesting, imputação, padronização, seleção e ajuste de hiperparâmetros deverão ser aprendidos somente com o treinamento disponível em cada fold.
