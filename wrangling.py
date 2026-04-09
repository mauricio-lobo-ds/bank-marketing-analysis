"""
wrangling.py — Bank Marketing Dataset: limpeza e transformação
==============================================================
Script reproduzível: aplica encoding, feature engineering e remoção
de data leakage. Scaling e winsorização são deliberadamente excluídos
(decisão F — ADR-0002): serão aplicados dentro do sklearn.Pipeline de
modelagem, garantindo fit apenas nos dados de treino e eliminando
leakage de test set nos parâmetros do scaler.

Execução:
    python wrangling.py

Saída:
    data/processed/bank_clean.csv
    reports/wrangling_bank_full.html
"""

import pandas as pd
import numpy as np
from pathlib import Path

# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
INPUT_PATH = BASE_DIR / "data" / "bank-full.csv"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "bank_clean.csv"
REPORT_PATH = BASE_DIR / "reports" / "wrangling_bank_full.html"

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 0. Carregamento e estado inicial
# ---------------------------------------------------------------------------
def load_data(path: Path) -> pd.DataFrame:
    """Carrega o CSV com separador ponto-e-vírgula."""
    return pd.read_csv(path, sep=";")


def snapshot(df: pd.DataFrame, label: str) -> dict:
    """Captura métricas básicas do dataframe para o relatório."""
    return {
        "label": label,
        "shape": df.shape,
        "missing": int(df.isnull().sum().sum()),
        "duplicates": int(df.duplicated().sum()),
    }


# ---------------------------------------------------------------------------
# 1. Remoção de data leakage — decisão A
# ---------------------------------------------------------------------------
def remove_duration(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove 'duration' (data leakage): a duração da chamada só é conhecida
    após o contato ser realizado, portanto não pode ser usada em produção.
    """
    return df.drop(columns=["duration"])


# ---------------------------------------------------------------------------
# 2. Engenharia de features em pdays / poutcome — decisão B
# ---------------------------------------------------------------------------
def engineer_contact_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cria flags binárias derivadas de pdays e poutcome:
      - contacted_before: 1 se o cliente já foi contactado em campanha anterior
      - previous_outcome_success: 1 se o resultado anterior foi 'success'
    Remove as colunas originais após a extração.
    """
    df = df.copy()
    df["contacted_before"] = (df["pdays"] != -1).astype(int)
    df["previous_outcome_success"] = (df["poutcome"] == "success").astype(int)
    return df.drop(columns=["pdays", "poutcome"])


# ---------------------------------------------------------------------------
# 2b. Remoção de duplicatas induzidas pelo pipeline
# ---------------------------------------------------------------------------
def drop_induced_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """
    Remove duplicatas que surgem após a exclusão de 'duration'.
    Contexto: alguns clientes receberam duas ligações no mesmo dia com todos
    os atributos idênticos exceto a duração da chamada. Após remover 'duration'
    (data leakage), esses registros tornam-se indistinguíveis — manter ambos
    inflaria artificialmente a amostra sem adicionar informação nova.
    Estratégia: keep='first' (preserva o primeiro contato registrado).
    """
    n_before = len(df)
    df = df.drop_duplicates(keep="first").reset_index(drop=True)
    return df, n_before - len(df)


# ---------------------------------------------------------------------------
# 3. Encoding do target — y → 1/0
# ---------------------------------------------------------------------------
def encode_target(df: pd.DataFrame) -> pd.DataFrame:
    """Converte target 'y' de yes/no para 1/0."""
    df = df.copy()
    df["y"] = (df["y"] == "yes").astype(int)
    return df


# ---------------------------------------------------------------------------
# 4. Encoding binário — default, housing, loan (yes=1, no=0)
# ---------------------------------------------------------------------------
def encode_binary_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Converte colunas binárias yes/no para int 0/1."""
    df = df.copy()
    for col in ["default", "housing", "loan"]:
        df[col] = (df[col] == "yes").astype(int)
    return df


# ---------------------------------------------------------------------------
# 5. Encoding ordinal — education
# ---------------------------------------------------------------------------
def encode_education(df: pd.DataFrame) -> pd.DataFrame:
    """
    Encoding ordinal de 'education' refletindo progressão de escolaridade:
      unknown=0, primary=1, secondary=2, tertiary=3
    unknown recebe 0 para não inflar artificialmente seu valor preditivo;
    o modelo pode aprender o efeito do missing.
    """
    df = df.copy()
    edu_map = {"unknown": 0, "primary": 1, "secondary": 2, "tertiary": 3}
    df["education"] = df["education"].map(edu_map).astype(int)
    return df


# ---------------------------------------------------------------------------
# 6. One-hot encoding — job, marital, contact, month — decisão C
# ---------------------------------------------------------------------------
def encode_onehot(df: pd.DataFrame) -> pd.DataFrame:
    """
    One-hot encoding das colunas nominais: job, marital, contact, month.
    - 'unknown' em job e contact é tratado como categoria válida (não imputado).
    - drop_first=False: todas as categorias explícitas para interpretabilidade.
      Multicolinearidade tratada via regularização no modelo (decisão C).
    """
    df = df.copy()
    return pd.get_dummies(
        df, columns=["job", "marital", "contact", "month"],
        drop_first=False, dtype=int,
    )


# ---------------------------------------------------------------------------
# 7. Validações pós-transformação
# ---------------------------------------------------------------------------
def validate(df: pd.DataFrame, snap_before: dict) -> list[str]:
    """Executa validações básicas e retorna lista de alertas."""
    alerts = []

    if df["y"].isnull().any():
        alerts.append("CRITICO: coluna 'y' (target) contém missing após transformação.")

    if df.shape[0] > snap_before["shape"][0]:
        alerts.append(
            f"ATENCAO: número de linhas aumentou de {snap_before['shape'][0]} "
            f"para {df.shape[0]} — verificar joins."
        )

    n_dup = df.duplicated().sum()
    if n_dup > 0:
        alerts.append(f"ATENCAO: {n_dup} linhas duplicadas encontradas após transformação.")

    return alerts


# ---------------------------------------------------------------------------
# 8. Geração do relatório HTML
# ---------------------------------------------------------------------------
def build_report(
    snap_before: dict,
    snap_after: dict,
    target_before: pd.Series,
    target_after: pd.Series,
    sample_df: pd.DataFrame,
    alerts: list[str],
    n_duplicates_removed: int,
) -> str:
    """Constrói o HTML standalone do relatório de wrangling."""

    def _table(rows: list[dict]) -> str:
        if not rows:
            return "<p>Sem dados.</p>"
        headers = list(rows[0].keys())
        th = "".join(f"<th>{h}</th>" for h in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{r[k]}</td>" for k in headers) + "</tr>"
            for r in rows
        )
        return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"

    def _df_to_html(df: pd.DataFrame) -> str:
        th = "".join(f"<th>{c}</th>" for c in df.columns)
        body = "".join(
            "<tr>" + "".join(f"<td>{v}</td>" for v in row.values) + "</tr>"
            for _, row in df.iterrows()
        )
        return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"

    shape_rows = [
        {"Momento": "Antes", "Linhas": snap_before["shape"][0], "Colunas": snap_before["shape"][1]},
        {"Momento": "Depois", "Linhas": snap_after["shape"][0], "Colunas": snap_after["shape"][1]},
    ]

    transform_rows = [
        {"Coluna": "duration", "Transformação": "Remoção", "Motivo": "Data leakage — duração só é conhecida após o contato (decisão A)"},
        {"Coluna": "pdays", "Transformação": "Derivada: contacted_before (0/1) + remoção", "Motivo": "87,8% sentinela -1; semântica de ausência, não valor numérico (decisão B)"},
        {"Coluna": "poutcome", "Transformação": "Derivada: previous_outcome_success (0/1) + remoção", "Motivo": "81,7% unknown; sinal extraído via flag binária (decisão B)"},
        {"Coluna": "(todas)", "Transformação": f"{n_duplicates_removed} linhas duplicadas removidas (keep='first')", "Motivo": "Induzidas pela remoção de duration — registros idênticos exceto duração"},
        {"Coluna": "y", "Transformação": "Encoding: yes=1, no=0", "Motivo": "Target binário para classificação"},
        {"Coluna": "default / housing / loan", "Transformação": "Encoding binário: yes=1, no=0", "Motivo": "Variáveis dicotômicas — sem ordenação implícita"},
        {"Coluna": "education", "Transformação": "Encoding ordinal: unknown=0, primary=1, secondary=2, tertiary=3", "Motivo": "Ordinalidade natural de escolaridade; unknown=0 preserva o efeito do missing"},
        {"Coluna": "job / marital / contact / month", "Transformação": "One-hot encoding (drop_first=False)", "Motivo": "Nominais sem ordenação; unknown mantido como categoria (decisão C)"},
        {"Coluna": "age / balance / campaign / previous / day", "Transformação": "Nenhuma — valores originais preservados", "Motivo": "Scaling e winsorização MOVIDOS para o sklearn.Pipeline de modelagem (decisão F — ADR-0002)"},
    ]

    decisions = [
        ("A", "duration removida — data leakage (duração só é conhecida após o contato)"),
        ("B", "contacted_before e previous_outcome_success criadas; pdays e poutcome removidas"),
        ("C", "contact unknown e job unknown mantidos como categoria — não imputados; drop_first=False"),
        ("D", "balance negativo preservado — representa cheque especial, dado válido de negócio"),
        ("E", "SMOTE não aplicado — balanceamento via class_weight='balanced' no classificador"),
        ("F", "Scaling (RobustScaler) e winsorização MOVIDOS para o sklearn.Pipeline de modelagem — elimina leakage do test set nos parâmetros do scaler (ADR-0002)"),
    ]

    tb_before = target_before.value_counts().sort_index()
    tb_after  = target_after.value_counts().sort_index()
    target_rows = []
    for val in [0, 1]:
        label_before = "no" if val == 0 else "yes"
        n_b   = tb_before.get(label_before, 0)
        n_a   = tb_after.get(val, 0)
        pct_b = round(n_b / tb_before.sum() * 100, 1)
        pct_a = round(n_a / tb_after.sum() * 100, 1)
        target_rows.append({
            "Classe": f"{'Nao subscreveu' if val == 0 else 'Subscreveu'} (y={val})",
            "N antes (texto)": f"{n_b:,}",
            "% antes": f"{pct_b}%",
            "N depois (int)": f"{n_a:,}",
            "% depois": f"{pct_a}%",
        })

    open_points = [
        "Scaling e winsorização: aplicar dentro do sklearn.Pipeline de modelagem usando "
        "RobustScaler + winsorização fit apenas no treino — nunca no dataset inteiro.",
        "day não foi escalado nem no wrangling nem definido para o pipeline ainda — "
        "decidir se será tratado como numérico contínuo (escalar) ou cíclico (sin/cos) na modelagem.",
        f"{n_duplicates_removed} linhas removidas por duplicatas induzidas pela exclusão de duration: "
        "keep='first' preserva o primeiro contato. Se contexto de negócio sugerir keep='last', ajustar.",
        "drop_first=False no one-hot: multicolinearidade tratada via regularização — "
        "garantir que o pipeline de modelagem use C adequado na Logistic Regression.",
        "education com 4,1% unknown codificado como 0: revisar impacto no modelo "
        "se o coeficiente de education for relevante.",
        "Balanceamento (88,3% / 11,7%): tratado via class_weight='balanced' — "
        "monitorar recall da classe positiva na avaliação.",
    ]

    alert_html  = (
        '<div class="alert"><strong>Alertas:</strong><ul>'
        + "".join(f"<li>{a}</li>" for a in alerts)
        + "</ul></div>"
    ) if alerts else '<div class="ok">Nenhum alerta — todas as validações passaram.</div>'

    open_html = "".join(f"<li>{p}</li>" for p in open_points)
    sample_html = _df_to_html(sample_df.reset_index(drop=True))

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Wrangling Report — Bank Marketing</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f5f6fa; color: #2d3436; font-size: 14px; }}
  header {{ background: #2c3e50; color: #fff; padding: 28px 40px; }}
  header h1 {{ font-size: 22px; font-weight: 600; }}
  header p {{ margin-top: 6px; font-size: 13px; color: #b2bec3; }}
  .container {{ max-width: 1100px; margin: 0 auto; padding: 32px 24px; }}
  section {{ background: #fff; border-radius: 8px; padding: 24px 28px; margin-bottom: 24px;
             box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
  section h2 {{ font-size: 15px; font-weight: 600; color: #2c3e50; border-bottom: 2px solid #dfe6e9;
                padding-bottom: 10px; margin-bottom: 16px; text-transform: uppercase; letter-spacing: .5px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  thead tr {{ background: #dfe6e9; }}
  th {{ text-align: left; padding: 9px 12px; font-weight: 600; color: #2d3436; }}
  td {{ padding: 8px 12px; border-bottom: 1px solid #f0f0f0; vertical-align: top; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: #f8f9fa; }}
  .checklist li {{ list-style: none; padding: 6px 0; border-bottom: 1px solid #f0f0f0; }}
  .checklist li:last-child {{ border-bottom: none; }}
  .checklist li::before {{ content: "OK  "; color: #27ae60; font-weight: 700; font-family: monospace; }}
  .decision-badge {{ display: inline-block; background: #2c3e50; color: #fff;
                     border-radius: 3px; padding: 1px 7px; font-size: 11px;
                     font-weight: 700; margin-right: 6px; font-family: monospace; }}
  .decision-f {{ background: #e17055; }}
  ul {{ padding-left: 20px; }}
  ul li {{ padding: 4px 0; line-height: 1.5; }}
  .alert {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 12px 16px; border-radius: 4px; }}
  .ok {{ background: #d4edda; border-left: 4px solid #28a745; padding: 12px 16px; border-radius: 4px; color: #155724; }}
  .info {{ background: #d1ecf1; border-left: 4px solid #17a2b8; padding: 12px 16px; border-radius: 4px; color: #0c5460; margin-top: 12px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .metric {{ background: #f8f9fa; border-radius: 6px; padding: 14px 18px; text-align: center; }}
  .metric .val {{ font-size: 26px; font-weight: 700; color: #2c3e50; }}
  .metric .lbl {{ font-size: 11px; color: #636e72; margin-top: 4px; text-transform: uppercase; }}
  .sample-wrap {{ overflow-x: auto; }}
  code {{ background: #f0f0f0; padding: 1px 5px; border-radius: 3px; font-size: 12px; }}
  footer {{ text-align: center; font-size: 12px; color: #b2bec3; padding: 20px; }}
</style>
</head>
<body>
<header>
  <h1>Wrangling Report — Bank Marketing Dataset</h1>
  <p>Gerado em 2026-04-08 &nbsp;|&nbsp; Script: wrangling.py &nbsp;|&nbsp; Input: bank-full.csv</p>
</header>

<div class="container">

  <section>
    <h2>1. Shape — Antes e Depois</h2>
    <div class="grid-2">
      <div class="metric">
        <div class="val">{snap_before['shape'][0]:,} &times; {snap_before['shape'][1]}</div>
        <div class="lbl">Shape original (linhas x colunas)</div>
      </div>
      <div class="metric">
        <div class="val">{snap_after['shape'][0]:,} &times; {snap_after['shape'][1]}</div>
        <div class="lbl">Shape final (linhas x colunas)</div>
      </div>
    </div>
    <br>
    {_table(shape_rows)}
    <p style="margin-top:10px;font-size:12px;color:#636e72;">
      Redução de {snap_before['shape'][0] - snap_after['shape'][0]} linhas:
      {n_duplicates_removed} duplicatas induzidas pela remoção de duration.
      Expansão de colunas: one-hot encoding de job, marital, contact, month
      + 2 features derivadas − 4 colunas originais removidas.
    </p>
  </section>

  <section>
    <h2>2. Transformações Aplicadas por Coluna</h2>
    {_table(transform_rows)}
    <div class="info">
      <strong>Nota:</strong> Variáveis numéricas contínuas
      (<code>age</code>, <code>balance</code>, <code>campaign</code>,
      <code>previous</code>, <code>day</code>) <strong>não são escaladas neste
      script</strong>. Scaling e winsorização são aplicados dentro do
      <code>sklearn.Pipeline</code> de modelagem para evitar data leakage
      (decisão F — ADR-0002).
    </div>
  </section>

  <section>
    <h2>3. Registro de Decisões de Design</h2>
    <p style="margin-bottom:14px;font-size:13px;color:#636e72;">
      Cada decisão não trivial tomada durante o wrangling é registrada abaixo
      com a opção escolhida e a justificativa. Decisões arquiteturais relevantes
      também são formalizadas em ADRs em <code>arc/decisions/</code>.
    </p>
    <ul class="checklist">
      {"".join(
          f'<li><span class="decision-badge {"decision-f" if d[0]=="F" else ""}">Decisão {d[0]}</span>{d[1]}</li>'
          for d in decisions
      )}
    </ul>
  </section>

  <section>
    <h2>4. Distribuição do Target (y)</h2>
    {_table(target_rows)}
    <p style="margin-top:10px;font-size:12px;color:#636e72;">
      Desbalanceamento preservado intencionalmente (decisão E).
      Tratamento via <code>class_weight='balanced'</code> no classificador.
    </p>
  </section>

  <section>
    <h2>5. Validação Pós-Transformação</h2>
    {alert_html}
  </section>

  <section>
    <h2>6. Pontos em Aberto para Revisão</h2>
    <ul>{open_html}</ul>
  </section>

  <section>
    <h2>7. Amostra — Primeiras 10 Linhas do Dataset Transformado</h2>
    <div class="sample-wrap">
      {sample_html}
    </div>
  </section>

</div>

<footer>wrangling.py &mdash; Bank Marketing Wrangling Pipeline &mdash; 2026-04-08</footer>
</body>
</html>"""

    return html


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------
def run_pipeline() -> pd.DataFrame:
    print("=" * 60)
    print("Bank Marketing — Pipeline de Wrangling")
    print("=" * 60)

    df = load_data(INPUT_PATH)
    snap_before = snapshot(df, "antes")
    target_before = df["y"].copy()
    print(f"[OK] Carregado: {df.shape[0]:,} linhas x {df.shape[1]} colunas")

    df = remove_duration(df)
    print("[1] duration removida (data leakage — decisão A).")

    df = engineer_contact_features(df)
    print("[2] contacted_before e previous_outcome_success criadas; pdays e poutcome removidas (decisão B).")

    df, n_dup_removed = drop_induced_duplicates(df)
    print(f"[2b] {n_dup_removed} linhas duplicadas removidas (induzidas pela remoção de duration).")

    df = encode_target(df)
    print("[3] Target 'y' codificado: yes=1, no=0.")

    df = encode_binary_columns(df)
    print("[4] Colunas binárias (default, housing, loan) codificadas.")

    df = encode_education(df)
    print("[5] 'education' codificada ordinalmente (unknown=0 ... tertiary=3).")

    df = encode_onehot(df)
    print("[6] One-hot encoding aplicado em job, marital, contact, month (decisão C).")

    print("[F] Scaling e winsorização NÃO aplicados aqui — movidos para o Pipeline de modelagem (ADR-0002).")

    snap_after = snapshot(df, "depois")
    alerts = validate(df, snap_before)
    if alerts:
        for a in alerts:
            print(f"[!] {a}")
    else:
        print("[OK] Validação concluída sem alertas.")

    print(f"\nShape final: {df.shape[0]:,} x {df.shape[1]}")

    df.to_csv(OUTPUT_PATH, index=False)
    print(f"[OK] Dataset salvo em: {OUTPUT_PATH}")

    html = build_report(
        snap_before=snap_before,
        snap_after=snap_after,
        target_before=target_before,
        target_after=df["y"].copy(),
        sample_df=df.head(10),
        alerts=alerts,
        n_duplicates_removed=n_dup_removed,
    )
    REPORT_PATH.write_text(html, encoding="utf-8")
    print(f"[OK] Relatório HTML salvo em: {REPORT_PATH}")
    print("=" * 60)

    return df


if __name__ == "__main__":
    run_pipeline()
