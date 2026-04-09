"""
preprocessors.py — Transformadores customizados do pipeline de pré-processamento
=================================================================================
Módulo separado de modeling.py para garantir que a classe Winsorizer seja
serializável pelo joblib/pickle: o pickle registra o caminho do módulo
(preprocessors.Winsorizer), não __main__, permitindo deserializar o modelo
a partir de qualquer contexto (testes, inferência em produção, notebooks).
"""

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin


class Winsorizer(BaseEstimator, TransformerMixin):
    """
    Aplica capping nos percentis p_lower e p_upper calculados no treino.
    Fit exclusivo no X_train garante ausência de leakage do test set (ADR-0002).

    Parâmetros
    ----------
    lower : float, default=0.01
        Percentil inferior (ex: 0.01 = p1)
    upper : float, default=0.99
        Percentil superior (ex: 0.99 = p99)
    """

    def __init__(self, lower: float = 0.01, upper: float = 0.99):
        self.lower = lower
        self.upper = upper

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lower_bounds_ = np.percentile(X, self.lower * 100, axis=0)
        self.upper_bounds_ = np.percentile(X, self.upper * 100, axis=0)
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=float)
        return np.clip(X, self.lower_bounds_, self.upper_bounds_)
