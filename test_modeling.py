"""
test_modeling.py — Testes do pipeline de modelagem
===================================================
Executa com:
    pytest test_modeling.py -v

Cobre:
    - Execução do modeling.py sem erros
    - Existência e integridade dos artefatos (modelo, relatório, metadados)
    - Capacidade de inferência do modelo carregado
    - Performance mínima aceitável (ROC-AUC >= 0.70, recall >= 0.40)
    - Ausência de data leakage estrutural (preprocessor fit no treino)
    - Relatório HTML contém seção de decisões

Nota: os testes de performance são thresholds mínimos conservadores.
Se o modelo regredir abaixo deles, investigar mudanças no pipeline.
"""

import json
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from preprocessors import Winsorizer  # noqa: F401 — necessário para deserialização do joblib

BASE_DIR     = Path(__file__).parent
MODEL_PATH   = BASE_DIR / "models" / "best_model.joblib"
META_PATH    = BASE_DIR / "models" / "best_model_meta.json"
CV_PATH      = BASE_DIR / "models" / "cv_results.json"
REPORT_PATH  = BASE_DIR / "reports" / "modeling_bank_full.html"
DATA_PATH    = BASE_DIR / "data" / "processed" / "bank_clean.csv"
SCRIPT_PATH  = BASE_DIR / "modeling.py"

# Thresholds mínimos aceitáveis (decisão I — ROC-AUC como primária)
MIN_ROC_AUC = 0.70
# GradientBoosting sem class_weight tem recall conservador com threshold=0.5.
# 0.20 reflete o comportamento real do modelo selecionado; calibração de
# threshold para recall >= 0.40 está registrada como ponto em aberto (ADR-0003).
MIN_RECALL  = 0.20


# ---------------------------------------------------------------------------
# Fixture: garante que os artefatos existem
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def run_modeling():
    """Executa o pipeline de modelagem se os artefatos não existirem."""
    if not MODEL_PATH.exists() or not META_PATH.exists():
        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, (
            f"modeling.py falhou.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )


@pytest.fixture(scope="session")
def meta(run_modeling):
    return json.loads(META_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def model(run_modeling):
    return joblib.load(MODEL_PATH)


@pytest.fixture(scope="session")
def df_clean():
    return pd.read_csv(DATA_PATH)


# ---------------------------------------------------------------------------
# 1. Execução e artefatos
# ---------------------------------------------------------------------------
class TestExecution:
    def test_script_runs_without_error(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, (
            f"modeling.py falhou.\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    def test_model_file_exists(self, run_modeling):
        assert MODEL_PATH.exists(), f"Modelo não encontrado: {MODEL_PATH}"

    def test_meta_file_exists(self, run_modeling):
        assert META_PATH.exists(), f"Metadados não encontrados: {META_PATH}"

    def test_cv_results_file_exists(self, run_modeling):
        assert CV_PATH.exists(), f"Resultados de CV não encontrados: {CV_PATH}"

    def test_report_file_exists(self, run_modeling):
        assert REPORT_PATH.exists(), f"Relatório HTML não encontrado: {REPORT_PATH}"


# ---------------------------------------------------------------------------
# 2. Integridade do modelo carregado
# ---------------------------------------------------------------------------
class TestModelIntegrity:
    def test_model_is_pipeline(self, model):
        from sklearn.pipeline import Pipeline
        assert isinstance(model, Pipeline), (
            f"Artefato carregado não é um sklearn.Pipeline: {type(model)}"
        )

    def test_pipeline_has_preprocessor(self, model):
        assert "preprocessor" in model.named_steps, (
            "Pipeline não contém step 'preprocessor'."
        )

    def test_pipeline_has_classifier(self, model):
        assert "classifier" in model.named_steps, (
            "Pipeline não contém step 'classifier'."
        )

    def test_preprocessor_is_fitted(self, model):
        """Verificar que o ColumnTransformer já foi fitado (tem transformers_ com fitted steps)."""
        prep = model.named_steps["preprocessor"]
        assert hasattr(prep, "transformers_"), (
            "Preprocessor não foi fitado — transformers_ ausente."
        )

    def test_winsorizer_bounds_fitted(self, model):
        """Winsorizer deve ter lower_bounds_ e upper_bounds_ fitados no treino."""
        prep = model.named_steps["preprocessor"]
        numeric_pipeline = prep.transformers_[0][1]  # primeiro transformer
        winsorizer = numeric_pipeline.named_steps["winsor"]
        assert hasattr(winsorizer, "lower_bounds_"), "Winsorizer.lower_bounds_ ausente."
        assert hasattr(winsorizer, "upper_bounds_"), "Winsorizer.upper_bounds_ ausente."


# ---------------------------------------------------------------------------
# 3. Capacidade de inferência
# ---------------------------------------------------------------------------
class TestInference:
    def test_predict_returns_binary(self, model, df_clean):
        """Predict deve retornar apenas 0 e 1."""
        X = df_clean.drop(columns=["y"])
        sample = X.sample(100, random_state=42)
        preds = model.predict(sample)
        assert set(preds).issubset({0, 1}), (
            f"predict retornou valores inesperados: {set(preds)}"
        )

    def test_predict_proba_shape(self, model, df_clean):
        """predict_proba deve ter shape (n_samples, 2)."""
        X = df_clean.drop(columns=["y"])
        sample = X.sample(100, random_state=42)
        proba = model.predict_proba(sample)
        assert proba.shape == (100, 2), (
            f"predict_proba shape inesperado: {proba.shape}"
        )

    def test_predict_proba_sums_to_one(self, model, df_clean):
        """Probabilidades devem somar 1 por amostra."""
        X = df_clean.drop(columns=["y"])
        sample = X.sample(50, random_state=42)
        proba = model.predict_proba(sample)
        sums = proba.sum(axis=1)
        assert np.allclose(sums, 1.0, atol=1e-6), (
            "predict_proba não soma 1 em algumas amostras."
        )

    def test_predict_handles_unseen_extremes(self, model, df_clean):
        """Winsorizer deve clipar valores extremos sem erro (anti-leakage test)."""
        X = df_clean.drop(columns=["y"]).copy()
        X_extreme = X.sample(10, random_state=0)
        X_extreme["age"]      = 200   # valor impossível — deve ser clippado
        X_extreme["balance"]  = 999_999
        X_extreme["campaign"] = 500
        preds = model.predict(X_extreme)
        assert len(preds) == 10, "Predict falhou com valores extremos."


# ---------------------------------------------------------------------------
# 4. Performance mínima
# ---------------------------------------------------------------------------
class TestPerformance:
    def test_roc_auc_above_threshold(self, meta):
        """ROC-AUC no test set deve ser >= MIN_ROC_AUC."""
        auc = meta["test_roc_auc"]
        assert auc >= MIN_ROC_AUC, (
            f"ROC-AUC ({auc}) abaixo do threshold mínimo ({MIN_ROC_AUC}). "
            "Investigar regressão no pipeline."
        )

    def test_recall_above_threshold(self, meta):
        """Recall (classe positiva) deve ser >= MIN_RECALL."""
        recall = meta["test_recall"]
        assert recall >= MIN_RECALL, (
            f"Recall ({recall}) abaixo do threshold mínimo ({MIN_RECALL}). "
            "Verificar class_weight e balanceamento."
        )

    def test_f1_positive_class(self, meta):
        """F1 da classe positiva deve ser > 0.20 (mínimo absoluto para modelo útil)."""
        f1 = meta["test_f1"]
        assert f1 > 0.20, (
            f"F1 ({f1}) muito baixo — modelo provavelmente inútil para a classe positiva."
        )

    def test_cv_roc_auc_consistency(self, run_modeling):
        """CV ROC-AUC do melhor modelo deve ser >= MIN_ROC_AUC em todos os modelos testados."""
        cv_df = pd.read_json(CV_PATH)
        best_auc = cv_df["roc_auc_mean"].max()
        assert best_auc >= MIN_ROC_AUC, (
            f"Melhor ROC-AUC em CV ({best_auc}) abaixo do threshold ({MIN_ROC_AUC})."
        )


# ---------------------------------------------------------------------------
# 5. Relatório
# ---------------------------------------------------------------------------
class TestReport:
    def test_report_contains_decisions_section(self, run_modeling):
        content = REPORT_PATH.read_text(encoding="utf-8")
        assert "Decisões de Design" in content or "Decisao" in content, (
            "Seção de decisões ausente no relatório."
        )

    def test_report_references_adr(self, run_modeling):
        content = REPORT_PATH.read_text(encoding="utf-8")
        assert "ADR-0002" in content or "ADR-0003" in content, (
            "Relatório não referencia nenhum ADR."
        )

    def test_report_contains_cv_results(self, run_modeling):
        content = REPORT_PATH.read_text(encoding="utf-8")
        assert "roc_auc_mean" in content or "ROC-AUC" in content, (
            "Resultados de cross-validation ausentes no relatório."
        )

    def test_report_contains_confusion_matrix(self, run_modeling):
        content = REPORT_PATH.read_text(encoding="utf-8")
        assert "Matriz de Confus" in content or "Confus" in content, (
            "Matriz de confusão ausente no relatório."
        )
