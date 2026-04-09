# ADR-0002 — Scaling e winsorização movidos para o Pipeline de modelagem

**Data:** 2026-04-08
**Status:** Aceita
**Contexto do projeto:** Bank Marketing — pipeline de pré-processamento (wrangling.py)

---

## Contexto

O `wrangling.py` original aplicava duas transformações nos dados numéricos
**antes** de qualquer divisão treino/teste:

1. **Winsorização** (percentis p1/p99 em `balance` e `campaign`)
2. **RobustScaler** (mediana + IQR em `age`, `balance`, `campaign`, `previous`)

Os parâmetros dessas transformações (mediana, IQR, percentis) eram calculados
sobre o **dataset inteiro** — incluindo os registros que seriam usados como
test set na modelagem. Isso caracteriza **data leakage**: o modelo downstream
recebe dados cujo pré-processamento já foi influenciado pelos exemplos de teste,
inflando artificialmente as métricas de avaliação.

O próprio script registrou esse risco como ponto em aberto:
> "RobustScaler implementado manualmente: substituir por sklearn.preprocessing.RobustScaler
> no Pipeline de treino para evitar data leakage no cross-validation."

## Opções consideradas

### Opção A — Manter scaling no wrangling.py e aceitar o leakage

Manter o comportamento atual, documentando que o leakage é marginal para
este dataset (45k registros, distribuições estáveis).

**Prós:**
- Nenhuma mudança de código necessária
- Arquivo `bank_clean.csv` já contém dados prontos para entrada no modelo

**Contras:**
- Leakage real: parâmetros do scaler calculados com dados de teste
- Métricas de cross-validation e test set ficam otimistas
- Viola princípio fundamental de separação treino/teste
- Impossibilita reprodução correta em produção (scaler viu dados futuros)

### Opção B — Mover scaling para o sklearn.Pipeline de modelagem

Remover winsorização e scaling do `wrangling.py`. O arquivo `bank_clean.csv`
passa a conter apenas encodings e feature engineering. Scaling e winsorização
são aplicados dentro de um `sklearn.Pipeline` que é fit exclusivamente nos
dados de treino.

**Prós:**
- Elimina o leakage completamente
- Padrão da indústria para pipelines de ML reproduzíveis
- sklearn.Pipeline garante que o scaler nunca veja o test set, nem no CV
- Facilita deployment: o Pipeline serializado já embute o scaler fit no treino

**Contras:**
- Requer mudança no wrangling.py e nos testes
- `bank_clean.csv` terá colunas em escala original (pode confundir leitura direta)

### Opção C — Aplicar scaling no wrangling.py após split explícito

Fazer o split dentro do próprio wrangling.py, salvar `bank_train.csv` e
`bank_test.csv` separados, aplicar scaling só no treino.

**Prós:**
- Resolve o leakage sem depender do sklearn.Pipeline

**Contras:**
- Acumula responsabilidades no wrangling (separação de concerns ruim)
- Split hardcoded no preprocessing dificulta cross-validation e experimentos
- Dois arquivos de saída complicam a manutenção

## Decisão

**Escolhemos a Opção B** — mover scaling e winsorização para o sklearn.Pipeline
de modelagem.

O leakage identificado na Opção A viola um princípio não negociável de ML:
parâmetros de pré-processamento devem ser calculados apenas nos dados de treino.
A Opção C resolve o problema mas com design pior. A Opção B é o padrão da
indústria (sklearn.Pipeline + fit apenas no treino) e é a abordagem correta
para garantir que métricas de avaliação sejam honestas e o modelo seja
deployável sem reprocessamento manual.

## Consequências

**Positivas:**
- Métricas de cross-validation e test set passam a ser honestas
- Pipeline de modelagem serializado já embute o scaler — deployment simplificado
- Wrangling tem responsabilidade única: encoding e feature engineering
- Facilita experimentação (diferentes estratégias de scaling sem reprocessar o CSV)

**Negativas / trade-offs:**
- `bank_clean.csv` contém colunas numéricas em escala original (1-95 para age, etc.)
  — quem ler o arquivo diretamente verá valores não normalizados
- Pipeline de modelagem precisa incluir explicitamente `RobustScaler` e `Winsorizer`
  (ou equivalente) — não é mais implícito no CSV

**Neutras / pontos de atenção:**
- `day` (1-31) também não é escalado — decidir na modelagem se tratará como
  numérico contínuo (escalar) ou cíclico (sin/cos)
- Testes de `test_wrangling.py` foram atualizados para refletir ranges originais
  (não escalados) e validar ausência de scaling como garantia de contrato
- `drop_first=False` no OHE permanece; regularização no modelo trata multicolinearidade

## Revisão futura

Reavaliar se o volume de dados crescer significativamente ou se o pipeline migrar
para um orquestrador (Airflow, Prefect) que gerencie o split de forma centralizada.
