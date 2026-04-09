---
name: ds-conventions
description: Convenções e boas práticas para projetos de ciência de dados. Carregada automaticamente em projetos com arquivos .ipynb, .csv, ou scripts Python de análise/modelagem.
user-invocable: false
paths: ["**/*.ipynb", "**/*eda*.py", "**/*model*.py", "**/*train*.py", "**/*pipeline*.py", "**/*.csv", "**/*.parquet"]
---

## Convenções para projetos de Data Science

### Estrutura de projeto

```
projeto/
├── data/
│   ├── raw/          # dados originais — nunca modificar
│   ├── interim/      # dados em processo de limpeza
│   └── processed/    # dados prontos para modelagem
├── notebooks/        # exploração e análise (numerados: 01_eda.ipynb)
├── src/              # código reutilizável (funções, pipelines)
├── models/           # artefatos serializados (.joblib, .pkl)
├── reports/          # relatórios HTML (ydata-profiling, sweetviz)
│   └── figures/      # gráficos exportados
├── tests/            # test_data_quality.py, test_ml_pipeline.py, test_wrangling.py
└── requirements.txt
```

### Nomenclatura

**Arquivos:**
- Notebooks numerados em ordem de execução: `01_eda.ipynb`, `02_wrangling.ipynb`, `03_modeling.ipynb`
- Scripts: `snake_case` descritivo — `train_model.py`, `preprocess_features.py`
- Modelos salvos: `{algoritmo}_{métrica}_{data}.joblib` — ex: `rf_auc082_2026-03.joblib`
- Dados processados: `{origem}_clean.csv`, `{origem}_features.csv`

**Variáveis no código:**
- DataFrames: `df` (principal), `df_train`, `df_test`, `df_clean`
- Features: `X_train`, `X_test` (maiúsculo — convenção sklearn)
- Target: `y_train`, `y_test`
- Pipeline completo: `pipeline` ou `model`
- Resultados de CV: `cv_results`

**Colunas do dataset:**
- `snake_case` em português ou inglês — consistente dentro do projeto
- Evitar abreviações obscuras: `valor_total` não `vl_tot`
- Features criadas por engenharia: prefixo descritivo — `log_renda`, `flag_missing_idade`, `dias_desde_ultima_compra`

### Reprodutibilidade

Sempre fixar seeds em todo código que envolva aleatoriedade:

```python
import numpy as np
import random

RANDOM_STATE = 42

random.seed(RANDOM_STATE)
np.random.seed(RANDOM_STATE)

# sklearn: passar random_state=RANDOM_STATE em todo estimador e split
```

Registrar versões das bibliotecas ao final de notebooks importantes:
```python
import subprocess
print(subprocess.run(["pip", "freeze"], capture_output=True, text=True).stdout)
```

### Estrutura de notebooks

Todo notebook deve ter:
1. **Cabeçalho**: objetivo do notebook em 2–3 linhas
2. **Imports**: todos no topo, agrupados (stdlib → third-party → local)
3. **Configurações**: seeds, paths, constantes
4. **Seções com markdown**: separar claramente cada etapa
5. **Conclusão**: célula final com os principais achados e próximos passos

Notebooks são para exploração — código reutilizado mais de uma vez vai para `src/`.

### Documentação de modelos

Ao salvar um modelo, criar `model_card.md` na pasta `models/` com:

```markdown
## Model Card

**Algoritmo**: RandomForestClassifier
**Data de treino**: 2026-03
**Dataset**: data/processed/clientes_features.csv (12.450 amostras)
**Target**: churn (binário, 18% positivo)

### Métricas (test set)
| Métrica | Valor |
|---|---|
| AUC-ROC | 0.82 |
| F1 (threshold 0.5) | 0.71 |
| Precisão | 0.74 |
| Recall | 0.68 |

### Features mais importantes (top 5)
1. dias_sem_compra (0.18)
2. ticket_medio (0.14)
3. qtd_compras_90d (0.11)
...

### Limitações conhecidas
- Treinado com dados de Jan–Dez 2025; pode degradar com sazonalidades fora desse período
- Clientes com < 3 compras no histórico têm cobertura limitada

### Como carregar
```python
import joblib
model = joblib.load("models/rf_auc082_2026-03.joblib")
```
```

### Prevenção de data leakage

- **Split sempre primeiro** — antes de qualquer fit, transform ou estatística que use o target
- **Toda transformação dentro do Pipeline** — nunca fit em df completo e transform em split
- **Colunas suspeitas de leakage**: datas de eventos futuros, IDs sequenciais, features calculadas com o target
- **Validação temporal**: se os dados têm dimensão temporal, usar `TimeSeriesSplit` em vez de `KFold` aleatório

### Checklist antes de entregar resultado de modelo

- [ ] Split feito antes de qualquer transformação
- [ ] Métricas reportadas no **test set** (não no de treino nem no de validação)
- [ ] Seed fixada e registrada
- [ ] Model card criado
- [ ] `requirements.txt` atualizado
- [ ] Testes passando (`pytest tests/`)
- [ ] Notebook limpo e executado do zero (Kernel → Restart & Run All)
