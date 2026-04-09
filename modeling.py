"""
modeling.py — Bank Marketing: Pipeline de Modelagem
====================================================
Compara LogisticRegression, RandomForest e GradientBoosting em pipeline
sklearn com pré-processamento fit exclusivamente nos dados de treino.
Decisões arquiteturais registradas no relatório HTML e em ADR-0003.

Execução:
    python modeling.py

Saídas:
    models/best_model.joblib
    reports/modeling_bank_full.html
"""

import warnings
warnings.filterwarnings("ignore")

import json
import joblib
import numpy as np
import pandas as pd
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    classification_report, confusion_matrix,
    f1_score, precision_score, recall_score, roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler

from preprocessors import Winsorizer  # módulo separado para serialização correta do joblib

# ---------------------------------------------------------------------------
# Constantes — decisões explícitas
# ---------------------------------------------------------------------------
BASE_DIR     = Path(__file__).parent
DATA_PATH    = BASE_DIR / "data" / "processed" / "bank_clean.csv"
MODEL_PATH   = BASE_DIR / "models" / "best_model.joblib"
REPORT_PATH  = BASE_DIR / "reports" / "modeling_bank_full.html"
MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

TARGET_COL   = "y"
NUMERIC_COLS = ["age", "balance", "campaign", "previous", "day"]
TEST_SIZE    = 0.20   # decisão G
RANDOM_STATE = 42
CV_FOLDS     = 5      # decisão G


# ---------------------------------------------------------------------------
# Carregamento e split
# ---------------------------------------------------------------------------
def load_data(path: Path) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    df = pd.read_csv(path)
    X = df.drop(columns=[TARGET_COL])
    y = df[TARGET_COL]
    return X, y, list(X.columns)


def split_data(
    X: pd.DataFrame, y: pd.Series
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Stratified split 80/20 para preservar proporção do target desbalanceado."""
    return train_test_split(
        X, y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,  # decisão G
    )


# ---------------------------------------------------------------------------
# Pré-processador: Winsorizer → RobustScaler nos numéricos
# ---------------------------------------------------------------------------
def build_preprocessor(numeric_cols: list[str]) -> ColumnTransformer:
    """
    ColumnTransformer:
      - numeric_cols: Winsorizer(p1/p99) → RobustScaler (decisão H)
      - demais colunas: passthrough (já encodadas no wrangling)
    """
    numeric_pipeline = Pipeline([
        ("winsor", Winsorizer(lower=0.01, upper=0.99)),
        ("scaler", RobustScaler()),
    ])
    return ColumnTransformer(
        transformers=[("numeric", numeric_pipeline, numeric_cols)],
        remainder="passthrough",
    )


# ---------------------------------------------------------------------------
# Classificadores
# ---------------------------------------------------------------------------
def get_classifiers() -> dict:
    """
    Três classificadores candidatos.
    LR e RF: class_weight='balanced' (decisão E/H).
    GBM: sem class_weight nativo — usa scale implícita via n_estimators/learning_rate;
         ponto de atenção documentado no relatório (ver decisão I).
    """
    return {
        "LogisticRegression": LogisticRegression(
            C=0.1, class_weight="balanced",
            max_iter=1000, solver="lbfgs", random_state=RANDOM_STATE,
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=200, class_weight="balanced",
            random_state=RANDOM_STATE, n_jobs=-1,
        ),
        "GradientBoosting": GradientBoostingClassifier(
            n_estimators=200, learning_rate=0.05,
            max_depth=4, subsample=0.8, random_state=RANDOM_STATE,
        ),
    }


def build_full_pipeline(preprocessor: ColumnTransformer, clf) -> Pipeline:
    return Pipeline([("preprocessor", preprocessor), ("classifier", clf)])


# ---------------------------------------------------------------------------
# Cross-validation
# ---------------------------------------------------------------------------
def run_cross_validation(
    pipelines: dict, X_train: pd.DataFrame, y_train: pd.Series
) -> pd.DataFrame:
    """
    StratifiedKFold 5-fold (decisão G): garante representação proporcional
    da classe minoritária em cada fold.
    Métrica primária: ROC-AUC (decisão I).
    """
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    scoring = {
        "roc_auc":   "roc_auc",
        "f1":        "f1",
        "recall":    "recall",
        "precision": "precision",
    }
    rows = []
    for name, pipeline in pipelines.items():
        print(f"  [{name}] cross-validating...")
        scores = cross_validate(pipeline, X_train, y_train, cv=cv, scoring=scoring)
        rows.append({
            "modelo": name,
            "roc_auc_mean": round(scores["test_roc_auc"].mean(), 4),
            "roc_auc_std":  round(scores["test_roc_auc"].std(),  4),
            "f1_mean":      round(scores["test_f1"].mean(),      4),
            "recall_mean":  round(scores["test_recall"].mean(),  4),
            "precision_mean": round(scores["test_precision"].mean(), 4),
        })
    return pd.DataFrame(rows).sort_values("roc_auc_mean", ascending=False)


# ---------------------------------------------------------------------------
# Treino final e avaliação no test set
# ---------------------------------------------------------------------------
def train_final_model(pipeline: Pipeline, X_train, y_train) -> Pipeline:
    pipeline.fit(X_train, y_train)
    return pipeline


def evaluate_test(
    pipeline: Pipeline, X_test: pd.DataFrame, y_test: pd.Series
) -> dict:
    y_pred  = pipeline.predict(X_test)
    y_proba = pipeline.predict_proba(X_test)[:, 1]
    cm      = confusion_matrix(y_test, y_pred)
    return {
        "roc_auc":   round(roc_auc_score(y_test, y_proba), 4),
        "f1":        round(f1_score(y_test, y_pred), 4),
        "recall":    round(recall_score(y_test, y_pred), 4),
        "precision": round(precision_score(y_test, y_pred), 4),
        "cm": cm.tolist(),
        "report": classification_report(y_test, y_pred),
    }


# ---------------------------------------------------------------------------
# Feature importances
# ---------------------------------------------------------------------------
def get_feature_importances(
    pipeline: Pipeline, feature_names: list[str], top_n: int = 20
) -> pd.DataFrame | None:
    """Extrai importâncias para RF/GBM (feature_importances_) ou LR (coef_)."""
    clf = pipeline.named_steps["classifier"]
    prep = pipeline.named_steps["preprocessor"]

    # reconstruir nomes após ColumnTransformer
    try:
        out_names = prep.get_feature_names_out()
        out_names = [n.split("__", 1)[-1] for n in out_names]
    except Exception:
        out_names = feature_names

    if hasattr(clf, "feature_importances_"):
        importances = clf.feature_importances_
    elif hasattr(clf, "coef_"):
        importances = np.abs(clf.coef_[0])
    else:
        return None

    df = pd.DataFrame({"feature": out_names, "importance": importances})
    return df.sort_values("importance", ascending=False).head(top_n).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Persistência do modelo
# ---------------------------------------------------------------------------
def save_model(pipeline: Pipeline, path: Path) -> None:
    joblib.dump(pipeline, path)
    print(f"[OK] Modelo salvo em: {path}")


# ---------------------------------------------------------------------------
# Geração do relatório HTML
# ---------------------------------------------------------------------------
def _table(rows: list[dict]) -> str:
    if not rows:
        return "<p>Sem dados.</p>"
    headers = list(rows[0].keys())
    th   = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{r[k]}</td>" for k in headers) + "</tr>"
        for r in rows
    )
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def _cm_html(cm: list, labels: list[str]) -> str:
    rows = []
    for i, row in enumerate(cm):
        cells = "".join(f"<td>{v:,}</td>" for v in row)
        rows.append(f"<tr><th>{labels[i]}</th>{cells}</tr>")
    th = "<th>Real \\ Previsto</th>" + "".join(f"<th>{l}</th>" for l in labels)
    return (
        f"<table><thead><tr>{th}</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _decisions_section(best_model_name: str) -> str:
    decisions = [
        ("E", "class_weight='balanced' para LR e RF — sem SMOTE (aplicado diretamente no classificador, sem risco de leakage de oversampling no CV)"),
        ("F", "Winsorizer + RobustScaler dentro do sklearn.Pipeline — fit exclusivo no X_train (ADR-0002)"),
        ("G", "StratifiedKFold 5-fold + stratify no train_test_split — garante proporção da classe minoritária em todos os folds"),
        ("H", "Winsorização p1/p99 aplicada a todos os NUMERIC_COLS (age, balance, campaign, previous, day) — mais conservador que selecionar colunas manualmente"),
        ("I", "ROC-AUC como métrica primária de seleção — robusta a threshold e a desbalanceamento; recall da classe positiva como métrica secundária de monitoramento"),
        ("J", "day tratado como numérico contínuo e escalado com RobustScaler — tratamento cíclico (sin/cos) avaliado como melhoria futura"),
        ("K", f"Modelo selecionado: {best_model_name} — maior roc_auc_mean no cross-validation (ver tabela de resultados)"),
    ]
    items = "".join(
        f'<li><span class="decision-badge">Decisão {d[0]}</span>{d[1]}</li>'
        for d in decisions
    )
    return f'<ul class="checklist">{items}</ul>'


def build_report(
    cv_results: pd.DataFrame,
    test_metrics: dict,
    best_model_name: str,
    importances_df: pd.DataFrame | None,
    split_info: dict,
) -> str:
    cv_rows = cv_results.to_dict("records")
    for r in cv_rows:
        r["modelo"] = (
            f'<strong>{r["modelo"]}</strong>'
            if r["modelo"] == best_model_name
            else r["modelo"]
        )

    test_rows = [
        {"Métrica": "ROC-AUC",   "Valor": test_metrics["roc_auc"]},
        {"Métrica": "F1 (y=1)",  "Valor": test_metrics["f1"]},
        {"Métrica": "Recall (y=1)",    "Valor": test_metrics["recall"]},
        {"Métrica": "Precision (y=1)", "Valor": test_metrics["precision"]},
    ]

    imp_html = ""
    if importances_df is not None:
        imp_rows = importances_df.rename(
            columns={"feature": "Feature", "importance": "Importância"}
        ).to_dict("records")
        imp_html = _table(imp_rows)
    else:
        imp_html = "<p>Feature importances não disponíveis para este modelo.</p>"

    cm_html = _cm_html(test_metrics["cm"], ["y=0", "y=1"])
    decisions_html = _decisions_section(best_model_name)

    css = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', Arial, sans-serif; background: #f5f6fa; color: #2d3436; font-size: 14px; }
  header { background: #1a3a5c; color: #fff; padding: 28px 40px; }
  header h1 { font-size: 22px; font-weight: 600; }
  header p { margin-top: 6px; font-size: 13px; color: #b2bec3; }
  .container { max-width: 1100px; margin: 0 auto; padding: 32px 24px; }
  section { background: #fff; border-radius: 8px; padding: 24px 28px; margin-bottom: 24px;
            box-shadow: 0 1px 4px rgba(0,0,0,.08); }
  section h2 { font-size: 15px; font-weight: 600; color: #1a3a5c; border-bottom: 2px solid #dfe6e9;
               padding-bottom: 10px; margin-bottom: 16px; text-transform: uppercase; letter-spacing: .5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  thead tr { background: #dfe6e9; }
  th { text-align: left; padding: 9px 12px; font-weight: 600; color: #2d3436; }
  td { padding: 8px 12px; border-bottom: 1px solid #f0f0f0; vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: #f8f9fa; }
  .checklist li { list-style: none; padding: 6px 0; border-bottom: 1px solid #f0f0f0; }
  .checklist li:last-child { border-bottom: none; }
  .checklist li::before { content: "OK  "; color: #27ae60; font-weight: 700; font-family: monospace; }
  .decision-badge { display: inline-block; background: #1a3a5c; color: #fff;
                    border-radius: 3px; padding: 1px 7px; font-size: 11px;
                    font-weight: 700; margin-right: 6px; font-family: monospace; }
  .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .metric { background: #f8f9fa; border-radius: 6px; padding: 14px 18px; text-align: center; }
  .metric .val { font-size: 28px; font-weight: 700; color: #1a3a5c; }
  .metric .lbl { font-size: 11px; color: #636e72; margin-top: 4px; text-transform: uppercase; }
  .info { background: #d1ecf1; border-left: 4px solid #17a2b8; padding: 12px 16px;
          border-radius: 4px; color: #0c5460; margin-top: 12px; font-size: 13px; }
  .ok { background: #d4edda; border-left: 4px solid #28a745; padding: 12px 16px;
        border-radius: 4px; color: #155724; }
  code { background: #f0f0f0; padding: 1px 5px; border-radius: 3px; font-size: 12px; }
  pre { background: #f8f9fa; padding: 12px 16px; border-radius: 4px; font-size: 12px;
        overflow-x: auto; border-left: 3px solid #dfe6e9; }
  footer { text-align: center; font-size: 12px; color: #b2bec3; padding: 20px; }
"""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Modeling Report — Bank Marketing</title>
<style>{css}</style>
</head>
<body>
<header>
  <h1>Modeling Report — Bank Marketing Dataset</h1>
  <p>Gerado em 2026-04-08 &nbsp;|&nbsp; Script: modeling.py
     &nbsp;|&nbsp; Input: bank_clean.csv
     &nbsp;|&nbsp; Modelo selecionado: <strong>{best_model_name}</strong></p>
</header>
<div class="container">

  <section>
    <h2>1. Configuração do Experimento</h2>
    <div class="grid-3">
      <div class="metric">
        <div class="val">{split_info['n_train']:,}</div>
        <div class="lbl">Amostras de treino</div>
      </div>
      <div class="metric">
        <div class="val">{split_info['n_test']:,}</div>
        <div class="lbl">Amostras de teste</div>
      </div>
      <div class="metric">
        <div class="val">{CV_FOLDS}-fold</div>
        <div class="lbl">StratifiedKFold CV</div>
      </div>
    </div>
    <div class="info" style="margin-top:16px;">
      Split estratificado ({int((1-TEST_SIZE)*100)}/{int(TEST_SIZE*100)}).
      Positivos no treino: {split_info['pos_train_pct']}% &nbsp;|&nbsp;
      Positivos no teste: {split_info['pos_test_pct']}%
    </div>
  </section>

  <section>
    <h2>2. Comparação Cross-Validation ({CV_FOLDS}-fold, StratifiedKFold)</h2>
    <p style="margin-bottom:12px;font-size:12px;color:#636e72;">
      Métrica primária: <strong>roc_auc_mean</strong> (decisão I).
      Modelo selecionado destacado em negrito.
    </p>
    {_table(cv_rows)}
  </section>

  <section>
    <h2>3. Avaliação no Test Set — {best_model_name}</h2>
    <div class="grid-2" style="margin-bottom:20px;">
      <div>
        <p style="font-weight:600;margin-bottom:8px;">Métricas</p>
        {_table(test_rows)}
      </div>
      <div>
        <p style="font-weight:600;margin-bottom:8px;">Matriz de Confusão</p>
        {cm_html}
        <p style="margin-top:8px;font-size:12px;color:#636e72;">
          Linhas = classes reais &nbsp;|&nbsp; Colunas = classes previstas
        </p>
      </div>
    </div>
    <pre>{test_metrics["report"]}</pre>
  </section>

  <section>
    <h2>4. Feature Importances — Top 20</h2>
    {imp_html}
  </section>

  <section>
    <h2>5. Registro de Decisões de Design</h2>
    <p style="margin-bottom:14px;font-size:13px;color:#636e72;">
      Decisões tomadas nesta etapa de modelagem, complementando as decisões
      de wrangling (A–F). Referência cruzada: ADR-0002 (scaling), ADR-0003 (seleção de modelo).
    </p>
    {decisions_html}
  </section>

  <section>
    <h2>6. Pontos em Aberto para Revisão</h2>
    <ul>
      <li>GradientBoosting não suporta <code>class_weight</code> nativamente — avalie
          <code>HistGradientBoostingClassifier</code> (sklearn ≥ 1.2) ou
          <code>sample_weight</code> customizado se quiser explorar mais.</li>
      <li>Threshold de decisão fixo em 0.5: com desbalanceamento 88/12 pode ser subótimo.
          Considere calibração de threshold via curva precision-recall.</li>
      <li>Hyperparameter tuning não realizado: <code>GridSearchCV</code> ou
          <code>Optuna</code> podem melhorar o modelo selecionado.</li>
      <li>day como numérico contínuo (decisão J): avaliar encoding cíclico
          (sin/cos) em próxima iteração.</li>
      <li><code>education</code> com unknown=0: verificar se o coeficiente/importância
          de education é significativo e se o encoding ordinal é adequado.</li>
      <li>Modelo salvo em <code>models/best_model.joblib</code> —
          incluir o pipeline completo (preprocessor + classifier) garante que
          inferência em produção aplique o mesmo pré-processamento.</li>
    </ul>
  </section>

</div>
<footer>modeling.py &mdash; Bank Marketing Modeling Pipeline &mdash; 2026-04-08</footer>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------
def run() -> None:
    print("=" * 60)
    print("Bank Marketing — Pipeline de Modelagem")
    print("=" * 60)

    X, y, feature_names = load_data(DATA_PATH)
    print(f"[OK] Dataset: {X.shape[0]:,} linhas x {X.shape[1]} features")

    X_train, X_test, y_train, y_test = split_data(X, y)
    split_info = {
        "n_train": len(X_train),
        "n_test":  len(X_test),
        "pos_train_pct": round(y_train.mean() * 100, 1),
        "pos_test_pct":  round(y_test.mean() * 100, 1),
    }
    print(f"[OK] Split: {len(X_train):,} treino / {len(X_test):,} teste (stratified)")

    preprocessor = build_preprocessor(NUMERIC_COLS)
    classifiers   = get_classifiers()
    pipelines = {
        name: build_full_pipeline(build_preprocessor(NUMERIC_COLS), clf)
        for name, clf in classifiers.items()
    }

    print("\n[CV] Cross-validation 5-fold (StratifiedKFold)...")
    cv_results = run_cross_validation(pipelines, X_train, y_train)
    print("\n" + cv_results.to_string(index=False))

    best_name = cv_results.iloc[0]["modelo"]
    print(f"\n[OK] Melhor modelo: {best_name}")

    best_pipeline = pipelines[best_name]
    best_pipeline = train_final_model(best_pipeline, X_train, y_train)
    print("[OK] Modelo final treinado.")

    test_metrics = evaluate_test(best_pipeline, X_test, y_test)
    print(f"\n[TEST] ROC-AUC={test_metrics['roc_auc']} | "
          f"F1={test_metrics['f1']} | "
          f"Recall={test_metrics['recall']} | "
          f"Precision={test_metrics['precision']}")
    print(test_metrics["report"])

    importances = get_feature_importances(best_pipeline, feature_names)

    save_model(best_pipeline, MODEL_PATH)

    html = build_report(
        cv_results=cv_results,
        test_metrics=test_metrics,
        best_model_name=best_name,
        importances_df=importances,
        split_info=split_info,
    )
    REPORT_PATH.write_text(html, encoding="utf-8")
    print(f"[OK] Relatório HTML salvo em: {REPORT_PATH}")
    print("=" * 60)

    # Persistir resultados para uso nos testes
    results_path = BASE_DIR / "models" / "cv_results.json"
    cv_results.to_json(results_path, orient="records", indent=2)
    meta = {
        "best_model": best_name,
        "test_roc_auc": test_metrics["roc_auc"],
        "test_f1": test_metrics["f1"],
        "test_recall": test_metrics["recall"],
    }
    (BASE_DIR / "models" / "best_model_meta.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    run()
