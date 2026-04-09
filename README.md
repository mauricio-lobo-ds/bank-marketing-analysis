# Bank Marketing — Pipeline de Ciência de Dados

Pipeline completo de ciência de dados aplicado ao dataset [Bank Marketing (UCI)](https://archive.ics.uci.edu/ml/datasets/Bank+Marketing), cobrindo EDA, wrangling, modelagem e calibração de threshold.

**Relatórios:** https://SEU_USUARIO.github.io/bank-marketing-analysis/

## Estrutura

```
├── data/
│   ├── bank-full.csv          # Dataset original (UCI)
│   └── processed/
│       └── bank_clean.csv     # Dataset após wrangling
├── models/                    # Artefatos do modelo treinado (.joblib, .json)
├── reports/                   # Relatórios HTML gerados
├── arc/decisions/             # ADRs — registro de decisões arquiteturais
├── eda_bank_full.py           # Análise exploratória
├── wrangling.py               # Limpeza e transformação
├── preprocessors.py           # Transformadores reutilizáveis (sklearn)
├── modeling.py                # Treinamento e avaliação
├── calibration.py             # Calibração de threshold
├── generate_html_report.py    # Geração dos relatórios HTML
├── inject_nav.py              # Injeção de navegação nos HTMLs
├── test_data_quality.py       # Testes de qualidade dos dados
├── test_wrangling.py          # Testes de transformação
└── test_modeling.py           # Testes do pipeline de ML
```

## Stack

- **Python 3.x** — pandas, scikit-learn, matplotlib, seaborn, joblib
- **Testes** — pytest
- **Relatórios** — HTML estático gerado via script

## Como executar

```bash
# Instalar dependências
pip install -r requirements.txt

# Rodar o pipeline completo (na ordem)
python eda_bank_full.py
python wrangling.py
python modeling.py
python calibration.py
python generate_html_report.py
python inject_nav.py

# Testes
pytest
```

## Dataset

[Bank Marketing Data Set — UCI Machine Learning Repository](https://archive.ics.uci.edu/ml/datasets/Bank+Marketing)

Tarefa: prever se o cliente vai aderir a um depósito a prazo (`y = yes/no`) com base em dados de campanhas de telemarketing.
