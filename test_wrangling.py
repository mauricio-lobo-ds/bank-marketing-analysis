"""
test_wrangling.py — Testes de integridade do pipeline de wrangling
==================================================================
Executa com:
    pytest test_wrangling.py -v

Cobre:
    - Execução do wrangling.py do início ao fim sem erros
    - Schema do dataset limpo (colunas esperadas e tipos corretos)
    - Ausência de missing nas colunas críticas após tratamento
    - Ausência de duplicatas
    - Ranges válidos nas colunas numéricas originais (NÃO escaladas)
    - Shape final dentro do esperado

Nota sobre scaling:
    A partir da decisão F (ADR-0002), o wrangling.py NÃO aplica scaling
    nem winsorização. As colunas numéricas (age, balance, campaign,
    previous, day) mantêm seus valores originais. Os testes refletem
    os ranges do dataset raw, não de dados escalados.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

BASE_DIR = Path(__file__).parent
CLEAN_PATH = BASE_DIR / "data" / "processed" / "bank_clean.csv"
WRANGLING_SCRIPT = BASE_DIR / "wrangling.py"


# ---------------------------------------------------------------------------
# Fixture: garante que o dataset limpo existe antes dos testes
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def df_clean() -> pd.DataFrame:
    """Carrega o dataset limpo gerado pelo pipeline. Se não existir, executa o pipeline."""
    if not CLEAN_PATH.exists():
        subprocess.run(
            [sys.executable, str(WRANGLING_SCRIPT)],
            check=True,
            capture_output=True,
        )
    return pd.read_csv(CLEAN_PATH)


# ---------------------------------------------------------------------------
# 1. Execução do script sem erros
# ---------------------------------------------------------------------------
class TestScriptExecution:
    def test_wrangling_script_executes_without_error(self):
        """O script wrangling.py deve rodar do início ao fim sem levantar exceção."""
        result = subprocess.run(
            [sys.executable, str(WRANGLING_SCRIPT)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f"wrangling.py falhou com código {result.returncode}.\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    def test_output_file_created(self):
        """Arquivo de saída bank_clean.csv deve ser criado."""
        assert CLEAN_PATH.exists(), f"Arquivo de saída não encontrado: {CLEAN_PATH}"

    def test_report_html_created(self):
        """Relatório HTML deve ser criado."""
        report_path = BASE_DIR / "reports" / "wrangling_bank_full.html"
        assert report_path.exists(), f"Relatório HTML não encontrado: {report_path}"

    def test_report_contains_decisions_section(self):
        """Relatório HTML deve conter a seção de decisões de design."""
        report_path = BASE_DIR / "reports" / "wrangling_bank_full.html"
        content = report_path.read_text(encoding="utf-8")
        assert "Decisões de Design" in content or "Decisao" in content, (
            "Seção de decisões de design ausente no relatório HTML."
        )

    def test_report_documents_decision_f(self):
        """Relatório deve documentar explicitamente a decisão F (scaling movido)."""
        report_path = BASE_DIR / "reports" / "wrangling_bank_full.html"
        content = report_path.read_text(encoding="utf-8")
        assert "ADR-0002" in content or "Decisão F" in content or "Decisao F" in content, (
            "Decisão F (scaling movido para o pipeline) não está documentada no relatório."
        )


# ---------------------------------------------------------------------------
# 2. Schema — colunas obrigatórias presentes
# ---------------------------------------------------------------------------
class TestSchema:
    REQUIRED_COLUMNS = [
        "age", "balance", "campaign", "previous", "education",
        "default", "housing", "loan", "y",
        "contacted_before", "previous_outcome_success",
        "day",
    ]

    REMOVED_COLUMNS = ["duration", "pdays", "poutcome"]

    OHE_PREFIXES = ["job_", "marital_", "contact_", "month_"]

    def test_required_columns_present(self, df_clean):
        """Todas as colunas obrigatórias devem estar presentes."""
        missing = [c for c in self.REQUIRED_COLUMNS if c not in df_clean.columns]
        assert not missing, f"Colunas ausentes no dataset limpo: {missing}"

    def test_removed_columns_absent(self, df_clean):
        """Colunas removidas não devem estar presentes."""
        present = [c for c in self.REMOVED_COLUMNS if c in df_clean.columns]
        assert not present, f"Colunas que deveriam ter sido removidas ainda presentes: {present}"

    def test_ohe_columns_present(self, df_clean):
        """Deve existir ao menos uma coluna com cada prefixo de OHE."""
        for prefix in self.OHE_PREFIXES:
            cols = [c for c in df_clean.columns if c.startswith(prefix)]
            assert cols, f"Nenhuma coluna OHE com prefixo '{prefix}' encontrada."

    def test_binary_flags_are_int(self, df_clean):
        """Flags binárias derivadas devem ser int (0 ou 1)."""
        for col in ["contacted_before", "previous_outcome_success"]:
            assert df_clean[col].dtype in [np.int64, np.int32, int], (
                f"Coluna '{col}' deveria ser int, encontrado: {df_clean[col].dtype}"
            )

    def test_target_is_int(self, df_clean):
        """Target 'y' deve ser int (0 ou 1)."""
        assert df_clean["y"].dtype in [np.int64, np.int32, int], (
            f"Target 'y' deveria ser int, encontrado: {df_clean['y'].dtype}"
        )

    def test_education_is_int(self, df_clean):
        """education deve ser int (encoding ordinal 0-3)."""
        assert df_clean["education"].dtype in [np.int64, np.int32, int], (
            f"'education' deveria ser int, encontrado: {df_clean['education'].dtype}"
        )


# ---------------------------------------------------------------------------
# 3. Missing values nas colunas críticas
# ---------------------------------------------------------------------------
class TestMissingValues:
    CRITICAL_COLUMNS = [
        "y", "age", "balance", "campaign", "previous",
        "education", "default", "housing", "loan",
        "contacted_before", "previous_outcome_success",
    ]

    def test_no_missing_in_critical_columns(self, df_clean):
        """Colunas críticas não devem ter missing após tratamento."""
        for col in self.CRITICAL_COLUMNS:
            n_missing = df_clean[col].isnull().sum()
            assert n_missing == 0, (
                f"Coluna '{col}' tem {n_missing} valores missing após transformação."
            )

    def test_no_missing_in_ohe_columns(self, df_clean):
        """Colunas geradas por one-hot encoding não devem ter missing."""
        ohe_cols = [
            c for c in df_clean.columns
            if any(c.startswith(p) for p in ["job_", "marital_", "contact_", "month_"])
        ]
        for col in ohe_cols:
            n = df_clean[col].isnull().sum()
            assert n == 0, f"Coluna OHE '{col}' tem {n} valores missing."


# ---------------------------------------------------------------------------
# 4. Duplicatas
# ---------------------------------------------------------------------------
class TestDuplicates:
    def test_no_duplicates(self, df_clean):
        """
        Não deve haver linhas duplicadas após o pipeline.
        Decisão 2b remove as duplicatas induzidas pela exclusão de duration;
        sem scaling, não há colisões de precisão como no pipeline anterior.
        """
        n_dup = df_clean.duplicated().sum()
        assert n_dup == 0, (
            f"Encontradas {n_dup} linhas duplicadas. Investigar se são duplicatas "
            "de negócio ou induzidas pelo pipeline."
        )


# ---------------------------------------------------------------------------
# 5. Ranges válidos — colunas numéricas NÃO escaladas (decisão F)
# ---------------------------------------------------------------------------
class TestRanges:
    def test_target_only_0_or_1(self, df_clean):
        """Target y deve conter apenas 0 e 1."""
        unique_vals = set(df_clean["y"].unique())
        assert unique_vals <= {0, 1}, f"Target 'y' contém valores inesperados: {unique_vals}"

    def test_education_range(self, df_clean):
        """education deve estar entre 0 e 3 (encoding ordinal)."""
        assert df_clean["education"].min() >= 0, "education tem valor < 0."
        assert df_clean["education"].max() <= 3, "education tem valor > 3."

    def test_binary_flags_range(self, df_clean):
        """Flags binárias devem conter apenas 0 e 1."""
        for col in ["contacted_before", "previous_outcome_success", "default", "housing", "loan"]:
            unique_vals = set(df_clean[col].unique())
            assert unique_vals <= {0, 1}, (
                f"Coluna '{col}' contém valores inesperados: {unique_vals}"
            )

    def test_ohe_columns_binary(self, df_clean):
        """Colunas OHE devem conter apenas 0 e 1."""
        ohe_cols = [
            c for c in df_clean.columns
            if any(c.startswith(p) for p in ["job_", "marital_", "contact_", "month_"])
        ]
        for col in ohe_cols:
            unique_vals = set(df_clean[col].unique())
            assert unique_vals <= {0, 1}, (
                f"Coluna OHE '{col}' contém valores inesperados: {unique_vals}"
            )

    def test_age_original_range(self, df_clean):
        """
        age deve estar no range original (18-95).
        Confirma que scaling NÃO foi aplicado (decisão F — ADR-0002).
        """
        assert df_clean["age"].min() >= 18, f"age mínimo abaixo do esperado: {df_clean['age'].min()}"
        assert df_clean["age"].max() <= 120, f"age máximo suspeito: {df_clean['age'].max()}"

    def test_campaign_original_range(self, df_clean):
        """
        campaign deve estar no range original (1-63).
        Confirma que scaling e winsorização NÃO foram aplicados (decisão F — ADR-0002).
        """
        assert df_clean["campaign"].min() >= 1, "campaign com valor < 1."
        assert df_clean["campaign"].max() <= 100, (
            f"campaign com valor extremo: {df_clean['campaign'].max()} — acima de 100."
        )

    def test_numeric_columns_are_not_float_scaled(self, df_clean):
        """
        Colunas numéricas originais (age, campaign, previous, day) devem ser inteiros.
        Confirma ausência de scaling neste pipeline (decisão F — ADR-0002).
        balance pode ser int ou float após leitura do CSV — verificado separadamente.
        """
        for col in ["age", "campaign", "previous", "day"]:
            assert np.issubdtype(df_clean[col].dtype, np.integer), (
                f"Coluna '{col}' deveria ser int (não escalada), encontrado: {df_clean[col].dtype}"
            )

    def test_day_range(self, df_clean):
        """day deve estar entre 1 e 31."""
        assert df_clean["day"].between(1, 31).all(), "Valores de day fora de 1-31."


# ---------------------------------------------------------------------------
# 6. Shape final
# ---------------------------------------------------------------------------
class TestShape:
    ORIGINAL_ROWS = 45_211
    MAX_ROW_LOSS_PCT = 0.01   # tolerância de 1% de perda (apenas duplicatas)
    MIN_EXPECTED_COLS = 30    # muito mais por causa do OHE

    def test_row_count_within_tolerance(self, df_clean):
        """Número de linhas não deve cair mais de 1% em relação ao original."""
        min_rows = int(self.ORIGINAL_ROWS * (1 - self.MAX_ROW_LOSS_PCT))
        assert df_clean.shape[0] >= min_rows, (
            f"Linhas no dataset limpo ({df_clean.shape[0]}) abaixo do mínimo tolerado ({min_rows})."
        )

    def test_row_count_not_inflated(self, df_clean):
        """Número de linhas não deve ser maior que o original."""
        assert df_clean.shape[0] <= self.ORIGINAL_ROWS, (
            f"Dataset limpo tem mais linhas ({df_clean.shape[0]}) do que o original ({self.ORIGINAL_ROWS})."
        )

    def test_minimum_column_count(self, df_clean):
        """Deve haver ao menos 30 colunas após OHE."""
        assert df_clean.shape[1] >= self.MIN_EXPECTED_COLS, (
            f"Poucas colunas no dataset limpo: {df_clean.shape[1]} (esperado >= {self.MIN_EXPECTED_COLS})."
        )

    def test_target_class_distribution(self, df_clean):
        """Distribuição do target deve refletir o desbalanceamento original (~88% classe 0)."""
        pct_positive = df_clean["y"].mean()
        assert 0.10 <= pct_positive <= 0.15, (
            f"Proporção de y=1 inesperada: {pct_positive:.3f} (esperado entre 10% e 15%)."
        )
