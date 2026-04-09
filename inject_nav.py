"""Injeta nav padronizado em todos os relatórios HTML."""
import re
from pathlib import Path

reports = Path("reports")

NAV_BLOCK = """<style id="sitenav-style">
  #sitenav { background: #1a2a3a; padding: 0 32px; position: sticky; top: 0;
             z-index: 9999; border-bottom: 2px solid #0d1b26;
             font-family: 'Segoe UI', Arial, sans-serif; }
  #sitenav a { display: inline-block; color: #8fa8c0; text-decoration: none;
               padding: 11px 16px; font-size: 13px; font-weight: 500;
               border-bottom: 3px solid transparent; box-sizing: border-box;
               transition: color .15s, background .15s; }
  #sitenav a:hover { color: #fff; background: rgba(255,255,255,.06); }
  #sitenav a.nav-active { color: #fff; border-bottom-color: #3498db; }
</style>
<nav id="sitenav">
  <a href="index.html">Pipeline</a>
  <a href="eda_bank_full.html">EDA</a>
  <a href="wrangling_bank_full.html">Wrangling</a>
  <a href="modeling_bank_full.html">Modelagem</a>
  <a href="calibration_bank_full.html">Calibracao</a>
  <a href="final_report.html">Relatorio Final</a>
  <a href="expert_review.html">Parecer Expert</a>
  <a href="gestor_report.html">Visao do Gestor</a>
  <a href="dummies_guide.html">Guia For Dummies</a>
</nav>
<script>
  (function(){
    var page = location.pathname.split('/').pop() || 'index.html';
    document.querySelectorAll('#sitenav a').forEach(function(a){
      if (a.getAttribute('href') === page) a.classList.add('nav-active');
    });
  })();
</script>"""

FILES = [
    "index.html",
    "eda_bank_full.html",
    "wrangling_bank_full.html",
    "modeling_bank_full.html",
    "calibration_bank_full.html",
    "final_report.html",
    "gestor_report.html",
    "dummies_guide.html",
    "expert_review.html",
]

for name in FILES:
    p = reports / name
    c = p.read_text(encoding="utf-8")

    # remover nav inline antigo
    c = re.sub(r'<nav style="background:#1a2a3a.*?</nav>\s*', '', c, flags=re.DOTALL)

    # remover bloco sitenav anterior (idempotente)
    c = re.sub(
        r'<style id="sitenav-style">.*?</script>',
        '', c, flags=re.DOTALL
    )

    # index.html: remover nav CSS e elemento <nav> da versão anterior
    if name == "index.html":
        c = re.sub(r'\s*nav \{[^}]+\}', '', c)
        c = re.sub(r'\s*nav a[^{]*\{[^}]+\}', '', c)
        c = re.sub(r'<nav>\s*.*?</nav>\s*', '', c, flags=re.DOTALL)

    # final_report: remover navs próprios (classe sitenav ou sem classe)
    if name == "final_report.html":
        c = re.sub(r'<nav class="sitenav">.*?</nav>\s*', '', c, flags=re.DOTALL)
        c = re.sub(r'<nav>\s*.*?</nav>\s*', '', c, flags=re.DOTALL)

    # injetar novo nav após <body>
    c = c.replace('<body>', '<body>\n' + NAV_BLOCK, 1)

    p.write_text(c, encoding="utf-8")
    print(f"[OK] {name}")

print("Concluido.")
