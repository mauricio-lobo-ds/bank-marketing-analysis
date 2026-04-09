"""
Testes de qualidade de dados para o dataset bank-full.csv.
Funcionam como contrato do dataset: detectam mudancas inesperadas
em producao ou novas cargas de dados.

Execucao:
    venv/Scripts/pytest test_data_quality.py -v

Dependencias: pytest, pandas, numpy (ja instaladas no venv)
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path

# ---------------------------------------------------------------------------
# Fixture: carrega o dataset uma vez para todos os testes
# ---------------------------------------------------------------------------
DATA_PATH = Path("C:/Users/mmleite/Documents/MyCodes/MyClaudeTest/data/bank-full.csv")


@pytest.fixture(scope="session")
def df():
    assert DATA_PATH.exists(), f"Arquivo nao encontrado: {DATA_PATH}"
    return pd.read_csv(DATA_PATH, sep=";")


# ---------------------------------------------------------------------------
# 1. SCHEMA — colunas esperadas e tipos corretos
# ---------------------------------------------------------------------------
EXPECTED_COLUMNS = [
    "age", "job", "marital", "education", "default",
    "balance", "housing", "loan", "contact", "day",
    "month", "duration", "campaign", "pdays", "previous",
    "poutcome", "y",
]

EXPECTED_DTYPES = {
    "age":      "int64",
    "balance":  "int64",
    "day":      "int64",
    "duration": "int64",
    "campaign": "int64",
    "pdays":    "int64",
    "previous": "int64",
    "job":      "object",
    "marital":  "object",
    "education": "object",
    "default":  "object",
    "housing":  "object",
    "loan":     "object",
    "contact":  "object",
    "month":    "object",
    "poutcome": "object",
    "y":        "object",
}


class TestSchema:
    def test_all_expected_columns_present(self, df):
        """Todas as 17 colunas esperadas devem estar presentes."""
        missing = set(EXPECTED_COLUMNS) - set(df.columns)
        assert not missing, f"Colunas ausentes: {missing}"

    def test_no_unexpected_columns(self, df):
        """Nenhuma coluna extra inesperada deve aparecer."""
        extra = set(df.columns) - set(EXPECTED_COLUMNS)
        assert not extra, f"Colunas inesperadas: {extra}"

    def test_column_dtypes(self, df):
        """Tipos de dados devem ser os observados na EDA."""
        for col, expected_dtype in EXPECTED_DTYPES.items():
            actual = str(df[col].dtype)
            assert actual == expected_dtype, (
                f"Coluna '{col}': dtype esperado '{expected_dtype}', "
                f"encontrado '{actual}'"
            )

    def test_minimum_row_count(self, df):
        """Dataset deve ter ao menos 1.000 registros (protecao contra carga vazia)."""
        assert len(df) >= 1_000, f"Dataset com poucos registros: {len(df)}"


# ---------------------------------------------------------------------------
# 2. RANGES — valores numericos dentro dos limites observados na EDA
# ---------------------------------------------------------------------------
class TestRanges:
    def test_age_range(self, df):
        """Idade entre 18 e 95 (min/max observados)."""
        assert df["age"].min() >= 18, f"Idade minima invalida: {df['age'].min()}"
        assert df["age"].max() <= 120, "Idade maxima suspeita (>120)"

    def test_balance_range(self, df):
        """Balance entre -8.020 e 110.000 (margem sobre min/max EDA)."""
        assert df["balance"].min() >= -9_000, (
            f"Balance minimo muito negativo: {df['balance'].min()}"
        )
        assert df["balance"].max() <= 200_000, (
            f"Balance maximo muito alto: {df['balance'].max()}"
        )

    def test_duration_non_negative(self, df):
        """Duration deve ser >= 0 (nao ha duracao negativa)."""
        assert (df["duration"] >= 0).all(), "Valores negativos em duration"

    def test_duration_max_plausible(self, df):
        """Duration maxima plausivel: menos de 3 horas (10.800s)."""
        assert df["duration"].max() <= 10_800, (
            f"Duration suspeita: {df['duration'].max()}s (>3h)"
        )

    def test_campaign_positive(self, df):
        """Campaign deve ser >= 1 (ao menos 1 contato)."""
        assert (df["campaign"] >= 1).all(), "Valores de campaign < 1"

    def test_campaign_max_plausible(self, df):
        """Campaign max plausivel: menos de 100 contatos."""
        assert df["campaign"].max() < 100, (
            f"Campaign com valor extremo: {df['campaign'].max()}"
        )

    def test_day_range(self, df):
        """Dia do mes entre 1 e 31."""
        assert df["day"].between(1, 31).all(), "Valores de day fora de 1-31"

    def test_pdays_sentinel_or_positive(self, df):
        """pdays deve ser -1 (sentinela) ou valor positivo entre 0 e 871."""
        valid = (df["pdays"] == -1) | (df["pdays"].between(0, 1000))
        invalids = (~valid).sum()
        assert invalids == 0, f"pdays com {invalids} valores invalidos"

    def test_previous_non_negative(self, df):
        """previous deve ser >= 0."""
        assert (df["previous"] >= 0).all(), "Valores negativos em previous"


# ---------------------------------------------------------------------------
# 3. MISSING VALUES — colunas criticas sem nulos acima do threshold
# ---------------------------------------------------------------------------
class TestMissingValues:
    def test_no_real_nulls(self, df):
        """Nenhuma coluna deve ter valores NaN (dataset original nao tem)."""
        null_counts = df.isnull().sum()
        cols_with_nulls = null_counts[null_counts > 0]
        assert cols_with_nulls.empty, (
            f"Colunas com NaN encontradas:\n{cols_with_nulls}"
        )

    def test_numeric_critical_not_null(self, df):
        """Variaveis numericas chave nao podem ter NaN."""
        critical = ["age", "balance", "duration", "campaign"]
        for col in critical:
            assert df[col].isnull().sum() == 0, f"NaN em coluna critica: {col}"

    def test_target_not_null(self, df):
        """Target (y) nao pode ter valores nulos."""
        assert df["y"].isnull().sum() == 0, "Target 'y' com valores nulos"

    def test_poutcome_unknown_threshold(self, df):
        """poutcome 'unknown' nao deve ultrapassar 85% (estava em 81.7%)."""
        pct_unk = (df["poutcome"] == "unknown").mean()
        assert pct_unk <= 0.85, (
            f"poutcome com {pct_unk:.1%} de unknown (threshold: 85%)"
        )

    def test_contact_unknown_threshold(self, df):
        """contact 'unknown' nao deve ultrapassar 35% (estava em 28.8%)."""
        pct_unk = (df["contact"] == "unknown").mean()
        assert pct_unk <= 0.35, (
            f"contact com {pct_unk:.1%} de unknown (threshold: 35%)"
        )


# ---------------------------------------------------------------------------
# 4. CARDINALIDADE — valores categoricos esperados (sem categorias novas)
# ---------------------------------------------------------------------------
EXPECTED_CATEGORIES = {
    "y":        {"yes", "no"},
    "marital":  {"married", "single", "divorced"},
    "default":  {"yes", "no"},
    "housing":  {"yes", "no"},
    "loan":     {"yes", "no"},
    "contact":  {"cellular", "telephone", "unknown"},
    "poutcome": {"success", "failure", "other", "unknown"},
    "education": {"primary", "secondary", "tertiary", "unknown"},
    "month":    {"jan", "feb", "mar", "apr", "may", "jun",
                 "jul", "aug", "sep", "oct", "nov", "dec"},
    "job":      {
        "management", "technician", "entrepreneur", "blue-collar",
        "unknown", "retired", "admin.", "services", "self-employed",
        "unemployed", "housemaid", "student",
    },
}


class TestCardinality:
    def test_target_values(self, df):
        """Target deve conter apenas 'yes' e 'no'."""
        actual = set(df["y"].unique())
        assert actual == {"yes", "no"}, f"Valores inesperados em y: {actual}"

    @pytest.mark.parametrize("col", list(EXPECTED_CATEGORIES.keys()))
    def test_no_unexpected_categories(self, df, col):
        """Nenhuma categoria nova inesperada deve surgir nas colunas categoricas."""
        actual = set(df[col].unique())
        unexpected = actual - EXPECTED_CATEGORIES[col]
        assert not unexpected, (
            f"Categoria(s) nova(s) em '{col}': {unexpected}"
        )

    def test_job_cardinality(self, df):
        """job deve ter entre 10 e 15 categorias."""
        n = df["job"].nunique()
        assert 10 <= n <= 15, f"Cardinalidade de job fora do esperado: {n}"


# ---------------------------------------------------------------------------
# 5. DUPLICATAS — ausencia de duplicatas exatas
# ---------------------------------------------------------------------------
class TestDuplicates:
    def test_no_exact_duplicates(self, df):
        """Nao deve haver linhas completamente duplicadas."""
        n_dup = df.duplicated().sum()
        assert n_dup == 0, f"{n_dup} linhas duplicadas encontradas"

    def test_pdays_sentinel_consistency(self, df):
        """Quando pdays=-1, previous deve ser 0 na maioria dos casos.
        Se pdays=-1 e previous>0, pode indicar inconsistencia nos dados."""
        mask = (df["pdays"] == -1) & (df["previous"] > 0)
        inconsistent = mask.sum()
        pct = inconsistent / len(df)
        assert pct < 0.05, (
            f"{inconsistent} registros ({pct:.1%}) com pdays=-1 mas previous>0 "
            "(possivel inconsistencia de dados)"
        )


# ---------------------------------------------------------------------------
# 6. TARGET — distribuicao dentro do esperado
# ---------------------------------------------------------------------------
class TestTargetDistribution:
    def test_target_yes_rate_range(self, df):
        """Taxa de adesao (yes) deve estar entre 8% e 20%."""
        yes_rate = (df["y"] == "yes").mean()
        assert 0.08 <= yes_rate <= 0.20, (
            f"Taxa de yes fora do esperado: {yes_rate:.1%} "
            "(esperado: 8%-20%)"
        )

    def test_target_imbalance_ratio(self, df):
        """Ratio no:yes deve ser menor que 15:1."""
        n_no  = (df["y"] == "no").sum()
        n_yes = (df["y"] == "yes").sum()
        ratio = n_no / n_yes
        assert ratio < 15, (
            f"Desbalanceamento extremo detectado: ratio {ratio:.1f}:1 "
            "(threshold: 15:1)"
        )

    def test_target_not_constant(self, df):
        """Target nao deve ser constante (ambas as classes devem existir)."""
        assert df["y"].nunique() == 2, "Target com apenas uma classe!"

    def test_minimum_yes_count(self, df):
        """Deve haver ao menos 100 exemplos positivos para viabilizar modelagem."""
        n_yes = (df["y"] == "yes").sum()
        assert n_yes >= 100, f"Poucos exemplos positivos: {n_yes}"
