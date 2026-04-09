# ADR-0003 — Seleção de modelo de classificação para Bank Marketing

**Data:** 2026-04-08
**Status:** Aceita
**Contexto do projeto:** Bank Marketing — pipeline de modelagem (modeling.py)

---

## Contexto

Com o dataset limpo (`bank_clean.csv`) e o pipeline de pré-processamento
corretamente isolado dentro do `sklearn.Pipeline` (ver ADR-0002), a próxima
decisão é quais modelos comparar, qual métrica usar para seleção e como
lidar com o desbalanceamento severo (~88% classe 0 / ~12% classe 1).

Três dimensões de decisão precisam ser formalizadas:

1. **Conjunto de modelos candidatos** — quais algoritmos comparar
2. **Estratégia de validação** — como estimar performance de forma honesta
3. **Métrica de seleção** — qual critério usar para escolher o vencedor

## Opções consideradas

### Dimensão 1 — Conjunto de modelos

**Opção 1A — Apenas modelos interpretáveis (Logistic Regression)**
- Prós: Alta interpretabilidade, coeficientes explicam decisões, rápido
- Contras: Assume linearidade na fronteira de decisão; pode sub-performar

**Opção 1B — Três modelos: LR + RandomForest + GradientBoosting**
- Cobre o espectro linear-ensemble-boosting
- Prós: Comparação objetiva; sem bias de escolha a priori
- Contras: Mais tempo de execução; GBM não suporta `class_weight` nativamente

**Opção 1C — XGBoost / LightGBM como único modelo**
- Prós: State-of-the-art em dados tabulares
- Contras: Dependência externa; mais difícil de debugar; fora do escopo atual

**Escolhida: Opção 1B** — permite comparação baseada em dados sem depender de
pacotes externos além do scikit-learn já presente no projeto.

---

### Dimensão 2 — Estratégia de validação

**Opção 2A — Holdout simples (train_test_split)**
- Prós: Rápido
- Contras: Alta variância na estimativa de performance; não adequado para
  dataset com desbalanceamento

**Opção 2B — StratifiedKFold 5-fold CV**
- Prós: Estimativa mais estável; cada fold preserva a proporção da classe
  minoritária; padrão para datasets desbalanceados
- Contras: ~5x mais tempo de treino

**Opção 2C — RepeatedStratifiedKFold**
- Prós: Ainda mais estável
- Contras: ~10-15x mais tempo; ganho marginal dado o tamanho do dataset (45k)

**Escolhida: Opção 2B** — StratifiedKFold 5-fold + `stratify` no split final.
Dataset de 45k registros é suficiente para obter estimativas estáveis com 5 folds.

---

### Dimensão 3 — Métrica de seleção

**Opção 3A — Accuracy**
- Inapropriada: com 88% da classe 0, um modelo que prediz sempre 0 tem 88% de accuracy

**Opção 3B — F1 (classe positiva)**
- Prós: Equilibra precision e recall da classe de interesse
- Contras: Dependente do threshold (0.5 por padrão); não captura ranking probabilístico

**Opção 3C — ROC-AUC**
- Prós: Independente de threshold; mede capacidade de ranqueamento; robusta ao desbalanceamento
- Contras: Não mede diretamente o impacto operacional (custo de falso negativo vs falso positivo)

**Opção 3D — Average Precision (PR-AUC)**
- Prós: Mais sensível a performance na classe minoritária que ROC-AUC
- Contras: Mais difícil de interpretar para stakeholders

**Escolhida: Opção 3C — ROC-AUC como primária**, com recall da classe positiva
como métrica de monitoramento secundária. A escolha de ROC-AUC reflete que,
neste momento, ainda não há especificação do custo relativo entre falso positivo
(ligação desnecessária) e falso negativo (oportunidade perdida). Quando esse
custo for definido pelo negócio, a métrica primária deve ser revisada.

---

## Decisão

1. **Modelos comparados:** LogisticRegression, RandomForest, GradientBoosting
2. **Validação:** StratifiedKFold 5-fold + stratify no split final (80/20)
3. **Seleção:** maior `roc_auc_mean` no cross-validation
4. **Desbalanceamento:** `class_weight='balanced'` em LR e RF; GBM sem
   class_weight nativo (documentado como ponto de atenção)

O modelo selecionado é treinado no dataset de treino completo e avaliado
uma única vez no test set. O modelo e seus metadados são persistidos em
`models/best_model.joblib` e `models/best_model_meta.json`.

## Consequências

**Positivas:**
- Seleção baseada em dados, não em preferência algorítmica
- StratifiedKFold garante estimativas de performance honestas com classe minoritária
- Pipeline serializável: preprocessor + classifier em um único artefato deployável
- Thresholds mínimos de performance definidos em `test_modeling.py` detectam regressões

**Negativas / trade-offs:**
- GradientBoosting não usa `class_weight` — pode ser desfavorecido na comparação
  com LR/RF em datasets desbalanceados; resultado deve ser interpretado com cautela
- Threshold de decisão fixo em 0.5: subótimo dado o desbalanceamento;
  calibração de threshold deve ser feita na próxima iteração
- Sem hyperparameter tuning: modelos usam defaults razoáveis, não otimizados

**Neutras / pontos de atenção:**
- `day` tratado como numérico contínuo (escalado com RobustScaler); encoding
  cíclico pode ser avaliado em iterações futuras
- Resultados de CV persistidos em `models/cv_results.json` para rastreabilidade
- Relatório HTML `reports/modeling_bank_full.html` documenta todas as decisões
  desta etapa com referência cruzada a ADR-0002

## Revisão futura

- Revisar métrica primária quando o negócio definir o custo de falso negativo
  vs falso positivo para esta campanha de telemarketing
- Avaliar calibração de threshold (curva precision-recall) para maximizar
  recall da classe positiva dado um nível aceitável de precision
- Considerar XGBoost/LightGBM se ROC-AUC do melhor modelo ficar abaixo de 0.80
- Reavaliar GradientBoosting com `sample_weight` customizado baseado em
  `class_weight='balanced'` para comparação justa
