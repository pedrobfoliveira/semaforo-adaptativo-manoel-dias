# Semáforo adaptativo — Av. Manoel Dias da Silva

Código do projeto da AV3 (SENAI CIMATEC): simulação de três cruzamentos da Av. Manoel Dias da Silva no SUMO e quatro políticas de controle semafórico (tempo fixo, reativo, preditivo sem IA e preditivo com Random Forest).

**Equipe:** Otávio Katibe e Pedro Oliveira.

---

## Como rodar no Google Colab

1. Abra [`notebooks/04_simulacao_controle.ipynb`](notebooks/04_simulacao_controle.ipynb) no Colab.
2. Rode as células **em ordem**. O notebook:
   - clona este repositório e instala o SUMO (`eclipse-sumo`, `traci`, `sumolib`);
   - gera os cenários;
   - treina o Random Forest;
   - roda uma demonstração das quatro políticas;
   - mostra os resultados finais em tabela e gráfico.

O Colab não abre janelas, então a simulação roda sem interface gráfica. Para ver a simulação com o `sumo-gui`, rode localmente (abaixo).

### Notebook 01 — dados do Kaggle

1. Baixe o `traffic.csv` do [Traffic Prediction Dataset](https://www.kaggle.com/datasets/fedesoriano/traffic-prediction-dataset) (requer conta no Kaggle). O arquivo não está no repositório.
2. Abra [`notebooks/01_aed_kaggle.ipynb`](notebooks/01_aed_kaggle.ipynb) no Colab.
3. Na barra lateral do Colab (ícone de pasta), faça upload do `traffic.csv`.
4. Rode as células **em ordem**.

Localmente, deixe o `traffic.csv` na pasta `notebooks/` e rode no Jupyter.

---

## Como rodar localmente

### Pré-requisitos

- [SUMO](https://sumo.dlr.de/download) instalado (testado na versão 1.28), com a variável de ambiente `SUMO_HOME` configurada.
- Python 3 e as dependências:

```bash
pip install -r requirements.txt
```

### Ordem de execução

Todos os comandos são executados **dentro da pasta `pituba/`**:

```bash
cd pituba
```

| Passo | Comando | O que faz | Tempo aproximado |
| --- | --- | --- | --- |
| 1 | `python gerar_cenario.py` | Gera as rotas e os arquivos de cenário | segundos |
| 2 | `python coletar_dados.py` | Simula 4 dias e salva as chegadas por minuto em `dados_chegadas.csv` | 15–30 min |
| 3 | `python treinar_modelo.py` | Treina o Random Forest e salva `modelo_chegadas.joblib` | 1–2 min |
| 4 | `python controlador_pituba.py <política> <cenário>` | Roda uma simulação e imprime as métricas | 1–15 min |
| 5 | `python experimentos.py` | Roda todas as combinações e salva `resultados/resumo.csv` | várias horas |

O passo 2 é opcional: o `dados_chegadas.csv` já está no repositório.

### Rodar uma simulação

```bash
python controlador_pituba.py preditivo pico          # sem interface
python controlador_pituba.py preditivo pico gui      # com o sumo-gui
```

- **Políticas:** `fixo`, `reativo`, `preditivo_sem_ia`, `preditivo`
- **Cenários:** `vale` (2h–4h), `normal` (14h–16h), `pico` (6h–9h), `pico_chuva` (6h–9h, com chuva)

A saída é uma linha com o número de veículos, a espera média e o atraso médio, separados para carros e ônibus. A política `preditivo` precisa do `modelo_chegadas.joblib` (passo 3) para rodar. Com o `gui`, a simulação começa sozinha; para parar, feche a janela.

### Opcional: busca de hiperparâmetros

```bash
python ajustar_hiperparametros.py
```

Testa profundidades do Random Forest com validação cruzada temporal e mostra o erro de treino e de validação de cada uma.

---

## O que é cada arquivo

### `notebooks/`

| Arquivo | O que é |
| --- | --- |
| `01_aed_kaggle.ipynb` | Análise exploratória do dataset Kaggle e validação do Random Forest em dados reais (precisa do `traffic.csv`) |
| `04_simulacao_controle.ipynb` | Roda a simulação, o treino e os experimentos no Colab |

### `pituba/` — rede e dados

| Arquivo | O que é |
| --- | --- |
| `map.osm` | Trecho da Pituba exportado do OpenStreetMap |
| `pituba.net.xml` | Rede do SUMO recortada, com velocidades corrigidas e onda verde aplicada |
| `pituba_onibus.net.xml` | **Rede final** usada nas simulações, com a faixa exclusiva de ônibus |
| `paradas.add.xml` | Os três pontos de ônibus |
| `perfil_horario_recife.csv` | Percentual do volume diário em cada hora (CTTU-Recife) |
| `dados_chegadas.csv` | Chegadas por minuto em 4 dias simulados, usadas no treino do modelo |
| `resultados/resumo.csv` | Resultados finais: 4 políticas × 4 cenários × 3 seeds |

### `pituba/` — scripts principais

| Arquivo | O que faz | Gera |
| --- | --- | --- |
| `gerar_cenario.py` | Gera o trânsito de cada cenário: volume por hora (perfil de Recife), destinos, ônibus com paradas e chuva. As hipóteses de volume ficam no topo do arquivo | `rotas_*.rou.xml` e `cenario_*.sumocfg` |
| `coletar_dados.py` | Simula 4 dias com o tempo fixo e conta, minuto a minuto, os veículos que chegam a cada lado de cada semáforo | `dados_chegadas.csv` |
| `treinar_modelo.py` | Treina o Random Forest (treino nos dias 1–3, teste no dia 4) e compara com dois baselines | `modelo_chegadas.joblib` |
| `controlador_pituba.py` | Conecta ao SUMO pelo TraCI e controla os 3 semáforos com a política escolhida. Calcula as métricas no fim | `resultados/<política>_<cenário>_s<seed>.xml` |
| `experimentos.py` | Roda todas as políticas, cenários e seeds. Pode ser interrompido e continua de onde parou | `resultados/resumo.csv` |
| `ajustar_hiperparametros.py` | Busca de hiperparâmetros do Random Forest com validação cruzada temporal | tabela no terminal |

### `pituba/` — scripts de preparação da rede (já aplicados)

Estes scripts foram usados para montar a rede e **não precisam ser rodados de novo**:

| Arquivo | O que fez |
| --- | --- |
| `cortar_entrada.py` | Encurtou o trecho de entrada da avenida. **Não rode de novo**: ele cortaria a entrada outra vez |
| `onda_verde.py` | Aplicou a defasagem de 8 s e 19 s entre os semáforos na `pituba.net.xml` |
| `faixa_onibus.py` | Cria a `pituba_onibus.net.xml` a partir da `pituba.net.xml`, com a faixa exclusiva liberada nos últimos 50 m para conversão. Só é preciso rodar se a `pituba.net.xml` for alterada |

### Arquivos gerados (não versionados)

Recriados pelos scripts e ignorados pelo `.gitignore`: `rotas_*.rou.xml`, `cenario_*.sumocfg`, `modelo_chegadas.joblib` e `resultados/*.xml`. O `traffic.csv` do Kaggle também não é versionado: baixe-o pelo link acima.

---

## Origem dos dados de entrada

Os arquivos de dados da pasta `pituba/` já estão prontos e são suficientes para rodar todo o código:

- `perfil_horario_recife.csv` foi calculado a partir das contagens da [CTTU-Recife](https://dados.recife.pe.gov.br/de/dataset/fluxo-de-veiculo-por-hora/resource/090e24d3-e467-49d4-902b-fa4fdca4fe8c).
- `map.osm` foi exportado do [OpenStreetMap](https://www.openstreetmap.org).
- `dados_chegadas.csv` foi gerado pelo `coletar_dados.py`.

---

## Problemas comuns

| Mensagem | Solução |
| --- | --- |
| `KeyError: 'SUMO_HOME'` | Configure a variável `SUMO_HOME`. No Colab, rode a célula de instalação do SUMO |
| `Could not access configuration 'cenario_....sumocfg'` | Rode `python gerar_cenario.py` antes |
| `No such file: modelo_chegadas.joblib` | Rode `python treinar_modelo.py` antes da política `preditivo` |
| `Warning: Teleporting vehicle ...` | Aviso do SUMO de veículo travado por mais de 5 min. Esperado no cenário `pico_chuva`, que satura |
| `FileNotFoundError: traffic.csv` (notebook 01) | Faça upload do `traffic.csv` no Colab ou coloque-o na pasta `notebooks/` |
| Os comandos não encontram os arquivos | Confira se o terminal está dentro da pasta `pituba/` |
