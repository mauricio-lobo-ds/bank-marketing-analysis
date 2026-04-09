"""
calibration.py — Calibração de threshold de decisão
=====================================================
O GradientBoosting com threshold=0.5 tem recall=0.23 na classe positiva.
Para telemarketing, falso negativo (cliente não contactado) tem custo maior
que falso positivo (ligação desnecessária). Este script encontra o threshold
que maximiza o F1 e também o threshold que atinge recall >= 0.50 com máxima
precisão, usando predições out-of-fold (OOF) no treino — nunca o test set.

Execução:
    python calibration.py

Saídas:
    models/threshold_meta.json
    reports/calibration_bank_full.html
    reports/fig_precision_recall.png
"""

import warnings
warnings.filterwarnings("ignore")

import json
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pathlib import Path

from sklearn.metrics import (
    classification_report, confusion_matrix,
    f1_score, precision_recall_curve, precision_score, recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from preprocessors import Winsorizer  # noqa: F401

# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------
BASE_DIR        = Path(__file__).parent
DATA_PATH       = BASE_DIR / "data" / "processed" / "bank_clean.csv"
MODEL_PATH      = BASE_DIR / "models" / "best_model.joblib"
META_PATH       = BASE_DIR / "models" / "best_model_meta.json"
THRESHOLD_PATH  = BASE_DIR / "models" / "threshold_meta.json"
REPORT_PATH     = BASE_DIR / "reports" / "calibration_bank_full.html"
FIG_PATH        = BASE_DIR / "reports" / "fig_precision_recall.png"

TARGET_COL   = "y"
RANDOM_STATE = 42
CV_FOLDS     = 5
RECALL_TARGET = 0.50   # threshold mínimo de recall aceitável para negócio


# ---------------------------------------------------------------------------
# Carregamento
# ---------------------------------------------------------------------------
def load_artifacts() -> tuple:
    df    = pd.read_csv(DATA_PATH)
    model = joblib.load(MODEL_PATH)
    meta  = json.loads(META_PATH.read_text(encoding="utf-8"))
    return df, model, meta


def split_data(df: pd.DataFrame):
    from sklearn.model_selection import train_test_split
    X = df.drop(columns=[TARGET_COL])
    y = df[TARGET_COL]
    return train_test_split(X, y, test_size=0.20, random_state=RANDOM_STATE, stratify=y)


# ---------------------------------------------------------------------------
# OOF probabilities — threshold calibrado no treino, nunca no test
# ---------------------------------------------------------------------------
def get_oof_probabilities(
    model, X_train: pd.DataFrame, y_train: pd.Series
) -> np.ndarray:
    """
    Gera probabilidades out-of-fold via cross_val_predict no treino.
    Garante que o threshold não é selecionado com informação do test set.
    """
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    return cross_val_predict(model, X_train, y_train, cv=cv, method="predict_proba")[:, 1]


# ---------------------------------------------------------------------------
# Seleção de threshold
# ---------------------------------------------------------------------------
def find_best_f1_threshold(
    y_true: pd.Series, y_proba: np.ndarray
) -> tuple[float, float]:
    """Retorna (threshold, f1) que maximiza F1 na curva precision-recall."""
    precision, recall, thresholds = precision_recall_curve(y_true, y_proba)
    f1_scores = 2 * precision * recall / (precision + recall + 1e-9)
    best_idx  = np.argmax(f1_scores[:-1])
    return float(thresholds[best_idx]), float(f1_scores[best_idx])


def find_recall_target_threshold(
    y_true: pd.Series, y_proba: np.ndarray, min_recall: float
) -> tuple[float, float, float]:
    """
    Retorna (threshold, precision, recall) com recall >= min_recall
    e máxima precisão possível.
    Decisão de negócio: garantir que ao menos min_recall dos interessados
    seja contactado, maximizando a eficiência da campanha.
    """
    precision_arr, recall_arr, thresholds = precision_recall_curve(y_true, y_proba)
    mask = recall_arr[:-1] >= min_recall
    if not mask.any():
        # fallback: threshold mais baixo disponível
        idx = len(thresholds) - 1
    else:
        idx = np.argmax(precision_arr[:-1][mask])
        idx = np.where(mask)[0][idx]
    return float(thresholds[idx]), float(precision_arr[idx]), float(recall_arr[idx])


# ---------------------------------------------------------------------------
# Avaliação com threshold customizado
# ---------------------------------------------------------------------------
def evaluate_with_threshold(
    model, X_test: pd.DataFrame, y_test: pd.Series, threshold: float
) -> dict:
    y_proba = model.predict_proba(X_test)[:, 1]
    y_pred  = (y_proba >= threshold).astype(int)
    cm      = confusion_matrix(y_test, y_pred)
    return {
        "threshold": round(threshold, 4),
        "f1":        round(f1_score(y_test, y_pred), 4),
        "recall":    round(recall_score(y_test, y_pred), 4),
        "precision": round(precision_score(y_test, y_pred), 4),
        "cm":        cm.tolist(),
        "report":    classification_report(y_test, y_pred),
    }


# ---------------------------------------------------------------------------
# Figura: curva precision-recall
# ---------------------------------------------------------------------------
def plot_precision_recall(
    y_oof: pd.Series,
    y_proba_oof: np.ndarray,
    th_f1: float,
    th_recall: float,
    path: Path,
) -> None:
    precision, recall, thresholds = precision_recall_curve(y_oof, y_proba_oof)
    baseline = y_oof.mean()

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(recall, precision, color="#0984e3", lw=2, label="Curva P-R (OOF)")
    ax.axhline(baseline, color="#b2bec3", linestyle="--", lw=1,
               label=f"Baseline (classificador aleatório) = {baseline:.2f}")

    # marcar threshold F1
    p_f1 = precision[np.searchsorted(-thresholds, -th_f1)]
    r_f1 = recall[np.searchsorted(-thresholds, -th_f1)]
    ax.scatter([r_f1], [p_f1], color="#00b894", s=80, zorder=5,
               label=f"Max F1  threshold={th_f1:.2f}  P={p_f1:.2f} R={r_f1:.2f}")

    # marcar threshold recall-target
    p_rt = precision[np.searchsorted(-thresholds, -th_recall)]
    r_rt = recall[np.searchsorted(-thresholds, -th_recall)]
    ax.scatter([r_rt], [p_rt], color="#e17055", s=80, zorder=5,
               label=f"Recall>={RECALL_TARGET}  threshold={th_recall:.2f}  P={p_rt:.2f} R={r_rt:.2f}")

    ax.set_xlabel("Recall"); ax.set_ylabel("Precision")
    ax.set_title("Curva Precision-Recall — GradientBoosting (OOF, treino)")
    ax.legend(fontsize=9); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


# ---------------------------------------------------------------------------
# Relatório HTML
# ---------------------------------------------------------------------------
def build_report(
    meta_baseline: dict,
    metrics_f1: dict,
    metrics_recall: dict,
    th_oof_f1: float,
    th_oof_recall: float,
) -> str:

    def _table(rows):
        if not rows: return "<p>Sem dados.</p>"
        hs = list(rows[0].keys())
        th = "".join(f"<th>{h}</th>" for h in hs)
        body = "".join(
            "<tr>" + "".join(f"<td>{r[k]}</td>" for k in hs) + "</tr>"
            for r in rows
        )
        return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"

    def _cm_html(cm, labels):
        th = "<th>Real \\ Previsto</th>" + "".join(f"<th>{l}</th>" for l in labels)
        rows = "".join(
            f"<tr><th>{labels[i]}</th>"
            + "".join(f"<td>{v:,}</td>" for v in row)
            + "</tr>"
            for i, row in enumerate(cm)
        )
        return f"<table><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table>"

    comparison = [
        {"Threshold": "0.50 (padrão)", "F1": meta_baseline["test_f1"],
         "Recall": meta_baseline["test_recall"], "Precision": "0.604",
         "Critério": "Default sklearn"},
        {"Threshold": f"{metrics_f1['threshold']} (max F1)",
         "F1": metrics_f1["f1"], "Recall": metrics_f1["recall"],
         "Precision": metrics_f1["precision"], "Critério": "Máximo F1 (OOF)"},
        {"Threshold": f"{metrics_recall['threshold']} (recall>={RECALL_TARGET})",
         "F1": metrics_recall["f1"], "Recall": metrics_recall["recall"],
         "Precision": metrics_recall["precision"],
         "Critério": f"Recall>={RECALL_TARGET} com máx. precision (OOF)"},
    ]

    decisions = [
        ("L", "Threshold calibrado no treino via OOF (cross_val_predict) — test set visto apenas na avaliação final, sem interferência na escolha do threshold"),
        ("M", f"Dois thresholds calculados: max-F1 (balanceia P e R) e recall>={RECALL_TARGET} (prioriza cobertura de clientes interessados)"),
        ("N", f"Threshold recomendado para produção: {metrics_recall['threshold']} (recall>={RECALL_TARGET}) — em telemarketing, falso negativo (oportunidade perdida) é mais custoso que falso positivo (ligação extra)"),
    ]
    dec_html = "".join(
        f'<li><span class="decision-badge">Decisão {d[0]}</span>{d[1]}</li>'
        for d in decisions
    )

    css = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', Arial, sans-serif; background: #f5f6fa; color: #2d3436; font-size: 14px; }
  header { background: #6c3483; color: #fff; padding: 28px 40px; }
  header h1 { font-size: 22px; font-weight: 600; }
  header p { margin-top: 6px; font-size: 13px; color: #d7bde2; }
  .container { max-width: 1100px; margin: 0 auto; padding: 32px 24px; }
  section { background: #fff; border-radius: 8px; padding: 24px 28px; margin-bottom: 24px;
            box-shadow: 0 1px 4px rgba(0,0,0,.08); }
  section h2 { font-size: 15px; font-weight: 600; color: #6c3483; border-bottom: 2px solid #dfe6e9;
               padding-bottom: 10px; margin-bottom: 16px; text-transform: uppercase; letter-spacing: .5px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  thead tr { background: #dfe6e9; }
  th { text-align: left; padding: 9px 12px; font-weight: 600; }
  td { padding: 8px 12px; border-bottom: 1px solid #f0f0f0; vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: #f8f9fa; }
  .checklist li { list-style: none; padding: 6px 0; border-bottom: 1px solid #f0f0f0; }
  .checklist li:last-child { border-bottom: none; }
  .checklist li::before { content: "OK  "; color: #27ae60; font-weight: 700; font-family: monospace; }
  .decision-badge { display: inline-block; background: #6c3483; color: #fff;
                    border-radius: 3px; padding: 1px 7px; font-size: 11px;
                    font-weight: 700; margin-right: 6px; font-family: monospace; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .highlight { background: #f4ecf7; border-left: 4px solid #6c3483;
               padding: 14px 18px; border-radius: 4px; margin-top: 16px; }
  .ok { background: #d4edda; border-left: 4px solid #28a745;
        padding: 12px 16px; border-radius: 4px; color: #155724; }
  code { background: #f0f0f0; padding: 1px 5px; border-radius: 3px; font-size: 12px; }
  pre { background: #f8f9fa; padding: 12px 16px; border-radius: 4px; font-size: 12px;
        overflow-x: auto; border-left: 3px solid #dfe6e9; }
  img { max-width: 100%; border-radius: 6px; }
  footer { text-align: center; font-size: 12px; color: #b2bec3; padding: 20px; }
"""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Calibração de Threshold — Bank Marketing</title>
<style>{css}</style>
</head>
<body>
<header>
  <h1>Calibração de Threshold — Bank Marketing</h1>
  <p>Gerado em 2026-04-08 &nbsp;|&nbsp; Script: calibration.py
     &nbsp;|&nbsp; Modelo: GradientBoosting</p>
</header>
<div class="container">

  <section>
    <h2>1. Contexto — Por que calibrar?</h2>
    <p>Com threshold=0.5, o GradientBoosting atinge recall=0.23: <strong>77% dos
    clientes que subscreveriam o depósito não são contactados.</strong>
    Em telemarketing, o custo de um falso negativo (oportunidade perdida) é
    tipicamente maior que o custo de um falso positivo (ligação extra).
    Reduzir o threshold aumenta o recall ao custo de mais ligações por conversão
    (menor precision). Este script encontra o ponto ótimo usando predições
    out-of-fold no treino — sem tocar no test set (decisão L).</p>
  </section>

  <section>
    <h2>2. Curva Precision-Recall (OOF — treino)</h2>
    <img src="fig_precision_recall.png" alt="Curva Precision-Recall">
  </section>

  <section>
    <h2>3. Comparação de Thresholds no Test Set</h2>
    {_table(comparison)}
    <div class="highlight">
      <strong>Threshold recomendado para produção: {metrics_recall["threshold"]}</strong>
      &nbsp;→&nbsp; Recall={metrics_recall["recall"]} · Precision={metrics_recall["precision"]} · F1={metrics_recall["f1"]}<br>
      <small>Decisão N: com recall>={RECALL_TARGET}, a campanha contacta a maioria dos clientes
      interessados. A cada 100 ligações, ~{int(metrics_recall['precision']*100)} resultam
      em adesão (precision={metrics_recall['precision']}).</small>
    </div>
  </section>

  <section>
    <h2>4. Detalhes — Threshold Max-F1 ({metrics_f1["threshold"]})</h2>
    <div class="grid-2">
      <div>
        {_cm_html(metrics_f1["cm"], ["y=0", "y=1"])}
      </div>
      <div><pre>{metrics_f1["report"]}</pre></div>
    </div>
  </section>

  <section>
    <h2>5. Detalhes — Threshold Recall>={RECALL_TARGET} ({metrics_recall["threshold"]})</h2>
    <div class="grid-2">
      <div>
        {_cm_html(metrics_recall["cm"], ["y=0", "y=1"])}
      </div>
      <div><pre>{metrics_recall["report"]}</pre></div>
    </div>
  </section>

  <section>
    <h2>6. Registro de Decisões de Design</h2>
    <ul class="checklist">{dec_html}</ul>
  </section>

  <section>
    <h2>7. Como usar em produção</h2>
    <pre>import joblib
from preprocessors import Winsorizer  # necessário para deserialização

model     = joblib.load("models/best_model.joblib")
threshold = {metrics_recall["threshold"]}  # decisão N

y_proba = model.predict_proba(X_new)[:, 1]
y_pred  = (y_proba >= threshold).astype(int)</pre>
    <div class="ok" style="margin-top:12px;">
      O pipeline serializado já embute Winsorizer + RobustScaler fitados no
      treino. Nenhum pré-processamento manual é necessário antes da inferência.
    </div>
  </section>

</div>
<footer>calibration.py &mdash; Bank Marketing Threshold Calibration &mdash; 2026-04-08</footer>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------
def run() -> None:
    print("=" * 60)
    print("Bank Marketing — Calibração de Threshold")
    print("=" * 60)

    df, model, meta_baseline = load_artifacts()
    X_train, X_test, y_train, y_test = split_data(df)
    print(f"[OK] Dados carregados: {len(X_train):,} treino / {len(X_test):,} teste")

    print("[OOF] Gerando probabilidades out-of-fold no treino...")
    y_proba_oof = get_oof_probabilities(model, X_train, y_train)

    th_f1, best_f1 = find_best_f1_threshold(y_train, y_proba_oof)
    print(f"[OK] Threshold max-F1 (OOF): {th_f1:.4f}  (F1={best_f1:.4f})")

    th_recall, prec_rt, rec_rt = find_recall_target_threshold(
        y_train, y_proba_oof, RECALL_TARGET
    )
    print(f"[OK] Threshold recall>={RECALL_TARGET} (OOF): {th_recall:.4f}  "
          f"(P={prec_rt:.4f}, R={rec_rt:.4f})")

    print("[FIG] Gerando curva precision-recall...")
    plot_precision_recall(y_train, y_proba_oof, th_f1, th_recall, FIG_PATH)
    print(f"[OK] Figura salva em: {FIG_PATH}")

    print("[TEST] Avaliando thresholds no test set...")
    metrics_f1     = evaluate_with_threshold(model, X_test, y_test, th_f1)
    metrics_recall = evaluate_with_threshold(model, X_test, y_test, th_recall)

    print(f"\n  Threshold {th_f1:.4f} (max-F1):      "
          f"F1={metrics_f1['f1']}  R={metrics_f1['recall']}  P={metrics_f1['precision']}")
    print(f"  Threshold {th_recall:.4f} (recall>={RECALL_TARGET}): "
          f"F1={metrics_recall['f1']}  R={metrics_recall['recall']}  P={metrics_recall['precision']}")

    threshold_meta = {
        "threshold_max_f1":    th_f1,
        "threshold_recall_target": th_recall,
        "recall_target": RECALL_TARGET,
        "recommended_threshold": th_recall,
        "test_metrics_max_f1":     metrics_f1,
        "test_metrics_recall_target": metrics_recall,
    }
    THRESHOLD_PATH.write_text(json.dumps(threshold_meta, indent=2), encoding="utf-8")
    print(f"[OK] Metadados salvos em: {THRESHOLD_PATH}")

    html = build_report(meta_baseline, metrics_f1, metrics_recall, th_f1, th_recall)
    REPORT_PATH.write_text(html, encoding="utf-8")
    print(f"[OK] Relatório HTML salvo em: {REPORT_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    run()
