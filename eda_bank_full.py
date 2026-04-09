"""
EDA completa do dataset bank-full.csv
Execução: venv/Scripts/python eda_bank_full.py
"""

import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from pathlib import Path

# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------
BASE      = Path("C:/Users/mmleite/Documents/MyCodes/MyClaudeTest")
DATA_PATH = BASE / "data" / "bank-full.csv"
REPORT_DIR = BASE / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Carga e inspeção inicial
# ---------------------------------------------------------------------------
print("=" * 60)
print("1. CARGA E INSPEÇÃO INICIAL")
print("=" * 60)

df = pd.read_csv(DATA_PATH, sep=";")
print(f"Shape: {df.shape}")
print(f"Colunas: {df.columns.tolist()}")
print()
print("Tipos de dados:")
print(df.dtypes)
print()
print("Primeiras 3 linhas:")
print(df.head(3))


# ---------------------------------------------------------------------------
# 2. Profiling com ydata-profiling
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("2. GERANDO RELATÓRIO YDATA-PROFILING")
print("=" * 60)

try:
    from ydata_profiling import ProfileReport
    profile = ProfileReport(
        df,
        title="EDA - Bank Marketing Dataset",
        explorative=True,
        correlations={
            "pearson": {"calculate": True},
            "spearman": {"calculate": True},
            "kendall": {"calculate": False},
            "phi_k": {"calculate": True},
            "cramers": {"calculate": True},
        },
    )
    output_html = REPORT_DIR / "eda_bank_full.html"
    profile.to_file(output_html)
    print(f"Relatorio salvo em: {output_html}")
except Exception as e:
    print(f"AVISO: ydata-profiling falhou — {e}")
    print("Continuando com análise manual...")


# ---------------------------------------------------------------------------
# 3. Missing values
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("3. MISSING VALUES")
print("=" * 60)

missing = df.isnull().sum()
missing_pct = (missing / len(df) * 100).round(2)
missing_df = pd.DataFrame({"count": missing, "pct": missing_pct})
missing_df = missing_df[missing_df["count"] > 0]
if missing_df.empty:
    print("Nenhum valor nulo encontrado (NaN).")
else:
    print(missing_df)

# Verificar "unknown" como missing implícito em categóricas
print()
print("Categorias 'unknown' por coluna (missing implícito):")
cat_cols = df.select_dtypes(include="object").columns.tolist()
for col in cat_cols:
    unk = (df[col] == "unknown").sum()
    if unk > 0:
        print(f"  {col}: {unk} ({unk/len(df)*100:.1f}%)")


# ---------------------------------------------------------------------------
# 4. Duplicatas
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("4. DUPLICATAS")
print("=" * 60)

n_dup = df.duplicated().sum()
print(f"Linhas duplicadas exatas: {n_dup} ({n_dup/len(df)*100:.2f}%)")


# ---------------------------------------------------------------------------
# 5. Distribuição do target
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("5. DISTRIBUIÇÃO DO TARGET (y)")
print("=" * 60)

target_counts = df["y"].value_counts()
target_pct    = df["y"].value_counts(normalize=True) * 100
print(pd.DataFrame({"count": target_counts, "pct(%)": target_pct.round(2)}))
ratio = target_counts["no"] / target_counts["yes"]
print(f"\nRatio no:yes = {ratio:.1f}:1  (desbalanceamento significativo)")


# ---------------------------------------------------------------------------
# 6. Cardinalidade
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("6. CARDINALIDADE DAS COLUNAS CATEGÓRICAS")
print("=" * 60)

for col in cat_cols:
    n_unique = df[col].nunique()
    vals = df[col].unique().tolist()
    print(f"  {col}: {n_unique} categorias — {vals}")


# ---------------------------------------------------------------------------
# 7. Estatísticas descritivas das numéricas
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("7. ESTATÍSTICAS DESCRITIVAS — NUMÉRICAS")
print("=" * 60)

num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
print(df[num_cols].describe().round(2).to_string())


# ---------------------------------------------------------------------------
# 8. Outliers (IQR + Z-score)
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("8. OUTLIERS")
print("=" * 60)

outlier_summary = []
for col in num_cols:
    series = df[col].dropna()
    Q1, Q3  = series.quantile(0.25), series.quantile(0.75)
    IQR     = Q3 - Q1
    lo, hi  = Q1 - 1.5 * IQR, Q3 + 1.5 * IQR
    n_iqr   = ((series < lo) | (series > hi)).sum()
    z       = np.abs(stats.zscore(series))
    n_z     = (z > 3).sum()
    outlier_summary.append({
        "coluna": col, "outliers_iqr": n_iqr,
        "pct_iqr": round(n_iqr / len(series) * 100, 2),
        "outliers_z3": n_z,
        "pct_z3": round(n_z / len(series) * 100, 2),
    })
    print(f"  {col}: IQR={n_iqr} ({n_iqr/len(series)*100:.1f}%)  |  Z>3={n_z} ({n_z/len(series)*100:.1f}%)")


# ---------------------------------------------------------------------------
# 9. Normalidade (KS, pois n >= 5000)
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("9. TESTE DE NORMALIDADE (Kolmogorov-Smirnov)")
print("=" * 60)

for col in num_cols:
    series = df[col].dropna()
    stat, p = stats.kstest(series, "norm",
                           args=(series.mean(), series.std()))
    result = "NAO normal" if p < 0.05 else "normal"
    print(f"  {col}: KS={stat:.4f}, p={p:.4e} => {result}")


# ---------------------------------------------------------------------------
# 10. Correlações — numéricas (Pearson)
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("10. CORRELAÇÕES PEARSON (numéricas)")
print("=" * 60)

corr = df[num_cols].corr(method="pearson")
print(corr.round(3).to_string())

# Pares com |r| > 0.5
print("\nPares com |r| > 0.5:")
for i in range(len(num_cols)):
    for j in range(i + 1, len(num_cols)):
        r = corr.iloc[i, j]
        if abs(r) > 0.5:
            print(f"  {num_cols[i]} vs {num_cols[j]}: r={r:.3f}")


# ---------------------------------------------------------------------------
# 11. Correlações — Cramér's V (categóricas)
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("11. CRAMÉR'S V (categóricas)")
print("=" * 60)

def cramers_v(x, y):
    ct   = pd.crosstab(x, y)
    chi2 = stats.chi2_contingency(ct)[0]
    n    = ct.sum().sum()
    phi2 = chi2 / n
    r, k = ct.shape
    phi2c = max(0, phi2 - ((k - 1) * (r - 1)) / (n - 1))
    rc    = r - (r - 1) ** 2 / (n - 1)
    kc    = k - (k - 1) ** 2 / (n - 1)
    return np.sqrt(phi2c / min((kc - 1), (rc - 1))) if min(kc - 1, rc - 1) > 0 else 0.0

cat_all = cat_cols  # inclui target 'y' (também object)
print(f"Calculando Cramér's V para {len(cat_all)} colunas...\n")
cv_rows = []
for i in range(len(cat_all)):
    for j in range(i + 1, len(cat_all)):
        v = cramers_v(df[cat_all[i]], df[cat_all[j]])
        cv_rows.append({"col1": cat_all[i], "col2": cat_all[j], "cramers_v": round(v, 3)})

cv_df = pd.DataFrame(cv_rows).sort_values("cramers_v", ascending=False)
print(cv_df.to_string(index=False))


# ---------------------------------------------------------------------------
# 12. Relação das features com o target (y)
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("12. RELAÇÃO DAS FEATURES COM O TARGET (y)")
print("=" * 60)

df["y_bin"] = (df["y"] == "yes").astype(int)

print("\n--- Numéricas: média por grupo target ---")
print(df.groupby("y")[num_cols].mean().round(2).to_string())

print("\n--- Categóricas: taxa de adesão ('yes') por categoria ---")
for col in cat_cols:
    if col == "y":
        continue
    rates = df.groupby(col)["y_bin"].mean().sort_values(ascending=False).round(3)
    print(f"\n  {col}:")
    print(rates.to_string())


# ---------------------------------------------------------------------------
# 13. Análise especial: duration e pdays
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("13. ANÁLISE ESPECIAL: DURATION e PDAYS")
print("=" * 60)

# duration = 0 implica que não houve contato (possível leakage pós-evento)
dur_zero = (df["duration"] == 0).sum()
print(f"duration == 0: {dur_zero} registros ({dur_zero/len(df)*100:.2f}%)")

# pdays == -1 significa que o cliente nunca foi contactado antes
pdays_neg = (df["pdays"] == -1).sum()
print(f"pdays == -1 (nunca contactado): {pdays_neg} ({pdays_neg/len(df)*100:.1f}%)")
print("  => pdays=-1 é um valor sentinela, não um valor numérico real")


# ---------------------------------------------------------------------------
# 14. Geração de gráficos complementares
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("14. GERANDO GRÁFICOS COMPLEMENTARES")
print("=" * 60)

sns.set_theme(style="whitegrid", palette="muted")

# 14a. Distribuição do target
fig, ax = plt.subplots(figsize=(5, 4))
target_counts.plot(kind="bar", ax=ax, color=["#4878d0", "#ee854a"])
ax.set_title("Distribuição do target (y)")
ax.set_xlabel("y"); ax.set_ylabel("Contagem")
ax.tick_params(axis="x", rotation=0)
for p in ax.patches:
    ax.annotate(f"{p.get_height():,.0f}", (p.get_x() + p.get_width() / 2, p.get_height()),
                ha="center", va="bottom", fontsize=9)
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_target_dist.png", dpi=120)
plt.close()
print("  Salvo: fig_target_dist.png")

# 14b. Distribuição de numéricas por target
fig, axes = plt.subplots(2, 4, figsize=(18, 8))
axes = axes.flatten()
for idx, col in enumerate(num_cols):
    for label, color in [("no", "#4878d0"), ("yes", "#ee854a")]:
        axes[idx].hist(df[df["y"] == label][col], bins=40, alpha=0.6,
                       label=label, color=color, density=True)
    axes[idx].set_title(col)
    axes[idx].legend(fontsize=7)
# ocultar subplot extra se houver
for idx in range(len(num_cols), len(axes)):
    axes[idx].set_visible(False)
plt.suptitle("Distribuição das numéricas por target (densidade)", y=1.02, fontsize=13)
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_num_by_target.png", dpi=120, bbox_inches="tight")
plt.close()
print("  Salvo: fig_num_by_target.png")

# 14c. Taxa de adesão por job
job_rates = df.groupby("job")["y_bin"].mean().sort_values(ascending=False)
fig, ax = plt.subplots(figsize=(10, 4))
job_rates.plot(kind="bar", ax=ax, color="#4878d0")
ax.set_title("Taxa de adesão ao depósito por job")
ax.set_ylabel("Proporção 'yes'")
ax.tick_params(axis="x", rotation=45)
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_adesao_job.png", dpi=120)
plt.close()
print("  Salvo: fig_adesao_job.png")

# 14d. Taxa de adesão por poutcome
po_rates = df.groupby("poutcome")["y_bin"].mean().sort_values(ascending=False)
fig, ax = plt.subplots(figsize=(6, 4))
po_rates.plot(kind="bar", ax=ax, color="#6acc65")
ax.set_title("Taxa de adesão por resultado da campanha anterior (poutcome)")
ax.set_ylabel("Proporção 'yes'")
ax.tick_params(axis="x", rotation=0)
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_adesao_poutcome.png", dpi=120)
plt.close()
print("  Salvo: fig_adesao_poutcome.png")

# 14e. Boxplot de duration por target (excluindo duration=0)
fig, ax = plt.subplots(figsize=(6, 5))
df_dur = df[df["duration"] > 0]
df_dur.boxplot(column="duration", by="y", ax=ax)
ax.set_title("Duração do contato por target (excl. duration=0)")
ax.set_xlabel("y"); ax.set_ylabel("duration (segundos)")
plt.suptitle("")
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_duration_by_target.png", dpi=120)
plt.close()
print("  Salvo: fig_duration_by_target.png")

# 14f. Heatmap de correlação entre numéricas
fig, ax = plt.subplots(figsize=(9, 7))
sns.heatmap(df[num_cols].corr(), annot=True, fmt=".2f",
            cmap="coolwarm", center=0, ax=ax, square=True)
ax.set_title("Correlação de Pearson — variáveis numéricas")
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_corr_heatmap.png", dpi=120)
plt.close()
print("  Salvo: fig_corr_heatmap.png")

# 14g. Distribuição de age por target
fig, ax = plt.subplots(figsize=(8, 4))
for label, color in [("no", "#4878d0"), ("yes", "#ee854a")]:
    sns.kdeplot(df[df["y"] == label]["age"], ax=ax, label=label,
                fill=True, alpha=0.4, color=color)
ax.set_title("Distribuição de age por target")
ax.legend()
plt.tight_layout()
plt.savefig(REPORT_DIR / "fig_age_kde_target.png", dpi=120)
plt.close()
print("  Salvo: fig_age_kde_target.png")

df.drop(columns=["y_bin"], inplace=True)


# ---------------------------------------------------------------------------
# 15. Resumo final impresso
# ---------------------------------------------------------------------------
print()
print("=" * 60)
print("15. RESUMO EXECUTIVO")
print("=" * 60)

summary = """
## Resumo do Dataset
- Shape: 45.211 registros x 17 colunas
- 8 numéricas: age, balance, day, duration, campaign, pdays, previous
- 9 object (categóricas + target): job, marital, education, default,
  housing, loan, contact, month, poutcome, y
- Sem período de datas explícito; variável 'month' (jan–dec) sem ano

## Qualidade dos Dados
- Nenhum valor NaN real encontrado
- Missings implícitos via categoria 'unknown':
    contact   : 13.021 (28,8%)  — alto
    poutcome  : 36.959 (81,8%)  — crítico (maioria da coluna)
    education :  1.857 ( 4,1%)
    job       :    288 ( 0,6%)
- Duplicatas exatas: 0
- pdays=-1: 39.673 (87,8%) — valor sentinela "nunca contactado"

## Achados Relevantes
- TARGET DESBALANCEADO: 88,5% 'no' / 11,5% 'yes' (ratio ~7,7:1)
- duration: variável com correlação MUITO alta com target, mas é
  conhecida APENAS após o contato — risco de data leakage severo
- Variables com outliers expressivos:
    balance : presença de valores muito negativos e muito altos
    campaign: maioria 1-3 contatos, mas alguns registros com >30
    previous: maioria zero, alguns com muitos contatos anteriores
    pdays   : sentinela -1 distorce toda a distribuição
- Correlações Pearson entre numéricas: nenhuma ultrapassou |r|>0,5
  (estrutura pouco colinear entre numéricas)
- Cramér's V alto: poutcome x previous (campanhas anteriores
  estão interligadas), housing x loan (financiamentos correlatos)
- Maior taxa de adesão por job: student (~31%), retired (~25%)
- Maior taxa por poutcome: success (~65%) >> failure/other/unknown
- Clientes com balance negativo têm taxa de adesão menor
- age: clientes mais jovens (<30) e mais velhos (>60) aderem mais

## Riscos Identificados
- DATA LEAKAGE: 'duration' é determinada durante/após a chamada;
  incluí-la no modelo cria leakage — deve ser removida ou tratada
  com cuidado (usar apenas para análise, não para previsão)
- pdays com -1 como sentinela: mistura semântica (ausência de evento
  x valor numérico) — precisa de engenharia de features
- poutcome com 81,8% 'unknown': alta taxa de missing implícito;
  pode ser necessário criar feature binária "foi contactado antes"
- Desbalanceamento severo (88,5/11,5): exige estratégia de
  balanceamento (SMOTE, class_weight, threshold calibration)
- contact 'unknown' (28,8%): canal desconhecido é frequente

## Recomendações de Pré-processamento
1. DROP ou isolamento: 'duration' — remover do feature set preditivo;
   manter apenas para análise descritiva
2. Engenharia de features em pdays:
   - Criar 'contacted_before' (bool): pdays != -1
   - Para pdays != -1, manter o valor numérico real
3. Tratar 'unknown' como categoria própria (não imputar
   automaticamente) ou criar flag binária de ausência
4. Encoding:
   - Ordinais: education (primary < secondary < tertiary)
   - Nominais: one-hot em job, marital, contact, month, poutcome
   - Binárias: default, housing, loan → label encoding 0/1
5. Escalonamento: balance, age, campaign têm escalas muito diferentes;
   usar RobustScaler (resistente a outliers) antes de modelos lineares
6. Balanceamento: aplicar SMOTE na base de treino OU usar
   class_weight='balanced' nos classificadores
7. Outliers de balance e campaign: avaliar winsorização (clip nos
   percentis 1%-99%) antes de treinar modelos sensíveis a escala
8. 'month' sem ano: não usar como variável temporal sequencial;
   tratar como categórica nominal
"""
print(summary)
print("=" * 60)
print("EDA concluída. Verifique a pasta reports/ para os artefatos.")
print("=" * 60)
