"""
Gera relatorio HTML da EDA sem depender de ydata-profiling.
Execucao: venv/Scripts/python generate_html_report.py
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
import base64
import io
import json

BASE       = Path("C:/Users/mmleite/Documents/MyCodes/MyClaudeTest")
DATA_PATH  = BASE / "data" / "bank-full.csv"
REPORT_DIR = BASE / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH, sep=";")
df["y_bin"] = (df["y"] == "yes").astype(int)

num_cols = df.select_dtypes(include=[np.number]).columns.drop("y_bin").tolist()
cat_cols = [c for c in df.select_dtypes(include="object").columns if c != "y"]

sns.set_theme(style="whitegrid", palette="muted")


def fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


def html_img(b64):
    return f'<img src="data:image/png;base64,{b64}" style="max-width:100%;margin:8px 0;">'


sections = []


# ------------------------------------------------------------------
# Secao 1: visao geral
# ------------------------------------------------------------------
missing_unk = {}
for col in cat_cols:
    n = (df[col] == "unknown").sum()
    if n > 0:
        missing_unk[col] = f"{n} ({n/len(df)*100:.1f}%)"

overview_rows = "".join(
    f"<tr><td>{k}</td><td>{v}</td></tr>"
    for k, v in [
        ("Registros", f"{len(df):,}"),
        ("Colunas", len(df.columns) - 1),  # -1 (y_bin auxiliar)
        ("Variaveis numericas", len(num_cols)),
        ("Variaveis categoricas", len(cat_cols)),
        ("Duplicatas", "0"),
        ("NaN reais", "0"),
        ("Target", "y (yes=11.7% / no=88.3%)"),
        ("Ratio desbalanceamento", "7.5:1"),
    ]
)
unkn_rows = "".join(
    f"<tr><td>{col}</td><td>{val}</td></tr>"
    for col, val in missing_unk.items()
)

sections.append(f"""
<h2>1. Visao Geral do Dataset</h2>
<table>
  <tr><th>Propriedade</th><th>Valor</th></tr>
  {overview_rows}
</table>
<h3>Missings Implicitos (categoria 'unknown')</h3>
<table>
  <tr><th>Coluna</th><th>Contagem (%)</th></tr>
  {unkn_rows}
</table>
<p><strong>pdays = -1</strong>: 36.954 registros (81.7%) sao valor sentinela
   indicando que o cliente nunca foi contactado anteriormente.</p>
""")


# ------------------------------------------------------------------
# Secao 2: distribuicao do target
# ------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
tc = df["y"].value_counts()
axes[0].bar(tc.index, tc.values, color=["#4878d0", "#ee854a"])
axes[0].set_title("Contagem por classe")
axes[0].set_ylabel("Registros")
for p in axes[0].patches:
    axes[0].annotate(f"{p.get_height():,}", (p.get_x() + p.get_width() / 2,
                     p.get_height()), ha="center", va="bottom")

pct = df["y"].value_counts(normalize=True) * 100
axes[1].pie(pct.values, labels=pct.index, autopct="%1.1f%%",
            colors=["#4878d0", "#ee854a"], startangle=90)
axes[1].set_title("Proporcao")
plt.suptitle("Distribuicao do Target (y)", fontsize=13)
plt.tight_layout()
b64 = fig_to_b64(fig)
plt.close()

sections.append(f"""
<h2>2. Distribuicao do Target</h2>
{html_img(b64)}
<p>Desbalanceamento severo: 88.3% nao aderiu vs 11.7% aderiu. Ratio 7.5:1.
Estrategias de balanceamento sao necessarias antes da modelagem.</p>
""")


# ------------------------------------------------------------------
# Secao 3: estatisticas descritivas
# ------------------------------------------------------------------
desc = df[num_cols].describe().round(2)
th = "".join(f"<th>{c}</th>" for c in desc.columns)
rows_html = ""
for idx in desc.index:
    rows_html += f"<tr><td><strong>{idx}</strong></td>"
    rows_html += "".join(f"<td>{desc.loc[idx, c]}</td>" for c in desc.columns)
    rows_html += "</tr>"

sections.append(f"""
<h2>3. Estatisticas Descritivas (Numericas)</h2>
<div style="overflow-x:auto;">
<table>
  <tr><th>Stat</th>{th}</tr>
  {rows_html}
</table>
</div>
<p>Destaques: <strong>balance</strong> vai de -8.019 a 102.127 (amplitude enorme);
<strong>duration</strong> media 258s mas max 4.918s; <strong>campaign</strong> mediana 2 contatos
mas max 63 (outlier extremo); <strong>pdays</strong> media distorcida pelo sentinela -1.</p>
""")


# ------------------------------------------------------------------
# Secao 4: distribuicoes numericas por target
# ------------------------------------------------------------------
fig, axes = plt.subplots(2, 4, figsize=(18, 9))
axes = axes.flatten()
for idx, col in enumerate(num_cols):
    for label, color in [("no", "#4878d0"), ("yes", "#ee854a")]:
        axes[idx].hist(df[df["y"] == label][col], bins=50, alpha=0.55,
                       label=label, color=color, density=True)
    axes[idx].set_title(col)
    axes[idx].legend(fontsize=8)
for idx in range(len(num_cols), len(axes)):
    axes[idx].set_visible(False)
plt.suptitle("Distribuicao das Variaveis Numericas por Target", fontsize=14)
plt.tight_layout()
b64 = fig_to_b64(fig)
plt.close()

sections.append(f"""
<h2>4. Distribuicao das Variaveis Numericas por Target</h2>
{html_img(b64)}
<p>Observar: <strong>duration</strong> tem separacao muito clara entre grupos (leakage);
<strong>balance</strong> levemente maior em yes; <strong>campaign</strong> menor numero de
contatos correlaciona com mais adesao.</p>
""")


# ------------------------------------------------------------------
# Secao 5: outliers
# ------------------------------------------------------------------
outlier_rows = ""
for col in num_cols:
    s = df[col].dropna()
    Q1, Q3 = s.quantile(0.25), s.quantile(0.75)
    IQR = Q3 - Q1
    n_iqr = ((s < Q1 - 1.5 * IQR) | (s > Q3 + 1.5 * IQR)).sum()
    z = np.abs(stats.zscore(s))
    n_z = (z > 3).sum()
    severity = "ALTO" if n_iqr / len(s) > 0.05 else ("MEDIO" if n_iqr / len(s) > 0.01 else "baixo")
    outlier_rows += (
        f"<tr><td>{col}</td>"
        f"<td>{n_iqr} ({n_iqr/len(s)*100:.1f}%)</td>"
        f"<td>{n_z} ({n_z/len(s)*100:.1f}%)</td>"
        f"<td><strong>{severity}</strong></td></tr>"
    )

fig, axes = plt.subplots(1, len(num_cols), figsize=(22, 5))
for idx, col in enumerate(num_cols):
    for label, color in [("no", "#4878d0"), ("yes", "#ee854a")]:
        axes[idx].boxplot(
            df[df["y"] == label][col].dropna(),
            positions=[["no", "yes"].index(label)],
            widths=0.4,
            patch_artist=True,
            boxprops=dict(facecolor=color, alpha=0.6),
            medianprops=dict(color="black"),
        )
    axes[idx].set_title(col, fontsize=9)
    axes[idx].set_xticks([0, 1])
    axes[idx].set_xticklabels(["no", "yes"], fontsize=8)
plt.suptitle("Boxplots por Target", fontsize=13)
plt.tight_layout()
b64_box = fig_to_b64(fig)
plt.close()

sections.append(f"""
<h2>5. Outliers</h2>
<table>
  <tr><th>Coluna</th><th>Outliers IQR</th><th>Outliers Z>3</th><th>Severidade</th></tr>
  {outlier_rows}
</table>
{html_img(b64_box)}
<p><strong>balance</strong> e <strong>pdays</strong> apresentam os outliers mais expressivos.
Winzorizacao no percentil 1%-99% e recomendada antes de modelos lineares ou baseados em distancia.</p>
""")


# ------------------------------------------------------------------
# Secao 6: correlacoes
# ------------------------------------------------------------------
corr = df[num_cols].corr()
fig, ax = plt.subplots(figsize=(9, 7))
sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0,
            ax=ax, square=True, linewidths=0.5)
ax.set_title("Correlacao de Pearson - Variaveis Numericas")
plt.tight_layout()
b64_heat = fig_to_b64(fig)
plt.close()


def cramers_v(x, y):
    ct = pd.crosstab(x, y)
    chi2 = stats.chi2_contingency(ct)[0]
    n = ct.sum().sum()
    phi2 = chi2 / n
    r, k = ct.shape
    phi2c = max(0, phi2 - ((k - 1) * (r - 1)) / (n - 1))
    rc = r - (r - 1) ** 2 / (n - 1)
    kc = k - (k - 1) ** 2 / (n - 1)
    return np.sqrt(phi2c / min((kc - 1), (rc - 1))) if min(kc - 1, rc - 1) > 0 else 0.0


cat_all = cat_cols + ["y"]
cv_rows_html = ""
cv_data = []
for i in range(len(cat_all)):
    for j in range(i + 1, len(cat_all)):
        v = cramers_v(df[cat_all[i]], df[cat_all[j]])
        cv_data.append((cat_all[i], cat_all[j], round(v, 3)))

cv_data.sort(key=lambda x: -x[2])
for c1, c2, v in cv_data[:15]:
    highlight = ' style="background:#fff3cd;"' if v > 0.3 else ""
    cv_rows_html += f"<tr{highlight}><td>{c1}</td><td>{c2}</td><td>{v}</td></tr>"

sections.append(f"""
<h2>6. Correlacoes</h2>
<h3>Pearson (Numericas)</h3>
{html_img(b64_heat)}
<p>Nenhum par de numericas ultrapassou |r|=0.5. Correlacao mais relevante:
<strong>pdays x previous</strong> (r=0.455) — ambas capturam historico de contatos anteriores.</p>

<h3>Cramer's V (Categoricas) - Top 15</h3>
<table>
  <tr><th>Coluna 1</th><th>Coluna 2</th><th>Cramer's V</th></tr>
  {cv_rows_html}
</table>
<p>Linhas em amarelo: V > 0.3 (associacao moderada a forte).
<strong>poutcome x y</strong> (V=0.312) e a associacao categorica mais forte com o target.
<strong>contact x month</strong> (V=0.512) sugere colinearidade entre essas features.</p>
""")


# ------------------------------------------------------------------
# Secao 7: relacao com o target
# ------------------------------------------------------------------
figs_b64 = []

fig, axes = plt.subplots(2, 5, figsize=(20, 9))
axes = axes.flatten()
for idx, col in enumerate(cat_cols):
    rates = df.groupby(col)["y_bin"].mean().sort_values(ascending=True)
    axes[idx].barh(rates.index, rates.values, color="#4878d0")
    axes[idx].set_title(f"{col}", fontsize=10)
    axes[idx].set_xlabel("Taxa yes")
    axes[idx].axvline(df["y_bin"].mean(), color="red", linestyle="--",
                      linewidth=0.8, label="media geral")
    axes[idx].legend(fontsize=7)
for idx in range(len(cat_cols), len(axes)):
    axes[idx].set_visible(False)
plt.suptitle("Taxa de Adesao por Categoria (linha vermelha = media geral 11.7%)", fontsize=13)
plt.tight_layout()
figs_b64.append(fig_to_b64(fig))
plt.close()

fig, ax = plt.subplots(figsize=(9, 4))
means_by_target = df.groupby("y")[num_cols].mean()
means_norm = (means_by_target - means_by_target.min()) / (means_by_target.max() - means_by_target.min())
x = np.arange(len(num_cols))
w = 0.35
ax.bar(x - w/2, means_norm.loc["no"], w, label="no", color="#4878d0", alpha=0.8)
ax.bar(x + w/2, means_norm.loc["yes"], w, label="yes", color="#ee854a", alpha=0.8)
ax.set_xticks(x)
ax.set_xticklabels(num_cols, rotation=30, ha="right")
ax.set_title("Media normalizada das numericas por target")
ax.legend()
plt.tight_layout()
figs_b64.append(fig_to_b64(fig))
plt.close()

sections.append(f"""
<h2>7. Relacao das Features com o Target</h2>
<h3>Categoricas: taxa de adesao por grupo</h3>
{html_img(figs_b64[0])}
<h3>Numericas: media normalizada por target</h3>
{html_img(figs_b64[1])}
<ul>
  <li><strong>duration</strong>: maior media em yes (537s) vs no (221s) — diferenca de 2.4x</li>
  <li><strong>balance</strong>: clientes yes tem saldo medio maior (1.804 vs 1.304)</li>
  <li><strong>campaign</strong>: clientes yes foram contactados menos vezes (2.14 vs 2.85)</li>
  <li><strong>previous</strong>: clientes yes tiveram mais contatos anteriores (1.17 vs 0.50)</li>
  <li><strong>job</strong>: student e retired se destacam com >20% de adesao</li>
  <li><strong>poutcome=success</strong>: 64.7% de adesao — feature muito poderosa</li>
  <li><strong>month</strong>: meses fora do ciclo maio-agosto tem taxa dramaticamente maior</li>
</ul>
""")


# ------------------------------------------------------------------
# Secao 8: analise especial duration
# ------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(12, 5))
df_dur = df[df["duration"] > 0]
for label, color in [("no", "#4878d0"), ("yes", "#ee854a")]:
    axes[0].hist(df_dur[df_dur["y"] == label]["duration"], bins=60,
                 alpha=0.55, label=label, color=color, density=True)
axes[0].set_title("Distribuicao de duration por target (excl. 0)")
axes[0].legend()

axes[1].scatter(df_dur.sample(2000, random_state=42)["duration"],
                df_dur.sample(2000, random_state=42)["y_bin"] +
                np.random.uniform(-0.05, 0.05, 2000),
                alpha=0.2, color="#4878d0", s=8)
axes[1].set_title("duration vs y (jitter - amostra 2000)")
axes[1].set_xlabel("duration (segundos)")
axes[1].set_ylabel("y (0=no, 1=yes)")
plt.tight_layout()
b64_dur = fig_to_b64(fig)
plt.close()

sections.append(f"""
<h2>8. Analise Especial: Duration e Pdays</h2>
{html_img(b64_dur)}
<div style="background:#fff3cd;padding:12px;border-left:4px solid #e6a817;margin:10px 0;">
  <strong>ALERTA DE DATA LEAKAGE - duration</strong><br>
  A variavel 'duration' so e conhecida APOS o termino da ligacao. Se usada como feature,
  o modelo aprende um padrao que nao existe no momento da decisao real (antes do contato).
  Remocao obrigatoria do feature set preditivo. Manter apenas para analise exploratoria.
</div>
<div style="background:#d1ecf1;padding:12px;border-left:4px solid #17a2b8;margin:10px 0;">
  <strong>SENTINELA - pdays = -1</strong><br>
  81.7% dos registros tem pdays=-1 (nunca contactado antes). Misturar -1 com valores reais
  cria distorcao numerica severa. Recomendacao: criar feature binaria contacted_before e
  usar pdays somente quando contacted_before=True.
</div>
""")


# ------------------------------------------------------------------
# Secao 9: resumo e recomendacoes
# ------------------------------------------------------------------
sections.append("""
<h2>9. Resumo e Recomendacoes</h2>

<h3>Riscos Identificados</h3>
<table>
  <tr><th>Risco</th><th>Coluna(s)</th><th>Impacto</th></tr>
  <tr style="background:#f8d7da;">
    <td>Data Leakage</td><td>duration</td><td>CRITICO - remover do feature set</td>
  </tr>
  <tr style="background:#fff3cd;">
    <td>Sentinela numerico</td><td>pdays</td><td>ALTO - engenharia de feature necessaria</td>
  </tr>
  <tr style="background:#fff3cd;">
    <td>Missing implicito</td><td>poutcome (81.7%), contact (28.8%)</td>
    <td>ALTO - decisao de tratamento necessaria</td>
  </tr>
  <tr style="background:#fff3cd;">
    <td>Desbalanceamento</td><td>y</td><td>ALTO - ratio 7.5:1</td>
  </tr>
  <tr style="background:#d1ecf1;">
    <td>Outliers</td><td>balance, campaign, previous</td><td>MEDIO - winsorizacao recomendada</td>
  </tr>
  <tr style="background:#d1ecf1;">
    <td>Colinearidade cat.</td><td>contact x month, pdays x previous</td>
    <td>MEDIO - monitorar no modelo</td>
  </tr>
</table>

<h3>Plano de Pre-processamento Recomendado</h3>
<ol>
  <li><strong>Remover duration</strong> do feature set (manter apenas para analise)</li>
  <li><strong>Engenharia em pdays</strong>: criar contacted_before (bool) e pdays_real (valor quando != -1)</li>
  <li><strong>Encoding categorico</strong>:
    <ul>
      <li>Ordinal: education (primary=0, secondary=1, tertiary=2, unknown=1.5)</li>
      <li>One-hot: job, marital, contact, month, poutcome</li>
      <li>Binario (0/1): default, housing, loan, y</li>
    </ul>
  </li>
  <li><strong>Tratamento de unknowns</strong>: criar flags binarias de ausencia para contact e poutcome</li>
  <li><strong>Winsorizacao</strong>: balance e campaign nos percentis 1%-99%</li>
  <li><strong>Escalonamento</strong>: RobustScaler (resistente a outliers) nas numericas</li>
  <li><strong>Balanceamento</strong>: SMOTE no treino OU class_weight=balanced</li>
</ol>

<h3>Pontos para Revisao Humana</h3>
<ol type="A">
  <li><strong>DECISAO CRITICA - duration</strong>: confirmar remocao do feature set preditivo</li>
  <li><strong>poutcome 81.7% unknown</strong>: imputar, criar flag binaria, ou remover coluna?</li>
  <li><strong>contact 28.8% unknown</strong>: tratar como categoria ou remover?</li>
  <li><strong>Sazonalidade de month</strong>: meses fora do ciclo maio-agosto tem taxa muito alta
    (mar=52%, dec=47%) - verificar se e sazonalidade real ou vies de amostragem com equipe de negocio</li>
  <li><strong>balance negativo</strong>: validar se valores negativos sao validos ou erros de dados</li>
  <li><strong>Estrategia de balanceamento</strong>: SMOTE vs class_weight - impacta threshold de decisao em producao</li>
</ol>
""")


# ------------------------------------------------------------------
# Montar HTML final
# ------------------------------------------------------------------
body = "\n".join(sections)

html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>EDA - Bank Marketing Dataset</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
           max-width: 1200px; margin: 0 auto; padding: 24px; color: #212529; }}
    h1   {{ color: #1a1a2e; border-bottom: 3px solid #4878d0; padding-bottom: 8px; }}
    h2   {{ color: #16213e; margin-top: 40px; border-bottom: 1px solid #dee2e6; padding-bottom: 4px; }}
    h3   {{ color: #0f3460; }}
    table {{ border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 0.9em; }}
    th   {{ background: #4878d0; color: white; padding: 8px 12px; text-align: left; }}
    td   {{ padding: 6px 12px; border-bottom: 1px solid #dee2e6; }}
    tr:nth-child(even) td {{ background: #f8f9fa; }}
    img  {{ border: 1px solid #dee2e6; border-radius: 4px; }}
    p    {{ line-height: 1.6; }}
    li   {{ margin-bottom: 4px; line-height: 1.6; }}
    .badge-warning {{ background:#fff3cd; padding:2px 6px; border-radius:3px; font-size:0.85em; }}
    .badge-danger  {{ background:#f8d7da; padding:2px 6px; border-radius:3px; font-size:0.85em; }}
  </style>
</head>
<body>
<h1>EDA - Bank Marketing Dataset</h1>
<p><em>Gerado em 2026-04-07 | Dataset: bank-full.csv | Target: y (deposito a prazo)</em></p>
<p>Campanha de telemarketing de banco portugues. Objetivo: identificar perfil de clientes
que aderem ao deposito a prazo (yes) vs nao aderem (no).</p>
<hr>
{body}
<hr>
<p style="font-size:0.8em;color:#6c757d;">Relatorio gerado por analise EDA completa com
pandas, numpy, scipy, matplotlib e seaborn.</p>
</body>
</html>"""

output = REPORT_DIR / "eda_bank_full.html"
output.write_text(html, encoding="utf-8")
print(f"Relatorio HTML salvo em: {output}")
