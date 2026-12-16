# Catálogo de atributos ecofisiológicos

Os atributos foram derivados exclusivamente das séries diárias dos centroides da NASA POWER. Eles serão acrescentados ao dataset básico com janela iniciada em outubro. Nenhum atributo utiliza o rendimento observado.

## Variáveis diretas e proxies

Um atributo direto resume uma variável efetivamente presente na fonte, como chuva, temperatura ou radiação. Um proxy é calculado de forma exata, mas representa apenas uma parte do fenômeno ecofisiológico. Por exemplo, a sequência de dias secos descreve estiagem meteorológica, enquanto a deficiência hídrica da planta também depende de evapotranspiração, solo e sistema radicular.

As medidas de excesso hídrico têm a mesma restrição: chuva persistente ou intensa pode favorecer saturação, mas os dados não informam infiltração, relevo nem drenagem. Os nomes e a interpretação preservam essa distinção.

## Proxies de calendário

O estudo não possui datas históricas de semeadura, estádios fenológicos, cultivar, grupo de maturidade relativa ou propriedades do solo. Por isso, outubro–novembro aproxima o estabelecimento e o desenvolvimento vegetativo, enquanto dezembro–janeiro aproxima o período de maior demanda hídrica e o desenvolvimento reprodutivo. A escolha de dezembro–janeiro é apoiada pela discussão do livro sobre os meses mais críticos para a cultura no Rio Grande do Sul. Outubro–novembro decorre do início de janela adotado no experimento e antecede esse período crítico.

Esses intervalos são aproximações fixas para todas as safras e municípios. Eles não afirmam que uma lavoura específica estava em determinado estádio. A expressão `janela disponível` significa outubro até o corte do cenário: 31 de janeiro, último dia de fevereiro ou 30 de abril.

## Grupos produzidos

| Grupo | Novos atributos | Natureza principal |
|---|---:|---|
| Precipitação | 4 | Direta |
| Deficiência hídrica | 2 | Proxy meteorológico |
| Excesso hídrico | 8 | Proxy pluviométrico |
| Temperatura | 6 | Direta, com períodos aproximados |
| Radiação solar | 2 | Direta, com períodos aproximados |
| Coeficiente fototérmico | 2 | Proxy de calendário |
| Todos os grupos | 24 | Combinação dos anteriores |

Os índices de precipitação adotam 1 mm para separar dias secos e chuvosos. Foram usados CDD, CWD, SDII, RX1day, RX5day e R20mm conforme as definições do ETCCDI/Climdex. O livro fundamenta a importância da quantidade e da distribuição da precipitação; a padronização fornece as fórmulas operacionais.

A temperatura-base de 7,6 °C, as temperaturas ótimas de 31,5 °C e 25 °C e o limite superior de 40 °C vêm das temperaturas cardinais apresentadas no Capítulo 2. O coeficiente fototérmico usa base 7,6 °C em outubro–novembro e 0 °C em dezembro–janeiro. A NASA POWER informou `ALLSKY_SFC_SW_DWN` em MJ/m²/dia na consulta da comunidade `AG`; portanto, não foi aplicada conversão de unidade.

O afastamento da temperatura ótima inicial de 31,5 °C foi considerado e retirado antes da modelagem. Nos dados de outubro–novembro, `T2M` variou de 9,98 °C a 28,31 °C; por isso, esse afastamento apresentou relação linear exata com os graus-dia de base 7,6 °C no período fixo de 61 dias. A exclusão evita duas colunas com a mesma informação.

Fotoperíodo, limites fotoperiódicos e juvenilidade foram excluídos por decisão do pesquisador devido à ausência de datas fenológicas e informações de cultivar. O catálogo detalhado registra fórmula, unidade, período, interpretação, limitação e fonte para cada atributo incluído.

## Datasets gerados

| Grupo | Cenário | Linhas | Atributos básicos | Novos | Total climático |
|---|---|---:|---:|---:|---:|
| precipitacao | Até janeiro | 336 | 24 | 4 | 28 |
| deficiencia_hidrica | Até janeiro | 336 | 24 | 2 | 26 |
| excesso_hidrico | Até janeiro | 336 | 24 | 8 | 32 |
| temperatura | Até janeiro | 336 | 24 | 6 | 30 |
| radiacao_solar | Até janeiro | 336 | 24 | 2 | 26 |
| coeficiente_fototermico | Até janeiro | 336 | 24 | 2 | 26 |
| todos | Até janeiro | 336 | 24 | 24 | 48 |
| precipitacao | Até fevereiro | 336 | 30 | 4 | 34 |
| deficiencia_hidrica | Até fevereiro | 336 | 30 | 2 | 32 |
| excesso_hidrico | Até fevereiro | 336 | 30 | 8 | 38 |
| temperatura | Até fevereiro | 336 | 30 | 6 | 36 |
| radiacao_solar | Até fevereiro | 336 | 30 | 2 | 32 |
| coeficiente_fototermico | Até fevereiro | 336 | 30 | 2 | 32 |
| todos | Até fevereiro | 336 | 30 | 24 | 54 |
| precipitacao | Até abril | 336 | 42 | 4 | 46 |
| deficiencia_hidrica | Até abril | 336 | 42 | 2 | 44 |
| excesso_hidrico | Até abril | 336 | 42 | 8 | 50 |
| temperatura | Até abril | 336 | 42 | 6 | 48 |
| radiacao_solar | Até abril | 336 | 42 | 2 | 44 |
| coeficiente_fototermico | Até abril | 336 | 42 | 2 | 44 |
| todos | Até abril | 336 | 42 | 24 | 66 |

O grupo `todos` é a união exata dos seis grupos individuais. Os três cenários preservam as 336 chaves município–safra, os rendimentos e os atributos básicos da comparação de outubro.
